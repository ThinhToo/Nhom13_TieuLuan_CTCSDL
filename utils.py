"""
utils.py – Các hàm dùng chung cho tiểu luận Nhóm [13]
Đề tài: Dự báo hủy đơn và giảm thất thoát doanh thu cho nhà bán lẻ trực tuyến tại Anh
Học phần: Cấu trúc và Cơ sở dữ liệu – GV: TS. Võ Văn Hải

  - [Tô Phúc Thịnh]: kiem_tra_robots, goi_api_json, thu_thap_ngay_le, chuan_hoa_ngay_le
  - [Lê Nguyễn Thái Dương]: doc_online_retail, bao_cao_chat_luong, ghi_nhat_ky, bam_ma,
                    phan_loai_giao_dich, them_bien_ngay_le, luu_hinh
  - [Đỗ Trịnh Thy Giang]: tao_dac_trung_khach_hang, tao_nhan_tuong_lai, tao_bang_snapshot,
                    danh_gia_phan_lop, bang_nguong

Mọi hàm chỉ dùng thông tin được truyền vào; không hàm nào tự sinh dữ liệu giả.
"""
from __future__ import annotations

import hashlib
import json
import os
import time
import urllib.robotparser
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

RANDOM_STATE = 42

# Mã hàng không phải hàng hóa (phí, bưu phí, điều chỉnh thủ công, chiết khấu, mẫu, phí ngân hàng,
# phí Amazon, hoa hồng, nợ xấu, sản phẩm thử nghiệm). Xác định bằng cách đọc cột Description
# của từng mã trong dữ liệu gốc (xem notebook 02). Mã bắt đầu bằng "GIFT" là phiếu quà tặng.
MA_PHI_DICH_VU = {
    "POST", "DOT", "M", "C2", "C3", "D", "S", "BANK CHARGES", "ADJUST", "ADJUST2",
    "AMAZONFEE", "CRUK", "B", "TEST001", "TEST002",
}


# =====================================================================================
# [Tô Phúc Thịnh] – Thu thập dữ liệu
# =====================================================================================
def kiem_tra_robots(url_goc: str, duong_dan: str, user_agent: str = "*", timeout: int = 20) -> dict:
    """Đọc robots.txt của một website và kiểm tra một đường dẫn có bị chặn hay không.

    Tác giả: [Tô Phúc Thịnh]

    Tham số
    -------
    url_goc : str      Ví dụ "https://date.nager.at".
    duong_dan : str    Đường dẫn cần kiểm tra, ví dụ "/api/v3/PublicHolidays/2010/GB".
    user_agent : str   Tên user-agent dùng để đối chiếu luật (mặc định "*").

    Trả về
    ------
    dict gồm: robots_url (URL cuối cùng sau chuyển hướng), noi_dung (văn bản robots.txt),
    duoc_phep (True/False theo luật robots, None nếu không đọc được).
    """
    import requests

    robots_url = url_goc.rstrip("/") + "/robots.txt"
    ket_qua = {"robots_url": robots_url, "noi_dung": None, "duoc_phep": None}
    try:
        r = requests.get(robots_url, timeout=timeout)  # requests tự đi theo chuyển hướng 301
        r.raise_for_status()
        ket_qua["robots_url"] = r.url
        ket_qua["noi_dung"] = r.text
        rp = urllib.robotparser.RobotFileParser()
        rp.parse(r.text.splitlines())
        ket_qua["duoc_phep"] = rp.can_fetch(user_agent, url_goc.rstrip("/") + duong_dan)
    except Exception as loi:  # mạng lỗi hoặc không có robots.txt
        ket_qua["loi"] = repr(loi)
    return ket_qua


def goi_api_json(url: str, params: dict | None = None, so_lan_thu: int = 3,
                 cho_giay: float = 1.0, timeout: int = 20, headers: dict | None = None):
    """Gọi một API trả về JSON theo 4 bước: requests.get → raise_for_status → .json().

    Có thử lại (retry) với thời gian chờ tăng dần khi gặp lỗi mạng hoặc mã HTTP 429/5xx.

    Tác giả: [Tô Phúc Thịnh]

    Trả về đối tượng JSON (list/dict). Ném lỗi RuntimeError nếu thử hết số lần vẫn thất bại.
    """
    import requests

    headers = headers or {"User-Agent": "student-course-project/1.0 (non-commercial, educational)"}
    loi_cuoi = None
    for lan in range(1, so_lan_thu + 1):
        try:
            r = requests.get(url, params=params, timeout=timeout, headers=headers)
            if r.status_code == 429 or r.status_code >= 500:
                raise requests.HTTPError(f"HTTP {r.status_code}", response=r)
            r.raise_for_status()
            return r.json()
        except Exception as loi:
            loi_cuoi = loi
            if lan < so_lan_thu:
                time.sleep(cho_giay * (2 ** (lan - 1)))  # chờ 1s, 2s, 4s ...
    raise RuntimeError(f"Không gọi được {url} sau {so_lan_thu} lần: {loi_cuoi!r}")


