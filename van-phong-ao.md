# Văn phòng ảo làm content: tài liệu mô tả công cụ

29 thg 12, 2026 · Phong

Bạn giao việc một lần cho AI chính. AI chính chia cho các phòng ban AI tự tìm hiểu, viết bài, làm video rồi tự đăng, lặp lại mỗi ngày, không chờ duyệt. Công cụ chạy ngay trên máy tính của bạn. WordPress, Facebook và YouTube làm được trọn vẹn. **TikTok là ngoại lệ:** quy định của họ không cho công cụ tự làm đăng công khai lên tài khoản của chính mình.

Bản đầu nên làm với WordPress và Facebook, vì hai kênh này ít thủ tục nhất. YouTube và video thêm sau, TikTok làm cuối.

## Một yêu cầu trông như thế nào

Ví dụ bạn gõ: “Viết về cách chọn camera cho cửa hàng nhỏ, đăng web và Facebook, làm thêm video 45 giây”. Kết quả nhận về:

- Một bài web có tiêu đề, mô tả SEO, ảnh đại diện, chuyên mục và nguồn tham khảo.
- Một bài Facebook viết riêng cho Facebook, kèm link về bài web.
- Một video dọc có giọng đọc tiếng Việt và phụ đề, dùng cho YouTube Shorts và TikTok.
- Một bảng kết quả: link từng bài đã đăng, kênh nào lỗi và vì sao.

## Một AI chính, năm phòng ban

Bạn chỉ làm việc với AI chính. AI chính đọc yêu cầu, chia việc cho các AI con trong từng phòng ban, theo dõi rồi báo kết quả lại cho bạn. Bạn không phải giao việc cho từng AI con.

```mermaid
flowchart TD
  B["Bạn giao việc<br/>chủ đề, kênh, giờ đăng"] <--> A["AI chính<br/>chia việc, theo dõi, báo lại"]
  A --> N["Phòng Nghiên cứu<br/>chọn chủ đề, tìm và lưu nguồn"]
  N --> C["Phòng Nội dung<br/>bài web, bài Facebook"]
  C --> V["Phòng Video<br/>kịch bản, ảnh và giọng, dựng video"]
  V --> K["Phòng Kiểm tra<br/>soát nội dung, soát trùng bài"]
  K -->|đạt| D["Phòng Đăng bài<br/>WordPress, Facebook, YouTube, TikTok"]
  K -.->|chưa đạt: làm lại| C
  K -.->|chưa đạt: làm lại| V
  D -.->|báo cáo| A
```

AI chính giao việc và nhận báo cáo từ cả năm phòng. Với TikTok, công cụ chuẩn bị sẵn, bạn bấm đăng.

Bài chưa đạt được viết lại tối đa hai lần. Vẫn chưa đạt thì dừng ở bản nháp và báo cho bạn, không đăng.

| Phòng ban | AI con và việc làm | AI dùng |
| --- | --- | --- |
| **AI chính** | Đọc yêu cầu, chọn kênh, chia việc, báo kết quả | Claude |
| Phòng Nghiên cứu | Chọn chủ đề; tìm thông tin mới và lưu link nguồn | Gemini, có tìm kiếm Google |
| Phòng Nội dung | Viết bài web; viết bài Facebook | Claude |
| Phòng Video | Viết kịch bản; tạo ảnh và giọng đọc; dựng thành MP4 | Claude viết, Gemini tạo ảnh và giọng |
| Phòng Kiểm tra | So bài với nguồn và từ cấm; tìm bài trùng | Claude |
| Phòng Đăng bài | Đăng đúng kênh, đúng giờ, lưu link, thử lại khi lỗi | Không cần AI |

AI chính chỉ gọi phòng ban mà yêu cầu cần tới. Ví dụ việc không có video thì Phòng Video nghỉ. Làm vậy vì mỗi AI con dùng Claude đều tốn thêm hạn mức của gói Pro.

Trước khi viết, các AI con đều đọc **hồ sơ thương hiệu** do bạn điền một lần: giới thiệu, giọng văn, sản phẩm, giá, liên hệ và những điều không được nói.

## Từng kênh tự đăng được tới đâu

