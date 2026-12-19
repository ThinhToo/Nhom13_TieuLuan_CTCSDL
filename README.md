# Nhóm [13] – Dự báo hủy đơn và giảm thất thoát doanh thu cho nhà bán lẻ trực tuyến tại Anh

Tiểu luận học phần **Cấu trúc và Cơ sở dữ liệu** (UEH) – GV: TS. Võ Văn Hải.
Phạm vi: nghiên cứu trường hợp **một** nhà bán lẻ trực tuyến có trụ sở tại Vương quốc Anh (UCI Online Retail II, 01/12/2009 – 09/12/2011). Kết quả không khái quát cho toàn thị trường Anh. "Giá trị hủy ghi nhận" là proxy, không phải doanh thu thất thoát thực tế.

## Cấu trúc thư mục

```
Nhom13_TieuLuan/
├── Nhom13
13

_BaoCao.pdf / Nhom13
13

_BaoCao.docx   Báo cáo
├── Nhom13
13

_Slide.pdf (+ .pptx)               Slide thuyết trình (≤ 12 trang)
├── PhanCong_DanhGiaCheo.xlsx                Mẫu phân công + phiếu đánh giá chéo (để trống, nhóm tự điền)
├── requirements.txt                         Phiên bản thư viện đã dùng
├── utils.py                                 Hàm dùng chung (có docstring, tác giả placeholder)
├── 01_thu_thap.ipynb                        Thu thập: tệp UCI + API Nager.Date (robots.txt, retry, sleep, lưu JSON thô)
├── 02_lam_sach.ipynb                        Làm sạch, gắn nhãn nghiệp vụ, băm mã khách, ghép ngày lễ, SQL, bảng cuối
├── 03_eda_truc_quan.ipynb                   EDA, 10 hình (Matplotlib + Plotly), dashboard HTML
├── 04_mo_hinh.ipynb                         Phân lớp, hồi quy, phân cụm, kịch bản tác động
├── data/raw/                                online_retail_II_2026-12-10.xlsx, nager_publicholidays_GB_2009-2011_<ngày>.json
├── data/processed/                          giao_dich_sach.parquet (*), bang_ngay.csv, ngay_le_GB_2009_2011.csv,
│                                            khach_hang_snapshot.csv (bảng cuối), ket_qua_test_theo_khach.csv
├── outputs/figures | tables | dashboard | models
└── tests/test_utils.py                      Kiểm thử đơn vị cho utils.py
```

(*) **Về dung lượng nộp bài.** Hướng dẫn yêu cầu dữ liệu trên 50 MB phải nộp bằng đường dẫn Google Drive. Dữ liệu thô (45,6 MB) cộng toàn bộ dữ liệu đã xử lý (10,8 MB) vượt 50 MB, nên tệp `Nhom13
13

_TieuLuan.zip` **không chứa** `data/processed/giao_dich_sach.parquet` (8 MB) và bản đệm `data/raw/_cache_online_retail_II.parquet`. Cả hai được sinh lại tất định từ tệp thô khi chạy notebook 01 → 02 (khoảng 1 phút). Nếu giảng viên cần đủ các tệp này, nhóm tự tải lên Google Drive và bổ sung đường dẫn tại đây: `[https://drive.google.com/file/d/1c2BVKAvM81xTu7Q4DpIqI8GQu88dnxOA/view?usp=sharing]`.

Kiểm tra toàn vẹn tệp thô: SHA-256 của `online_retail_II_2026-12-10.xlsx` = `bcbe73b35f5b7babf197fb0cb983a11f5d9ff929078d4aa53d171b1f2df2e980` (notebook 01 in lại giá trị này).

## Cách chạy lại

1. Python ≥ 3.10; cài thư viện: `pip install -r requirements.txt` (thêm `jupyter` nếu muốn mở giao diện notebook).
2. (Tùy chọn) đặt biến môi trường `HASH_SALT` trước khi khởi động Jupyter để đổi "muối" băm mã khách (xem `.env.example`; **không nộp `.env`**). Nếu không đặt, dùng giá trị mặc định trong `utils.py`.
3. Mở thư mục này làm thư mục làm việc và chạy **theo thứ tự** 01 → 02 → 03 → 04 (Kernel → Restart & Run All).
   - Notebook 01 cần Internet để gọi Nager.Date; nếu lỗi mạng, hàm sẽ dùng JSON thô đã lưu trong `data/raw/`.
   - Notebook 01 tạo bản đệm `data/raw/_cache_online_retail_II.parquet` (không nộp kèm, tự sinh lại).
4. Kiểm thử: `python tests/test_utils.py` (hoặc `python -m pytest tests -q` nếu có pytest).

Thời gian chạy đo được ở lần chạy lại toàn bộ khi chuẩn bị (19/12/2026): 01 ≈ 46 giây (đọc Excel), 02 ≈ 15 giây, 03 ≈ 13 giây, 04 ≈ 24 giây. Random Forest dùng `n_jobs=-1`; giữa các lần chạy, vài kết quả có thể lệch ở chữ số thập phân thứ 15–16 do cộng số thực song song (không ảnh hưởng số liệu báo cáo). Trên Windows, tiến trình nền của joblib đôi khi in một traceback `KeyError` của `resource_tracker` ra cửa sổ dòng lệnh; đây là cảnh báo dọn dẹp của thư viện, notebook vẫn chạy hết không lỗi.

## Nguồn dữ liệu

| Nguồn | Đường dẫn | Phương thức | Giấy phép / điều khoản |
|---|---|---|---|
| UCI Online Retail II (Chen, 2019) | https://archive.ics.uci.edu/dataset/502/online+retail+ii | Tải tệp .xlsx (tải 10/12/2026) | CC BY 4.0, DOI 10.24432/C5CG6D |
| Nager.Date Public Holiday API v3 | https://date.nager.at/api/v3/PublicHolidays/{năm}/GB | Gọi API bằng `requests` (truy cập 19/12/2026) | Terms of Service: dự án cá nhân/phi lợi nhuận; robots.txt chặn crawler ở `/api/v` – xem giải trình trong notebook 01 và Chương 2 |

## Bảo mật và liêm chính
- Mã khách hàng gốc được băm SHA-256 và **xóa** khỏi mọi tệp trong `data/processed/`; báo cáo và slide không hiển thị mã khách. Mã gốc vẫn có trong tệp thô công khai của UCI.
- Không có dữ liệu giả; mọi con số trong báo cáo được sinh từ notebook (bảng trong `outputs/tables/`).
- Các con số "tác động" trong Chương 6 là **kịch bản giả định**, đã ghi rõ.