def thu_thap_ngay_le(cac_nam: list[int], ma_quoc_gia: str, thu_muc_raw: str | Path,
                     url_mau: str = "https://date.nager.at/api/v3/PublicHolidays/{nam}/{ma}",
                     cho_giay: float = 1.0) -> tuple[pd.DataFrame, list[dict]]:
    """Thu thập lịch ngày lễ công khai từ Nager.Date cho nhiều năm và lưu bản thô có ghi ngày.

    Mỗi năm là một lần gọi API (API trả về trọn danh sách của một năm, không phân trang);
    giữa hai lần gọi có time.sleep để không gây tải cho máy chủ. Bản thô được lưu nguyên văn
    kèm siêu dữ liệu (URL, thời điểm truy cập) vào tệp
    ``nager_publicholidays_{ma}_{nam_dau}-{nam_cuoi}_{YYYY-MM-DD}.json``.
    Nếu một năm gọi lỗi, hàm thử dùng bản thô gần nhất đã lưu trong thư mục (cơ chế dự phòng).

    Tác giả: [Tô Phúc Thịnh]

    Trả về (DataFrame đã json_normalize, nhật ký từng lần gọi).
    """
    thu_muc_raw = Path(thu_muc_raw)
    thu_muc_raw.mkdir(parents=True, exist_ok=True)
    ban_tho, nhat_ky = {}, []
    for i, nam in enumerate(cac_nam):
        url = url_mau.format(nam=nam, ma=ma_quoc_gia)
        try:
            du_lieu = goi_api_json(url)
            ban_tho[str(nam)] = du_lieu
            nhat_ky.append({"nam": nam, "url": url, "trang_thai": "thanh_cong", "so_ban_ghi": len(du_lieu)})
        except RuntimeError as loi:
            nhat_ky.append({"nam": nam, "url": url, "trang_thai": "loi", "chi_tiet": str(loi)})
        if i < len(cac_nam) - 1:
            time.sleep(cho_giay)

    thieu = [str(n) for n in cac_nam if str(n) not in ban_tho]
    if thieu:  # dự phòng: lấy từ tệp thô cũ nhất còn đủ năm
        cu = sorted(thu_muc_raw.glob(f"nager_publicholidays_{ma_quoc_gia}_*.json"), reverse=True)
        for tep in cu:
            noi_dung = json.loads(tep.read_text(encoding="utf-8"))
            for nam in list(thieu):
                if nam in noi_dung.get("ket_qua", {}):
                    ban_tho[nam] = noi_dung["ket_qua"][nam]
                    thieu.remove(nam)
                    nhat_ky.append({"nam": int(nam), "url": str(tep), "trang_thai": "dung_ban_luu_du_phong",
                                    "so_ban_ghi": len(ban_tho[nam])})
        if thieu:
            raise RuntimeError(f"Thiếu dữ liệu ngày lễ cho các năm {thieu} và không có bản lưu dự phòng.")
    else:
        hom_nay = date.today().isoformat()
        tep = thu_muc_raw / f"nager_publicholidays_{ma_quoc_gia}_{min(cac_nam)}-{max(cac_nam)}_{hom_nay}.json"
        tep.write_text(json.dumps({
            "nguon": "Nager.Date Public Holiday API v3",
            "url_mau": url_mau,
            "thoi_diem_truy_cap": pd.Timestamp.now().isoformat(timespec="seconds"),
            "ket_qua": ban_tho,
        }, ensure_ascii=False, indent=1), encoding="utf-8")
        nhat_ky.append({"nam": None, "url": str(tep), "trang_thai": "da_luu_ban_tho", "so_ban_ghi": None})

    bang = pd.concat([pd.json_normalize(ban_tho[str(n)]) for n in cac_nam], ignore_index=True)
    return bang, nhat_ky


