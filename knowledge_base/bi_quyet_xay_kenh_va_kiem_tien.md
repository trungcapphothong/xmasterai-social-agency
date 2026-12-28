# KNOWLEDGE BASE: BÍ QUYẾT XÂY KÊNH VÀ KIẾM TIỀN MẠNG XÃ HỘI (XMASTERAI TMĐ)

Tài liệu tri thức nền chuẩn hóa dành cho 5 tác tử AI trong hệ thống Social Media Agency Agent.

---

## 1. Chiến lược Xây dựng Thương hiệu Cá nhân & Hệ sinh thái Kênh
- **Định vị 1 chạm:** Khán giả phải hiểu trong 5 giây đầu vào kênh bạn là ai và kênh giúp họ giải quyết vấn đề gì (*XMasterAI TMĐ — Làm chủ AI, Tin học & STEM thực chiến*).
- **Ma trận nội dung 3 trụ cột (50 / 30 / 20):**
  1. **50% Giá trị / Giáo dục:** Thủ thuật AI miễn phí, Tin học ứng dụng, Python/STEM, tối ưu máy tính không vi phạm bản quyền, mẹo đời sống số → kéo lượt Lưu (Save), Chia sẻ (Share) và Thời gian xem (Watch Time).
  2. **30% Truyền cảm hứng:** Chuyện lớp học chuyển đổi số, hành trình làm chủ công nghệ từ con số 0, tư duy "Thực học - Thực hành" → xây niềm tin & tỷ lệ theo dõi (Follow Rate).
  3. **20% Chuyển đổi (Monetization):** Review trung thực phụ kiện/học cụ (micro thu âm, đèn, sách Tin học/AI, bộ kit STEM Arduino/ESP32, bàn phím/chuột học tập) gắn link Affiliate Shopee/YouTube Shopping & điều hướng về khóa học/tài nguyên trên `thaydiep.pro`.
- **Nguyên tắc nhất quán đa nền tảng (COPE — Create Once, Publish Everywhere):**
  - 1 chủ đề trụ cột dài (YouTube 16:9, 8–15 phút) → cắt/biên kịch thành 3–5 video ngắn (9:16, 30–90 giây) phát hành đồng bộ lên YouTube Shorts, TikTok, Facebook Reels và Shopee Video (phiên bản review học cụ/thiết bị).

## 2. Công thức Biên kịch & SEO Video Chuẩn Thuật toán
- **Quy tắc 3 giây vàng (Hook 3s):**
  - Đánh thẳng vào kết quả, nghịch lý hoặc lỗi sai phổ biến (VD: *"Đừng gõ Prompt theo kiểu này nữa nếu không muốn AI trả lời chung chung!"*).
  - Tuyệt đối không mở đầu rườm rà kiểu *"Xin chào các bạn đã quay trở lại với kênh..."*.
- **Cấu trúc giữ chân (Retention Architecture):**
  - Video ngắn (30–90s): `Hook (0–3s) → Bối cảnh/Nỗi đau (3–10s) → 3 bước thực hành cốt lõi (10–65s) → CTA rõ ràng (65–75s)`.
  - Video dài (8–15 phút): `Hook + Cam kết giá trị (0–30s) → Bản đồ nội dung (30s–1m) → 3–4 Chương thực hành kèm demo màn hình (1m–11m) → Sai lầm cần tránh (11m–13m) → Tổng kết & CTA nhận tài liệu (13m–15m)`.
- **Chuẩn SEO YouTube / TikTok:**
  - **Tiêu đề chuẩn CTR:** Dưới 65–70 ký tự, chứa từ khóa chính ở 35 ký tự đầu, kết hợp con số hoặc lợi ích cụ thể.
  - **Mô tả chuẩn SEO:** 2 dòng đầu chứa từ khóa chính + CTA (hiển thị trước nút "Xem thêm"), có mốc thời gian (Timestamps/Chapters) cho video dài, và khối link Affiliate kèm tuyên bố minh bạch.
  - **Thẻ Tags:** Tổng độ dài **không vượt quá 500 ký tự** (giới hạn cứng của YouTube Studio), trộn giữa từ khóa dài (long-tail) và từ khóa thương hiệu (`XMasterAI TMD`, `Thay Truong Minh Diep`).