| Kênh | Mức tự động | Cần có | Lưu ý |
| --- | --- | --- | --- |
| WordPress | Hoàn toàn | [Mật khẩu ứng dụng](https://developer.wordpress.org/advanced-administration/security/application-passwords/), tạo trong hồ sơ người dùng | Web phải chạy HTTPS, WordPress từ bản 5.6 |
| Facebook Page | Hoàn toàn | App trên Meta và mã truy cập của Page có [quyền đăng bài](https://developers.facebook.com/documentation/pages-api/posts) | App phải ở chế độ Live; ở [chế độ phát triển](https://developers.facebook.com/docs/development/build-and-test/app-modes) người ngoài không thấy bài |
| YouTube | Hoàn toàn | Dự án Google Cloud và một lần đăng nhập kênh | Từ 2/11/2026 video tải lên qua API [không còn bị ép riêng tư](https://developers.google.com/youtube/data/revision_history) |
| TikTok | Một phần | Tải video và caption về, hoặc app TikTok được duyệt | Bạn tự bấm đăng trên điện thoại |

Công cụ này đăng lên Facebook Page, không đăng lên trang cá nhân.

### Vì sao TikTok phải bấm tay

[Quy định của TikTok](https://developers.tiktok.com/doc/content-sharing-guidelines) ghi rõ là không chấp nhận công cụ chỉ để đăng lên tài khoản do chính bạn hoặc nhóm bạn quản lý. App chưa được duyệt chỉ đăng được ở chế độ riêng tư. Có ba cách:

1. **Đăng tay, dùng cho bản đầu.** Công cụ chuẩn bị sẵn video và caption, bạn tải về rồi đăng.
2. **Gửi vào hộp thư TikTok.** Video vào thẳng ứng dụng, bạn mở ra bấm đăng. Cách này [cần TikTok duyệt quyền tải lên](https://developers.tiktok.com/docs/en/content-posting-api-get-started-upload-content) trước, chưa chắc được duyệt.
3. **Dịch vụ trung gian trả phí** đã được TikTok duyệt. Cách này có thể tự đăng công khai, nhưng cần so giá và điều khoản trước khi chọn.

## Tài khoản Claude và Gemini

Bạn có Claude Pro và Google AI Pro. Cả hai đều dùng được cho công cụ này. Chi phí Gemini ước tính nằm trong khoản Google tặng, còn hạn mức Claude cần đo khi chạy thử.

- **Claude Pro:** công cụ gọi chương trình Claude Code cài trên máy bạn, do chính bạn đăng nhập. Phần này [tính vào hạn mức của gói](https://support.claude.com/en/articles/15036540-use-the-claude-agent-sdk-with-your-claude-plan), không cần API key. Tài liệu của Claude có [hướng dẫn chạy bằng script](https://code.claude.com/docs/en/headless) và [chạy theo lịch trên máy](https://code.claude.com/docs/en/desktop-scheduled-tasks).
- **Điều kiện của Claude Pro:** hạn mức dành cho [cá nhân dùng ở mức thông thường](https://code.claude.com/docs/en/legal-and-compliance). Công cụ không được giữ thông tin đăng nhập Claude. Nếu làm thành sản phẩm cho người khác dùng thì phải có API key.
- **Google AI Pro:** công cụ vẫn cần một API key, nhưng gói tặng [10 USD mỗi tháng cho Gemini API](https://aistudio.google.com/docs/google-ai-plans). Khoản này dùng được cho nghiên cứu, ảnh, giọng đọc và video.
- **Cách nhận 10 USD:** mở Google AI Studio bằng tài khoản Gmail trả tiền gói, bấm **Claim monthly credits**, rồi bật thanh toán. Thường phải nạp trước khoảng 5 USD, và số dư phải trên 0 thì khoản tặng mới dùng được.
- **Chưa xác nhận:** trang của Google không ghi khoản tặng có áp dụng ở Việt Nam hay không. Nếu thấy nút **Claim monthly credits** thì tài khoản của bạn có.

### Chi phí ước tính cho một yêu cầu

| Phần việc | Cách tính | Khoảng |
| --- | --- | --- |
| Viết và kiểm tra bằng Claude | Nằm trong gói Claude Pro | 0 USD |
| Nghiên cứu bằng Gemini 3.8 Flash | 20.000 token vào, 3.000 token ra | 0,05 USD |
| Ảnh cho bài và video | 7 ảnh, mỗi ảnh khoảng 0,034 USD | 0,24 USD |
| Giọng đọc 45 giây | Gemini TTS | 0,02 USD |
| **Cộng, video dựng từ ảnh** |  | **0,31 USD** |
| Thay ảnh bằng cảnh quay AI | 45 giây, 0,07 USD mỗi giây ở 720p | thêm khoảng 3,15 USD |

Số token là giả định, cần đo lại khi chạy thật. Giá Gemini lấy từ [bảng giá Google](https://aistudio.google.com/docs/pricing?hl=da), tính theo mức áp dụng từ 1/1/2027. Mỗi ngày một yêu cầu có video dựng từ ảnh thì khoảng 9 USD một tháng, vừa sát trong 10 USD được tặng. Làm nhiều hơn, hoặc dùng cảnh quay AI, thì phần vượt phải trả thêm. Chạy trên máy của bạn nên không tốn tiền thuê máy chủ.

Nên mặc định dựng video từ ảnh, giọng đọc và phụ đề. Cảnh quay AI chỉ bật cho video quan trọng.

## Ra lệnh một lần, chạy mỗi ngày

Một lệnh lặp gồm chủ đề, kênh, giờ chạy và ngày kết thúc nếu có. Ví dụ: “Mỗi ngày 8 giờ sáng viết một bài về camera an ninh, đăng web và Facebook”.

- **Chọn chủ đề con:** mỗi ngày Phòng Nghiên cứu chọn một góc mới trong chủ đề bạn giao và tránh các bài đã đăng. Bạn cũng có thể nhập sẵn danh sách chủ đề.
- **Quản lý lệnh:** tạm dừng, sửa giờ, chạy ngay hoặc xóa bất cứ lúc nào.
- **Báo cáo cuối ngày:** bài nào đã đăng, bài nào lỗi, đã tốn bao nhiêu.
- **Hết ý tưởng:** nếu không còn góc mới, công cụ báo bạn thay vì đăng bài lặp.

### Vì chạy trên máy của bạn

Máy phải bật, có mạng và không ở chế độ ngủ vào giờ chạy. Công cụ tự mở cùng máy tính. Nếu lỡ giờ, công cụ chạy bù một lần khi máy bật lại trong ngày; các ngày đã qua thì bỏ, để không đăng dồn.

Bài viết, video và mã truy cập lưu trên máy bạn. Nội dung cần xử lý vẫn được gửi tới Claude và Gemini, và bài đăng được gửi tới từng kênh.

### Khi Claude Pro hết hạn mức

Claude Pro có [hạn mức theo từng phiên 5 giờ và theo tuần](https://support.claude.com/en/articles/11145838-use-claude-code-with-your-pro-or-max-plan), tính chung với lúc bạn chat. Chưa biết mỗi bài tốn bao nhiêu phần hạn mức, nên cần đo khi chạy thử.

- Hết hạn mức thì công cụ giữ việc đang làm, chờ hạn mức mở lại rồi chạy tiếp. Nếu phải chờ sang ngày sau thì báo bạn.
- Nên đặt giờ chạy vào lúc bạn ít dùng Claude, ví dụ sáng sớm.
- Công cụ không tự mua thêm lượt dùng. Máy cũng không nên đặt sẵn Claude API key, vì Claude Code sẽ dùng key đó và tính tiền riêng.
- Đăng nhập Claude [có thời hạn](https://code.claude.com/docs/en/authentication). Công cụ nhắc bạn đăng nhập lại trước khi hết hạn.

## Tự đăng mà vẫn an toàn

Không ai duyệt trước khi đăng, nên công cụ phải tự chặn các lỗi nặng:

- Giá, số liệu và khuyến mãi chỉ lấy từ hồ sơ thương hiệu hoặc nguồn đã lưu. Không có nguồn thì bỏ câu đó.
- Gặp từ cấm hoặc bài gần trùng với bài cũ thì giữ lại ở bản nháp.
- Mỗi kênh có số bài tối đa một ngày, mỗi tháng có mức chi tối đa cho AI.
- Có nút **Dừng đăng tất cả**, và nút gỡ bài cho WordPress, Facebook và YouTube.
- Khi không chắc bài đã lên hay chưa, công cụ báo bạn kiểm tra, không tự đăng lại để tránh trùng.
- Mật khẩu và mã truy cập được mã hóa, không đưa lên GitHub. Repo `MKT-Auto-Mutil-Agent` đang để công khai.

## Giao diện toàn màn hình

Công cụ mở ra là chiếm toàn màn hình, có nút để thoát. Bạn luôn thấy cả văn phòng và một ô duy nhất để giao việc cho AI chính.

Bản phác màn hình chính, nội dung chỉ là ví dụ:

```text
+-----------------------------------------------------------------------------------+
| Văn phòng ảo    Kết quả · Lịch đăng · Thương hiệu · Kết nối    [Dừng đăng tất cả] |
+-----------------------------------------------------------------------------------+
|                      AI chính: đang chia việc cho Phòng Video                     |
+-----------------------------------------------------------------------------------+
|      Phòng Nghiên cứu     |       Phòng Nội dung      |        Phòng Video        |
|          đã xong          |          đã xong          |     đang viết kịch bản    |
+-----------------------------------------------------------------------------------+
|              Phòng Kiểm tra             |              Phòng Đăng bài             |
|                 đang chờ                |                 đang chờ                |
+-----------------------------------------------------------------------------------+
|   AI chính báo cáo: việc đang làm, link đã đăng, lỗi cần xử lý, chi phí hôm nay   |
+-----------------------------------------------------------------------------------+
|  Giao việc cho AI chính…                                                    [Gửi] |
+-----------------------------------------------------------------------------------+
```

Bấm vào một phòng để xem từng AI con đang làm gì. Phần này chỉ để xem; muốn sửa hay dừng việc, bạn nhắn AI chính. Các mục còn lại mở đè lên văn phòng, đóng lại là về chỗ cũ.

- **Văn phòng:** ô giao việc cho AI chính, trạng thái từng phòng ban và báo cáo.
- **Kết quả:** bài viết, video, link đã đăng, lỗi nếu có.
- **Lịch đăng:** các lệnh lặp hằng ngày và bài sắp đăng, đổi giờ, tạm dừng hoặc hủy.
- **Thương hiệu:** hồ sơ để các AI con đọc trước khi viết.
- **Kết nối:** WordPress, Facebook, YouTube, Claude, Gemini, có nút kiểm tra từng kết nối.

## Thứ tự làm

1. **Bài web và Facebook.** Ra lệnh một lần, mỗi ngày tự nghiên cứu, viết, kiểm tra và đăng. Xong khi một lệnh lặp tự đăng đúng giờ ba ngày liền.
2. **Video và YouTube.** Dựng video dọc từ ảnh, giọng đọc và phụ đề, rồi tự đăng. Video có sẵn để bạn đăng tay lên TikTok.
3. **Số liệu.** Xem lượt xem từng bài để Phòng Nghiên cứu chọn chủ đề tiếp theo tốt hơn.
4. **TikTok.** Xin TikTok duyệt quyền tải lên, hoặc chọn dịch vụ trung gian.

Công cụ là một trang web, code nằm trong repo `MKT-Auto-Mutil-Agent`. Bạn mở nó bằng trình duyệt trên chính máy tính của mình.

## Công nghệ

Công cụ chạy trên một máy cho một người dùng, nên ưu tiên ít phần phải cài và dễ sao lưu.

| Phần | Lựa chọn | Lý do |
| --- | --- | --- |
| Ngôn ngữ | Python | Lo phần chạy nền, lịch và máy chủ web nội bộ; gọi thẳng [Claude Code](https://code.claude.com/docs/en/headless) trên máy |
| Cơ sở dữ liệu | SQLite | Là một file trên máy, không phải cài máy chủ DB, sao lưu bằng cách chép file khi công cụ đã tắt |
| Ảnh và video | Thư mục riêng trên máy | File lớn không làm nặng DB; DB chỉ giữ đường dẫn |
| Dựng video | FFmpeg | Ghép ảnh, giọng đọc và phụ đề thành MP4 ngay trên máy |

DB lưu lệnh lặp, việc của từng AI con, bài viết, nguồn, link đã đăng, chi phí và hồ sơ thương hiệu. Nếu sau này nhiều người dùng chung thì chuyển sang PostgreSQL.

## Bạn cần chuẩn bị

- [ ] Địa chỉ web WordPress và một tài khoản có quyền đăng bài
- [ ] Facebook Page mà bạn là quản trị viên
- [ ] Claude Code cài trên máy, đăng nhập bằng tài khoản Claude Pro
- [ ] Gemini API key trong Google AI Studio, đã bật thanh toán và nhận khoản tặng 10 USD mỗi tháng
- [ ] Kênh YouTube, dùng từ bước 2
- [ ] Thông tin thương hiệu: giới thiệu, sản phẩm, giá, giọng văn, điều không được nói

## Câu hỏi còn mở

- Chỉ mình bạn dùng, hay có thêm nhân viên?
- Website và Page nói về lĩnh vực gì, mỗi ngày muốn đăng mấy bài, lúc mấy giờ?