def chuan_hoa_ngay_le(bang_le: pd.DataFrame) -> pd.DataFrame:
    """Chuẩn hóa bảng ngày lễ của Nager.Date thành một dòng/ngày, đánh dấu ngày lễ áp dụng tại Anh.

    Ngày lễ "áp dụng tại England" khi trường ``global`` = True hoặc danh sách ``counties`` chứa
    "GB-ENG". Một ngày có thể có nhiều tên lễ (gộp bằng dấu "; ").

    Tác giả: [Tô Phúc Thịnh]
    """
    le = bang_le.copy()
    le["ngay"] = pd.to_datetime(le["date"])
    le["ap_dung_england"] = le["global"].astype(bool) | le["counties"].apply(
        lambda c: isinstance(c, list) and "GB-ENG" in c)
    le["vung_ap_dung"] = le["counties"].apply(lambda c: "Toàn Vương quốc Anh" if not isinstance(c, list) else ",".join(c))
    gon = (le.groupby("ngay")
             .agg(ten_le=("name", lambda s: "; ".join(sorted(set(s)))),
                  ap_dung_england=("ap_dung_england", "max"),
                  la_le_toan_quoc=("global", "max"),
                  vung_ap_dung=("vung_ap_dung", lambda s: "; ".join(sorted(set(s)))))
             .reset_index())
    return gon


# =====================================================================================
# [Lê Nguyễn Thái Dương] – Đọc, làm sạch, biến đổi
# =====================================================================================
def doc_online_retail(duong_dan_xlsx: str | Path, duong_dan_cache: str | Path | None = None) -> pd.DataFrame:
    """Đọc cả hai sheet của Online Retail II (.xlsx) và ghép thành một DataFrame.

    Thêm cột ``sheet_nguon`` để truy vết. Giữ Invoice, StockCode, Description ở dạng chuỗi.
    Nếu có ``duong_dan_cache`` (.parquet) và tệp tồn tại thì đọc cache cho nhanh; nếu chưa có
    thì đọc Excel rồi ghi cache.

    Tác giả: [Lê Nguyễn Thái Dương]
    """
    if duong_dan_cache is not None and Path(duong_dan_cache).exists():
        return pd.read_parquet(duong_dan_cache)
    sheets = pd.read_excel(duong_dan_xlsx, sheet_name=None, engine="openpyxl",
                           dtype={"Invoice": str, "StockCode": str, "Description": str})
    phan = []
    for ten, bang in sheets.items():
        bang = bang.copy()
        bang["sheet_nguon"] = ten
        phan.append(bang)
    df = pd.concat(phan, ignore_index=True)
    if duong_dan_cache is not None:
        Path(duong_dan_cache).parent.mkdir(parents=True, exist_ok=True)
        df.to_parquet(duong_dan_cache, index=False)
    return df


def bao_cao_chat_luong(df: pd.DataFrame) -> pd.DataFrame:
    """Tạo báo cáo chất lượng dữ liệu: kiểu dữ liệu, số/tỷ lệ thiếu, số giá trị khác nhau mỗi cột.

    Tác giả: [Lê Nguyễn Thái Dương]
    """
    return pd.DataFrame({
        "kieu_du_lieu": df.dtypes.astype(str),
        "so_thieu": df.isna().sum(),
        "ty_le_thieu_pct": (df.isna().mean() * 100).round(2),
        "so_gia_tri_khac_nhau": df.nunique(dropna=True),
    }).rename_axis("cot")


def ghi_nhat_ky(nhat_ky: list, buoc: str, thao_tac: str, ly_do: str, truoc: int, sau: int) -> list:
    """Thêm một dòng vào nhật ký làm sạch (Bảng 3.1): bước, thao tác, lý do, số dòng trước/sau.

    Tác giả: [Lê Nguyễn Thái Dương]
    """
    nhat_ky.append({"Bước": buoc, "Thao tác": thao_tac, "Lý do": ly_do,
                    "Số dòng trước": int(truoc), "Số dòng sau": int(sau)})
    return nhat_ky