## 3. Quy trình Sản xuất Tự động (Faceless / Hybrid Pipeline)
- **Giọng đọc AI tự nhiên:** Sử dụng `Edge-TTS` (`vi-VN-NamMinhNeural` cho phong cách nam dứt khoát, `vi-VN-HoaiMyNeural` cho phong cách giải thích nhẹ nhàng), tốc độ `+3%` đến `+6%` để giữ nhịp độ cuốn hút trên video ngắn.
- **Phụ đề chuẩn xác:** Dùng `Faster-Whisper` hoặc `WordBoundary` của Edge-TTS xuất `.SRT` (phụ đề tải lên YouTube) và `.ASS` (phụ đề thiết kế đẹp đốt thẳng vào khung hình 9:16).
- **Âm thanh & Hình ảnh bằng FFmpeg:**
  - Tự động ưu tiên tăng tốc phần cứng (`h264_nvenc` cho GPU NVIDIA, `h264_vaapi` cho GPU Intel/AMD trên Linux Mint/Ubuntu) và dự phòng `libx264` chất lượng cao.
  - Nhạc nền miễn phí bản quyền (CC0 / YouTube Audio Library) được trộn ở mức **~10% (`volume=0.10`)**, chuẩn hóa giọng đọc bằng `loudnorm` (-16 LUFS) và đi qua bộ giới hạn `alimiter` để đảm bảo **không bao giờ vỡ tiếng (clipping)**.

## 4. Kiếm tiền Bền vững, Kiểm duyệt Rủi ro & Pháp lý
- **Đa dạng hóa nguồn thu (Không phụ thuộc 1 nguồn):**
  1. **YouTube Partner Program (YPP):** 1.000 subscribers + 4.000 giờ xem công khai (12 tháng) hoặc 10 triệu lượt xem Shorts (90 ngày).
  2. **Facebook Reels / Stars / In-Stream Ads:** Tuân thủ Chính sách Kiếm tiền Đối tác (không reup video có logo TikTok/Douyin).
  3. **Affiliate Marketing (Shopee Affiliate, YouTube Shopping, CPA/CPS):** Doanh thu đến sớm nhất ngay từ khi kênh còn nhỏ nếu đánh đúng từ khóa có ý định mua hàng (review micro, bộ kit STEM, sách, phần mềm hợp pháp).
  4. **Sản phẩm số & Hệ sinh thái riêng:** Tài liệu Prompt R-C-D-S-O, khóa học thực hành trên `thaydiep.pro`.
- **Kiểm duyệt rủi ro nền tảng (Compliance Guardrails):**
  - **Chống Reused Content (Nội dung sử dụng lại):** Luôn thêm bình luận giá trị giáo dục mới, đồ họa riêng của XMasterAI TMĐ, không ghép clip không biến đổi.
  - **Bản quyền âm thanh/hình ảnh:** Chỉ dùng stock Pexels/Pixabay/ComfyUI tự sinh hoặc ảnh chụp màn hình tự quay.
  - **Cảnh báo bẫy MMO lừa đảo:** Cấm tuyệt đối các cụm từ hứa hẹn thu nhập ảo, làm giàu nhanh, cá cược, crack phần mềm, tool buff tương tác.
- **Tuân thủ pháp lý & Thuế tại Việt Nam:**
  - **Minh bạch quảng cáo:** Gắn nhãn `#QuangCao` / `#TiepThiLienKet` và ghi rõ câu miễn trừ trách nhiệm Affiliate trong phần mô tả.
  - **Nghĩa vụ thuế thu nhập:** Ghi chép đầy đủ sổ theo dõi hoa hồng Affiliate / doanh thu nền tảng; lưu ý khấu trừ thuế TNCN 10% tại nguồn đối với khoản chi trả từ 2.000.000 VNĐ/lần trở lên và tổng hợp quyết toán theo quy định hiện hành của cơ quan thuế Việt Nam.
