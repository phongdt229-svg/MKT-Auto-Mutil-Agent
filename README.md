# Văn phòng ảo làm content

Giao việc một lần cho AI chính; các phòng ban AI tự nghiên cứu, viết, dựng video, kiểm tra và đăng.
Chạy trên máy của bạn. Mô tả đầy đủ: [van-phong-ao.md](van-phong-ao.md).

## Cần có

- Windows, Python 3.10+ (không cần `pip install`)
- FFmpeg có trong PATH (để làm video)
- Claude Code đã đăng nhập: `claude auth login`
- Gemini API key, chỉ cần cho ảnh đại diện và video

Nghiên cứu mặc định dùng tìm kiếm web của Claude (gói Pro). Muốn dùng Gemini với tìm kiếm Google
thì đổi `research_by` thành `gemini` ở **Kết nối → Model AI**, và phải bật thanh toán cho API key.

## Chạy

```bat
start.bat                        rem mở http://127.0.0.1:8765
python run.py --demo             rem chạy thử: AI và kênh giả, không đăng gì ra ngoài
python run.py --set-password     rem đổi mật khẩu admin
python run.py --autostart        rem tự mở cùng Windows (--no-autostart để bỏ)
```

Tài khoản đăng nhập là `admin`. Mật khẩu lần đầu lấy từ `ADMIN_PASSWORD` trong `.env`,
hoặc đặt trên màn hình đăng nhập.

## Cấu hình

Nhập ở mục **Kết nối**, hoặc chép `.env.example` thành `.env` (giá trị trong `.env` được ưu tiên).
Sửa `.env` xong phải chạy lại công cụ.

| Kênh | Lấy ở đâu |
| --- | --- |
| Gemini | Google AI Studio, tạo API key và bật thanh toán |
| WordPress | Hồ sơ người dùng → Mật khẩu ứng dụng. Web phải chạy HTTPS |
| Facebook | App Meta ở chế độ Live, Page access token có `pages_manage_posts`, `pages_read_engagement` |
| YouTube | Google Cloud: bật YouTube Data API v3, tạo OAuth client loại Desktop app, rồi bấm đăng nhập kênh |
| TikTok | Không cần cấu hình: tải video và caption ở mục Kết quả rồi tự đăng |

Sau đó điền mục **Thương hiệu** và bấm **Kiểm tra** ở từng kết nối.

## Ví dụ lệnh

- `Viết về cách chọn camera cho cửa hàng nhỏ, đăng web và Facebook, làm thêm video 45 giây`
- `Mỗi ngày 8 giờ sáng viết một bài về camera an ninh, đăng web và Facebook`
- `Tạm dừng lệnh lặp số 1`

## Giới hạn hiện tại

- Mô tả SEO được đưa vào phần tóm tắt (excerpt) của WordPress; plugin SEO có ô riêng thì chưa ghi vào.
- Số liệu lượt xem chỉ lấy được từ Facebook và YouTube.
- Cảnh quay AI cho video chưa có; video dựng từ ảnh, giọng đọc và phụ đề.

## Bảo mật

Máy chủ chỉ nghe ở `127.0.0.1`. Khóa nhập trên giao diện được mã hóa bằng Windows DPAPI.
File `.env` lưu khóa dạng chữ thường. `.env` và `data/` không được đưa lên GitHub.
Sao lưu: tắt công cụ rồi chép thư mục `data/` (khóa đã mã hóa chỉ mở được trên tài khoản Windows này).

## Kiểm thử

```bat
python -m unittest discover -s tests -v
```