def bam_ma(series: pd.Series, muoi: str | None = None, do_dai: int = 16) -> pd.Series:
    """Băm (SHA-256) mã khách hàng để ẩn danh hóa trước khi lưu dữ liệu đã xử lý.

    ``muoi`` (salt) lấy từ biến môi trường HASH_SALT nếu không truyền vào. Giá trị thiếu giữ là
    <NA>. Lưu ý: mã gốc chỉ có 5 chữ số nên đây là bút danh hóa (pseudonymisation), không phải
    ẩn danh tuyệt đối.

    Tác giả: [Lê Nguyễn Thái Dương]
    """
    muoi = muoi if muoi is not None else os.getenv("HASH_SALT", "CTCSDL-NhomXX")

    def _bam(x):
        if pd.isna(x):
            return pd.NA
        return hashlib.sha256(f"{muoi}{int(x)}".encode("utf-8")).hexdigest()[:do_dai]

    return series.map(_bam).astype("string")


def phan_loai_giao_dich(df: pd.DataFrame) -> pd.DataFrame:
    """Gắn nhãn nghiệp vụ cho từng dòng giao dịch mà KHÔNG xóa dòng nào.

    - ``la_huy``: Invoice bắt đầu bằng "C" (theo mô tả của UCI: hóa đơn hủy).
    - ``la_phi_dich_vu``: StockCode thuộc MA_PHI_DICH_VU hoặc bắt đầu bằng "GIFT".
    - ``loai_giao_dich``: huy | dieu_chinh_no_xau (Invoice "A") | dieu_chinh_kho (số lượng âm,
      không phải hóa đơn hủy) | gia_khong (giá = 0) | ban.

    Tác giả: [Lê Nguyễn Thái Dương]
    """
    out = df.copy()
    inv = out["Invoice"].astype(str)
    ma = out["StockCode"].astype(str).str.strip().str.upper()
    out["la_huy"] = inv.str.startswith("C")
    out["la_phi_dich_vu"] = ma.isin(MA_PHI_DICH_VU) | ma.str.startswith("GIFT")
    dieu_kien = [
        out["la_huy"],
        inv.str.startswith("A"),
        (~out["la_huy"]) & (out["Quantity"] < 0),
        (~out["la_huy"]) & (out["Price"] == 0),
    ]
    out["loai_giao_dich"] = np.select(dieu_kien, ["huy", "dieu_chinh_no_xau", "dieu_chinh_kho", "gia_khong"],
                                      default="ban")
    return out


def them_bien_ngay_le(df: pd.DataFrame, ngay_le: pd.DataFrame, cot_ngay: str = "ngay",
                      so_ngay_truoc: int = 7) -> pd.DataFrame:
    """Ghép bảng giao dịch (nhiều dòng/ngày) với bảng ngày lễ (một dòng/ngày) theo ngày.

    Tạo: ``la_ngay_le`` (ngày lễ áp dụng tại England), ``so_ngay_den_le`` (số ngày tới ngày lễ
    England kế tiếp, 0 nếu đúng ngày lễ) và ``truoc_le_7n`` (1 nếu cách ngày lễ kế tiếp 1–7 ngày).
    Ghép kiểu many-to-one, có kiểm tra ``validate``.

    Tác giả: [Lê Nguyễn Thái Dương]
    """
    le_eng = ngay_le.loc[ngay_le["ap_dung_england"], ["ngay", "ten_le"]].sort_values("ngay")
    out = df.merge(le_eng.rename(columns={"ngay": cot_ngay}), on=cot_ngay, how="left", validate="many_to_one")
    out["la_ngay_le"] = out["ten_le"].notna()
    cac_ngay_le = le_eng["ngay"].to_numpy(dtype="datetime64[ns]")
    ngay = out[cot_ngay].to_numpy(dtype="datetime64[ns]")
    vi_tri = np.searchsorted(cac_ngay_le, ngay, side="left")
    co_le_sau = vi_tri < len(cac_ngay_le)
    so_ngay = np.full(len(out), np.nan)
    so_ngay[co_le_sau] = (cac_ngay_le[vi_tri[co_le_sau]] - ngay[co_le_sau]) / np.timedelta64(1, "D")
    out["so_ngay_den_le"] = so_ngay
    out["truoc_le_7n"] = (out["so_ngay_den_le"] >= 1) & (out["so_ngay_den_le"] <= so_ngay_truoc)
    return out


def luu_hinh(fig, ten_tep: str, thu_muc: str | Path = "outputs/figures", dpi: int = 200) -> Path:
    """Lưu một hình Matplotlib ra PNG (bbox chặt) và trả về đường dẫn.

    Tác giả: [Lê Nguyễn Thái Dương]
    """
    thu_muc = Path(thu_muc)
    thu_muc.mkdir(parents=True, exist_ok=True)
    duong_dan = thu_muc / ten_tep
    fig.savefig(duong_dan, dpi=dpi, bbox_inches="tight")
    return duong_dan


