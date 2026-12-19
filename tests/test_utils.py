"""Kiểm thử đơn vị cho utils.py (chạy: python -m pytest tests -q  hoặc  python tests/test_utils.py).

Dữ liệu trong tệp này là các bảng nhỏ viết tay chỉ để kiểm tra logic hàm, không dùng cho phân tích.
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from utils import (bam_ma, bang_nguong, danh_gia_phan_lop, ghi_nhat_ky, phan_loai_giao_dich,  # noqa: E402
                   tao_dac_trung_khach_hang, tao_nhan_tuong_lai, them_bien_ngay_le)


def _gd_mau():
    return pd.DataFrame({
        "ma_kh": ["a", "a", "a", "b", "a"],
        "Invoice": ["1", "C2", "3", "4", "C5"],
        "ngay_gio": pd.to_datetime(["2011-01-05", "2011-02-01", "2011-02-20", "2011-02-25", "2011-03-10"]),
        "gia_tri_dong": [100.0, -20.0, 50.0, 80.0, -30.0],
        "la_huy": [False, True, False, False, True],
        "StockCode": ["X", "X", "Y", "Z", "Y"],
        "truoc_le_7n": [False, False, False, True, False],
        "nhom_quoc_gia": ["United Kingdom"] * 5,
    })


def test_bam_ma_on_dinh_va_giu_thieu():
    s = pd.Series([12345.0, np.nan, 12345.0])
    h = bam_ma(s, muoi="m")
    assert h.iloc[0] == h.iloc[2] and len(h.iloc[0]) == 16
    assert pd.isna(h.iloc[1])
    assert bam_ma(pd.Series([12345.0]), muoi="khac").iloc[0] != h.iloc[0]


def test_phan_loai_khong_xoa_dong():
    df = pd.DataFrame({"Invoice": ["C1", "A2", "3", "4", "5"], "StockCode": ["10", "B", "11", "POST", "12"],
                       "Quantity": [-1, 1, -5, 1, 2], "Price": [1.0, -5.0, 0.0, 3.0, 0.0]})
    out = phan_loai_giao_dich(df)
    assert len(out) == len(df)
    assert out["loai_giao_dich"].tolist() == ["huy", "dieu_chinh_no_xau", "dieu_chinh_kho", "ban", "gia_khong"]
    assert out["la_phi_dich_vu"].tolist() == [False, True, False, True, False]


def test_them_bien_ngay_le():
    gd = pd.DataFrame({"ngay": pd.to_datetime(["2010-12-20", "2010-12-27", "2010-12-01"])})
    le = pd.DataFrame({"ngay": pd.to_datetime(["2010-12-27", "2010-12-28"]), "ten_le": ["Christmas", "Boxing"],
                       "ap_dung_england": [True, True]})
    out = them_bien_ngay_le(gd, le)
    assert len(out) == 3
    assert out["so_ngay_den_le"].tolist() == [7, 0, 26]
    assert out["truoc_le_7n"].tolist() == [True, False, False]
    assert out["la_ngay_le"].tolist() == [False, True, False]


def test_dac_trung_khong_dung_du_lieu_sau_moc():
    gd = _gd_mau()
    f1 = tao_dac_trung_khach_hang(gd, "2011-03-01", so_thang=9)
    gd2 = pd.concat([gd, gd.assign(ngay_gio=pd.Timestamp("2011-05-01"), Invoice="99")])
    f2 = tao_dac_trung_khach_hang(gd2, "2011-03-01", so_thang=9)
    pd.testing.assert_frame_equal(f1, f2)
    a = f1.set_index("ma_kh").loc["a"]
    assert a["so_hoa_don_mua"] == 2 and a["so_hoa_don_huy"] == 1 and a["gia_tri_huy"] == 20.0
    assert a["recency_ngay"] == 9  # 20/02 -> 01/03


def test_nhan_chi_trong_cua_so_tuong_lai():
    nhan = tao_nhan_tuong_lai(_gd_mau(), "2011-03-01", so_ngay=90).set_index("ma_kh")
    assert list(nhan.index) == ["a"] and nhan.loc["a", "gia_tri_huy_tuong_lai"] == 30.0


def test_danh_gia_va_bang_nguong():
    y = np.array([0, 0, 1, 1])
    p = np.array([0.1, 0.4, 0.35, 0.8])
    d = danh_gia_phan_lop(y, p, 0.5)
    assert d["Precision"] == 1.0 and d["Recall"] == 0.5
    b = bang_nguong(y, p, [0.3, 0.5])
    assert b["Số khách cảnh báo"].tolist() == [3, 1]


def test_ghi_nhat_ky():
    nk = ghi_nhat_ky([], "1", "x", "y", 10, 8)
    assert nk[0]["Số dòng sau"] == 8


if __name__ == "__main__":
    for ten, ham in list(globals().items()):
        if ten.startswith("test_"):
            ham()
            print("ĐẠT:", ten)