# =====================================================================================
# [Đỗ Trịnh Thy Giang] – Đặc trưng, nhãn và đánh giá mô hình
# =====================================================================================
def tao_dac_trung_khach_hang(gd: pd.DataFrame, moc: str | pd.Timestamp, so_thang: int = 9) -> pd.DataFrame:
    """Tạo đặc trưng cấp khách hàng CHỈ từ giao dịch trước mốc cắt (chống rò rỉ dữ liệu).

    ``gd`` là giao dịch đã làm sạch, có mã khách đã băm (``ma_kh``), chỉ gồm dòng hàng hóa
    (không phải phí/dịch vụ) và các cột: Invoice, ngay_gio, ngay, gia_tri_dong, la_huy,
    StockCode, truoc_le_7n, nhom_quoc_gia. Cửa sổ quan sát: [moc − so_thang tháng, moc).
    Tập khách: có ít nhất một hóa đơn mua trong cửa sổ.

    Tác giả: [Đỗ Trịnh Thy Giang]
    """
    moc = pd.Timestamp(moc)
    dau = moc - pd.DateOffset(months=so_thang)
    so_ngay_cua_so = (moc - dau).days
    w = gd[(gd["ngay_gio"] >= dau) & (gd["ngay_gio"] < moc)]
    mua, huy = w[~w["la_huy"]], w[w["la_huy"]]

    hd_mua = (mua.groupby(["ma_kh", "Invoice"])
                 .agg(ngay_gio=("ngay_gio", "min"), gia_tri=("gia_tri_dong", "sum"),
                      so_dong=("StockCode", "size"), truoc_le=("truoc_le_7n", "max")).reset_index())
    f = hd_mua.groupby("ma_kh").agg(
        lan_mua_cuoi=("ngay_gio", "max"),
        so_hoa_don_mua=("Invoice", "nunique"),
        gia_tri_mua=("gia_tri", "sum"),
        gia_tri_tb_hoa_don=("gia_tri", "mean"),
        so_dong_tb_hoa_don=("so_dong", "mean"),
        ty_le_mua_truoc_le=("truoc_le", "mean"),
    )
    f["recency_ngay"] = (moc - f.pop("lan_mua_cuoi")).dt.days
    f["so_thang_hoat_dong"] = mua.groupby("ma_kh")["ngay_gio"].apply(lambda s: s.dt.to_period("M").nunique())
    f["so_ma_hang"] = mua.groupby("ma_kh")["StockCode"].nunique()
    gan = hd_mua[hd_mua["ngay_gio"] >= moc - pd.DateOffset(months=3)]
    f["so_hoa_don_mua_3t"] = gan.groupby("ma_kh")["Invoice"].nunique().reindex(f.index).fillna(0)

    hd_huy = (huy.groupby(["ma_kh", "Invoice"])
                 .agg(ngay_gio=("ngay_gio", "min"), gia_tri=("gia_tri_dong", "sum")).reset_index())
    g = hd_huy.groupby("ma_kh").agg(so_hoa_don_huy=("Invoice", "nunique"),
                                    gia_tri_huy=("gia_tri", lambda s: -s.sum()),
                                    lan_huy_cuoi=("ngay_gio", "max"))
    f = f.join(g, how="left")
    f["so_hoa_don_huy"] = f["so_hoa_don_huy"].fillna(0)
    f["gia_tri_huy"] = f["gia_tri_huy"].fillna(0.0)
    f["recency_huy_ngay"] = (moc - f.pop("lan_huy_cuoi")).dt.days.fillna(so_ngay_cua_so + 1)
    f["co_huy_truoc"] = (f["so_hoa_don_huy"] > 0).astype(int)
    f["ty_le_hoa_don_huy"] = f["so_hoa_don_huy"] / (f["so_hoa_don_mua"] + f["so_hoa_don_huy"])
    f["ty_le_gia_tri_huy"] = (f["gia_tri_huy"] / f["gia_tri_mua"].where(f["gia_tri_mua"] > 0)).fillna(0).clip(upper=5)

    lich_su = gd[(gd["ngay_gio"] < moc) & (~gd["la_huy"])].groupby("ma_kh")["ngay_gio"].min()
    f["tuoi_quan_he_ngay"] = (moc - lich_su.reindex(f.index)).dt.days
    f["nhom_quoc_gia"] = (w.groupby("ma_kh")["nhom_quoc_gia"]
                            .agg(lambda s: s.mode().iloc[0]).reindex(f.index))
    f["moc"] = moc.normalize()
    return f.reset_index()


def tao_nhan_tuong_lai(gd: pd.DataFrame, moc: str | pd.Timestamp, so_ngay: int = 90) -> pd.DataFrame:
    """Tạo nhãn tương lai cho từng khách trong cửa sổ [moc, moc + so_ngay ngày).

    ``co_huy_tuong_lai`` = 1 nếu khách có ít nhất một hóa đơn hủy chứa hàng hóa trong cửa sổ;
    ``gia_tri_huy_tuong_lai`` = tổng giá trị tuyệt đối (GBP) của các dòng hủy đó.

    Tác giả: [Đỗ Trịnh Thy Giang]
    """
    moc = pd.Timestamp(moc)
    cuoi = moc + pd.Timedelta(days=so_ngay)
    h = gd[(gd["ngay_gio"] >= moc) & (gd["ngay_gio"] < cuoi) & gd["la_huy"]]
    nhan = h.groupby("ma_kh").agg(gia_tri_huy_tuong_lai=("gia_tri_dong", lambda s: -s.sum()))
    nhan["co_huy_tuong_lai"] = 1
    return nhan.reset_index()


def tao_bang_snapshot(gd: pd.DataFrame, cac_moc: list, so_thang: int = 9, so_ngay: int = 90) -> pd.DataFrame:
    """Ghép đặc trưng (trước mốc) với nhãn (sau mốc) cho nhiều mốc cắt thời gian.

    Khách không có hủy trong cửa sổ tương lai nhận nhãn 0 và giá trị hủy 0.

    Tác giả: [Đỗ Trịnh Thy Giang]
    """
    phan = []
    for moc in cac_moc:
        x = tao_dac_trung_khach_hang(gd, moc, so_thang)
        y = tao_nhan_tuong_lai(gd, moc, so_ngay)
        b = x.merge(y, on="ma_kh", how="left", validate="one_to_one")
        b["co_huy_tuong_lai"] = b["co_huy_tuong_lai"].fillna(0).astype(int)
        b["gia_tri_huy_tuong_lai"] = b["gia_tri_huy_tuong_lai"].fillna(0.0)
        phan.append(b)
    return pd.concat(phan, ignore_index=True)


def danh_gia_phan_lop(y_true, xac_suat, nguong: float = 0.5, ten: str = "") -> dict:
    """Tính các chỉ số phân lớp phù hợp dữ liệu mất cân bằng.

    PR-AUC (average precision) và ROC-AUC đo khả năng xếp hạng; Precision/Recall/F1 tính tại
    ``nguong``; kèm tỷ lệ khách bị cảnh báo.

    Tác giả: [Đỗ Trịnh Thy Giang]
    """
    from sklearn.metrics import (average_precision_score, f1_score, precision_score,
                                 recall_score, roc_auc_score)

    y_true = np.asarray(y_true)
    xac_suat = np.asarray(xac_suat, dtype=float)
    du_doan = (xac_suat >= nguong).astype(int)
    return {
        "Mô hình": ten,
        "PR-AUC": average_precision_score(y_true, xac_suat),
        "ROC-AUC": roc_auc_score(y_true, xac_suat),
        "Ngưỡng": nguong,
        "Precision": precision_score(y_true, du_doan, zero_division=0),
        "Recall": recall_score(y_true, du_doan, zero_division=0),
        "F1": f1_score(y_true, du_doan, zero_division=0),
        "Tỷ lệ cảnh báo": du_doan.mean(),
    }


def bang_nguong(y_true, xac_suat, cac_nguong=None) -> pd.DataFrame:
    """Lập bảng Precision/Recall/F1 và số khách bị cảnh báo theo từng ngưỡng xác suất.

    Tác giả: [Đỗ Trịnh Thy Giang]
    """
    cac_nguong = np.round(np.arange(0.05, 0.96, 0.05), 2) if cac_nguong is None else cac_nguong
    dong = []
    for t in cac_nguong:
        d = danh_gia_phan_lop(y_true, xac_suat, t)
        d["Số khách cảnh báo"] = int((np.asarray(xac_suat) >= t).sum())
        d.pop("Mô hình")
        dong.append(d)
    return pd.DataFrame(dong)
