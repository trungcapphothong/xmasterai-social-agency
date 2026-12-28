"""Agent 1: Strategist Agent — Keyword Research, Trend Mapping & 30-Day 3-Pillar Content Calendar."""

from __future__ import annotations

import csv
import json
from datetime import date, timedelta
from pathlib import Path
from typing import Dict, List, Optional

from xmasterai_agency.agents.base import BaseAgent
from xmasterai_agency.models import (
    CalendarItem,
    ContentPillar,
    ContentPlanOutput,
    KeywordCluster,
    Platform,
    VideoFormat,
)


# Curated 30-day Vietnamese topic bank tailored to XMasterAI TMĐ
# Exact 3-pillar distribution: 15 Giá trị/Giáo dục (50%), 9 Truyền cảm hứng (30%), 6 Chuyển đổi (20%)
_DEFAULT_30_DAY_BLUEPRINT = [
    # --- WEEK 1 ---
    (1, ContentPillar.GIA_TRI_GIAO_DUC, Platform.YOUTUBE_SHORTS, VideoFormat.SHORT_9_16, "60s",
     "Công thức Prompt R-C-D-S-O giúp AI trả lời chuẩn gấp 5 lần",
     "cách viết prompt AI chuẩn", ["prompt R-C-D-S-O", "hướng dẫn AI cho giáo viên", "XMasterAI TMD"],
     "Đừng gõ 1 dòng lệnh cụt lủn nữa nếu không muốn AI trả lời chung chung!",
     "Comment 'RCDSO' để nhận bảng mẫu Prompt miễn phí tại thaydiep.pro", "Lead Magnet + YPP Shorts", None),
    (2, ContentPillar.GIA_TRI_GIAO_DUC, Platform.TIKTOK, VideoFormat.SHORT_9_16, "60s",
     "Biến máy tính cũ 10 năm chạy mượt như mới với Linux Mint hợp pháp",
     "cài linux mint cho máy tính cũ", ["phòng vi tính không vi phạm bản quyền", "tối ưu laptop cũ", "mã nguồn mở"],
     "Máy tính đời cũ giật lag? Đừng vội vứt hay cài Windows crack mất an toàn!",
     "Lưu video và bấm Follow để xem chuỗi seri làm chủ máy tính không crack", "YPP/TikTok Authority", None),
    (3, ContentPillar.TRUYEN_CAM_HUNG, Platform.FACEBOOK_REELS, VideoFormat.SHORT_9_16, "60s",
     "Vì sao học sinh không nên để AI làm bài hộ? Triết lý Thực học - Thực hành",
     "học sinh dùng AI đúng cách", ["AI trong giáo dục", "tư duy phản biện AI", "XMasterAI TMD"],
     "AI giải bài tập trong 3 giây, nhưng điều gì khiến học sinh vẫn thi rớt?",
     "Chia sẻ video này cho đồng nghiệp hoặc phụ huynh cùng suy ngẫm", "Facebook Reels Bonus / Brand Trust", None),
    (4, ContentPillar.CHUYEN_DOI, Platform.SHOPEE_VIDEO, VideoFormat.SHORT_9_16, "75s",
     "Review thực tế Micro thu âm cài áo lọc ồn dưới 500k cho giáo viên & người mới xây kênh",
     "micro thu âm cài áo giá rẻ", ["mic thu âm làm youtube", "micro dạy học online", "affiliate shopee"],
     "Video hay đến mấy mà tiếng rè là người xem lướt ngay trong 2 giây đầu!",
     "Xem đúng mẫu micro thầy đang dùng ở giỏ hàng/link mô tả bên dưới", "Shopee Affiliate", "AFF-MIC-01"),
    (5, ContentPillar.GIA_TRI_GIAO_DUC, Platform.YOUTUBE_LONG, VideoFormat.LONG_16_9, "12 phút",
     "Hướng dẫn toàn tập soạn Kế hoạch bài dạy chuẩn CV 5512 tích hợp AI & Năng lực số",
     "soạn giáo án 5512 bằng AI", ["ứng dụng AI cho giáo viên", "prompt soạn giảng", "giáo dục STEM"],
     "Mất 3 tiếng soạn một tiết giáo án? Xem cách rút xuống còn 20 phút mà vẫn đúng chuẩn 5512!",
     "Tải bộ khung Prompt 5512 miễn phí tại thaydiep.pro và Đăng ký kênh", "YouTube YPP + Digital Product", "DIG-COURSE-01"),
    (6, ContentPillar.TRUYEN_CAM_HUNG, Platform.TIKTOK, VideoFormat.SHORT_9_16, "55s",
     "Hậu trường biến phòng máy cũ thành phòng Lab STEM AI không tốn tiền bản quyền",
     "phòng máy tính trường học linux", ["chuyển đổi số giáo dục", "STEM thực hành", "Thầy Trương Minh Điệp"],
     "Không cần ngân sách tiền tỷ vẫn có phòng Lab Tin học - AI chạy siêu mượt!",
     "Follow kênh để xem toàn bộ quy trình triển khai thực tế", "Brand Authority", None),
    (7, ContentPillar.GIA_TRI_GIAO_DUC, Platform.FACEBOOK_REELS, VideoFormat.SHORT_9_16, "60s",
     "3 mẹo dùng NotebookLM biến 50 trang PDF thành sơ đồ tư duy & câu hỏi ôn tập",
     "cách dùng NotebookLM tiếng Việt", ["AI học tập miễn phí", "tóm tắt PDF bằng AI", "ôn thi thông minh"],
     "Đọc 50 trang tài liệu trước ngày thi? Để NotebookLM giúp bạn tóm gọn trong 60 giây!",
     "Lưu ngay video này để áp dụng cho kỳ kiểm tra sắp tới", "FB Reels Reach", None),
    # --- WEEK 2 ---
    (8, ContentPillar.GIA_TRI_GIAO_DUC, Platform.YOUTUBE_SHORTS, VideoFormat.SHORT_9_16, "60s",
     "Python 15 dòng code tự động phân loại & đổi tên hàng trăm file bài tập học sinh",
     "tự động hóa bằng python cơ bản", ["học python thực chiến", "tin học THPT", "xử lý file python"],
     "Đừng đổi tên thủ công 200 file bài tập nữa — chỉ cần đúng 15 dòng Python!",
     "Lấy mã nguồn chạy trực tiếp tại montinhoc.vercel.app", "YPP Shorts + Ecosystem", None),
    (9, ContentPillar.CHUYEN_DOI, Platform.YOUTUBE_SHORTS, VideoFormat.SHORT_9_16, "65s",
     "Bộ Kit STEM Arduino / ESP32 cho người mới bắt đầu: Nên mua loại nào để không phí tiền?",
     "bộ kit arduino cho người mới", ["học STEM IoT", "ESP32 cho học sinh", "review học cụ STEM"],
     "Đừng mua bộ kit STEM đắt nhất khi mới học — đây là 3 linh kiện thực sự cần thiết!",
     "Link bộ kit chuẩn thầy đã kiểm thử nằm trong mục YouTube Shopping / Mô tả", "YouTube Shopping + Shopee Affiliate", "AFF-STEM-02"),
    (10, ContentPillar.TRUYEN_CAM_HUNG, Platform.YOUTUBE_SHORTS, VideoFormat.SHORT_9_16, "55s",
     "Từ học sinh sợ lập trình đến tự tay làm web điểm danh QR cho cả lớp",
     "dự án STEM học sinh THPT", ["lập trình web học sinh", "diemdanh thaydiep", "thực học thực hành"],
     "Bạn nghĩ học sinh phổ thông chỉ học lý thuyết suông? Xem sản phẩm các em tự làm!",
     "Bình luận ý tưởng dự án STEM bạn muốn thực hiện tiếp theo", "Community Engagement", None),
    (11, ContentPillar.GIA_TRI_GIAO_DUC, Platform.TIKTOK, VideoFormat.SHORT_9_16, "60s",
     "Cách tạo giọng đọc AI tiếng Việt tự nhiên 100% miễn phí bằng Edge-TTS",
     "tạo giọng đọc AI miễn phí tiếng Việt", ["edge-tts python", "làm video faceless", "AI giọng đọc"],
     "Tốn hàng trăm nghìn mỗi tháng mua tool đọc văn bản? Công cụ này miễn phí hoàn toàn!",
     "Comment 'TTS' để nhận câu lệnh mẫu trong bộ tài nguyên XMasterAI", "TikTok Save & Share", None),
    (12, ContentPillar.GIA_TRI_GIAO_DUC, Platform.YOUTUBE_LONG, VideoFormat.LONG_16_9, "14 phút",
     "Tự xây quy trình sản xuất video Faceless bằng FFmpeg + Edge-TTS + Faster-Whisper miễn phí",
     "làm video faceless bằng AI miễn phí", ["ffmpeg tự động ghép video", "faster-whisper tạo phụ đề", "xây kênh youtube 2026"],
     "Tự động hóa 80% khâu dựng video ngắn không cần lộ mặt, chạy mượt ngay trên máy tính phổ thông!",
     "Đăng ký kênh & tải file cấu hình FFmpeg tại mô tả bên dưới", "YouTube YPP + Affiliate Tools", "AFF-MIC-01"),
    (13, ContentPillar.TRUYEN_CAM_HUNG, Platform.FACEBOOK_REELS, VideoFormat.SHORT_9_16, "60s",
     "Cảnh báo 3 cái bẫy MMO lừa đảo 'ngồi không kiếm trăm triệu nhờ AI'",
     "cảnh báo lừa đảo kiếm tiền AI", ["MMO bền vững", "kiếm tiền mạng xã hội thật", "an toàn số"],
     "Ai hứa 'bấm 1 nút AI tự in tiền thụ động 100%' — 99% là muốn lấy tiền học phí của bạn!",
     "Share mạnh tay để người thân và học sinh tránh sập bẫy lừa đảo", "High Share + Trust", None),
    (14, ContentPillar.CHUYEN_DOI, Platform.SHOPEE_VIDEO, VideoFormat.SHORT_9_16, "70s",
     "Đèn LED kẹp bàn học & quay video góc làm việc gọn đẹp dưới 350k",
     "đèn led quay video tại nhà", ["setup góc học tập", "đèn livestream giá rẻ", "shopee video affiliate"],
     "Tại sao cùng một chiếc điện thoại mà video người ta nét căng, còn video mình lại tối mờ?",
     "Bấm vào giỏ hàng Shopee bên dưới để xem thông số đèn CRI >90", "Shopee Affiliate", "AFF-LIGHT-03"),
    # --- WEEK 3 ---
    (15, ContentPillar.GIA_TRI_GIAO_DUC, Platform.TIKTOK, VideoFormat.SHORT_9_16, "60s",
     "Bí quyết tách phụ đề tiếng Việt chuẩn 98% cho video ngắn với Faster-Whisper",
     "tạo phụ đề tự động tiếng Việt", ["faster-whisper", "xuất file srt ass", "edit video nhanh"],
     "Gõ phụ đề từng câu mất cả buổi tối? Đây là cách máy tự xuất file .SRT trong 15 giây!",
     "Lưu video và xem hướng dẫn cài đặt chi tiết trên YouTube XMasterAI TMĐ", "Cross-platform Funnel", None),
    (16, ContentPillar.GIA_TRI_GIAO_DUC, Platform.YOUTUBE_SHORTS, VideoFormat.SHORT_9_16, "60s",
     "SQL dễ hiểu trong 60 giây: 3 câu lệnh SELECT - WHERE - GROUP BY dùng cả đời",
     "học SQL cơ bản trong 1 phút", ["cơ sở dữ liệu lớp 11", "truy vấn SQL", "tin học ứng dụng"],
     "Nhìn bảng dữ liệu 10.000 dòng bị rối? Chỉ cần nhớ đúng 3 từ khóa SQL này!",
     "Thực hành ngay trên phòng lab SQL miễn phí tại thaydiep.pro", "YPP Shorts + Authority", None),
    (17, ContentPillar.TRUYEN_CAM_HUNG, Platform.TIKTOK, VideoFormat.SHORT_9_16, "55s",
     "1% tiến bộ mỗi ngày: Tại sao giáo viên U40-U50 vẫn làm chủ AI cực đỉnh?",
     "giáo viên học AI từ đầu", ["chuyển đổi số nhà giáo", "học tập suốt đời", "XMasterAI TMD"],
     "Nhiều thầy cô nói 'tôi lớn tuổi rồi không học nổi AI đâu' — sự thật hoàn toàn ngược lại!",
     "Gửi lời động viên tới người thầy/cô bạn yêu quý ở phần bình luận", "Brand Affinity", None),
    (18, ContentPillar.GIA_TRI_GIAO_DUC, Platform.FACEBOOK_REELS, VideoFormat.SHORT_9_16, "60s",
     "5 phím tắt trình duyệt & Windows/Linux giúp tiết kiệm 30 phút làm việc mỗi ngày",
     "mẹo tin học văn phòng nhanh", ["phím tắt máy tính", "kỹ năng số đời sống", "năng suất làm việc"],
     "Nếu bạn vẫn dùng chuột đóng mở từng tab một thì bạn đang phí hàng chục giờ mỗi năm!",
     "Lưu lại danh sách 5 phím tắt và thử ngay hôm nay", "Viral Utility", None),
    (19, ContentPillar.CHUYEN_DOI, Platform.YOUTUBE_LONG, VideoFormat.LONG_16_9, "11 phút",
     "Top 5 thiết bị tối thiểu (< 2 triệu) để bắt đầu quay video giáo dục & xây kênh chuẩn nét",
     "thiết bị làm youtube cho người mới", ["combo quay video giá rẻ", "micro đèn tripod", "xây kênh giáo dục"],
     "Đừng mua máy ảnh 30 triệu khi mới bắt đầu! Đây là bộ đồ nghề dưới 2 triệu hiệu quả nhất.",
     "Danh sách link chính hãng minh bạch có trong mô tả + mã ưu đãi", "YouTube Shopping + Shopee Affiliate", "AFF-STAND-04"),
    (20, ContentPillar.GIA_TRI_GIAO_DUC, Platform.YOUTUBE_SHORTS, VideoFormat.SHORT_9_16, "60s",
     "Cấu trúc 3 giây vàng (Hook) quyết định 80% lượt xem của video ngắn",
     "cách viết hook 3 giây đầu", ["tăng view tiktok youtube shorts", "kỹ thuật giữ chân người xem", "SEO video"],
     "90% người mới xây kênh thất bại chỉ vì câu nói đầu tiên quá nhàm chán!",
     "Xem trọn bộ 10 mẫu câu Hook mở đầu trên kênh XMasterAI TMĐ", "Education / Creator Niche", None),
    (21, ContentPillar.TRUYEN_CAM_HUNG, Platform.YOUTUBE_SHORTS, VideoFormat.SHORT_9_16, "60s",
     "Kỷ luật đăng đều 30 ngày thay đổi kênh nhỏ như thế nào?",
     "xây kênh từ con số 0", ["thuật toán youtube tiktok", "kiên trì sáng tạo nội dung", "thực hành AI"],
     "Video đầu tiên chỉ có 12 lượt xem — nhưng đây là lý do bạn tuyệt đối không được dừng lại!",
     "Đăng ký kênh để cùng đồng hành thử thách 30 ngày làm chủ nội dung", "Retention & Follow", None),
    # --- WEEK 4 ---
    (22, ContentPillar.GIA_TRI_GIAO_DUC, Platform.TIKTOK, VideoFormat.SHORT_9_16, "60s",
     "Hướng dẫn kiểm tra bản quyền nhạc & hình ảnh trước khi đăng để tránh tắt kiếm tiền",
     "kiểm tra bản quyền nhạc youtube tiktok", ["chính sách YPP", "tránh gậy bản quyền", "nhạc không bản quyền"],
     "Cày cả năm mới đủ điều kiện bật kiếm tiền rồi bị từ chối chỉ vì 5 giây nhạc nền!",
     "Lưu checklist 3 bước kiểm tra bản quyền trước khi bấm nút Đăng", "Compliance Education", None),
    (23, ContentPillar.CHUYEN_DOI, Platform.SHOPEE_VIDEO, VideoFormat.SHORT_9_16, "65s",
     "Bàn phím cơ gõ êm & chuột công thái học cho giáo viên, lập trình viên làm việc lâu không mỏi tay",
     "bàn phím chuột công thái học giá tốt", ["setup bàn làm việc", "phụ kiện lập trình", "shopee affiliate"],
     "Gõ giáo án & code 6 tiếng mỗi ngày bị đau cổ tay? Đổi ngay 2 món phụ kiện này!",
     "Xem mẫu bàn phím silent và chuột dọc tại giỏ hàng bên dưới", "Shopee Affiliate", "AFF-KB-05"),
    (24, ContentPillar.GIA_TRI_GIAO_DUC, Platform.YOUTUBE_SHORTS, VideoFormat.SHORT_9_16, "60s",
     "SEO YouTube 2026: 3 vị trí đặt từ khóa quan trọng nhất để video tự lên top tìm kiếm",
     "cách SEO video youtube lên top", ["từ khóa youtube", "thẻ tags 500 ký tự", "tối ưu CTR"],
     "Đăng video xong bỏ đó là lãng phí! Chỉ cần 3 phút tối ưu 3 vị trí này để có view thụ động!",
     "Lưu lại công thức SEO Tiêu đề - Mô tả - 500 ký tự Tags", "YPP Shorts", None),
    (25, ContentPillar.TRUYEN_CAM_HUNG, Platform.FACEBOOK_REELS, VideoFormat.SHORT_9_16, "60s",
     "Tại sao dạy con kỹ năng sử dụng AI an toàn quan trọng hơn cấm con dùng máy tính?",
     "hướng dẫn con dùng AI an toàn", ["an toàn số gia đình", "giáo dục thời đại AI", "kỹ năng thế kỷ 21"],
     "Cấm con đụng vào AI không làm con an toàn hơn — mà khiến con tụt hậu khi bước ra đời!",
     "Chia sẻ cho phụ huynh cùng xây dựng môi trường số lành mạnh", "Parenting / Education Share", None),
    (26, ContentPillar.GIA_TRI_GIAO_DUC, Platform.YOUTUBE_LONG, VideoFormat.LONG_16_9, "13 phút",
     "Lộ trình 4 nguồn thu nhập bền vững từ kênh giáo dục: YPP, Affiliate, Stars & Sản phẩm số",
     "cách kiếm tiền từ kênh giáo dục", ["kiếm tiền youtube affiliate", "thuế affiliate việt nam", "xây dựng thương hiệu cá nhân"],
     "Đừng chờ tới 100.000 subscribe mới kiếm được tiền! Đây là lộ trình 4 nguồn thu minh bạch từ ngày đầu.",
     "Tải bảng Excel/Google Sheets theo dõi doanh thu & thuế TNCN tại mô tả", "YPP + Digital Ecosystem", "DIG-TEMPLATE-02"),
    (27, ContentPillar.TRUYEN_CAM_HUNG, Platform.TIKTOK, VideoFormat.SHORT_9_16, "55s",
     "Cách dùng AI phản biện thuật toán cho đội tuyển Học sinh giỏi Tin học (Không chép code)",
     "học sinh giỏi tin học dùng AI", ["luyện thuật toán python", "AI trợ lý học tập", "XMasterAI TMD"],
     "Dùng AI giải bài HSG là tự hại mình — dùng AI làm huấn luyện viên phản biện mới là đỉnh cao!",
     "Comment 'HSG' để xem bộ đề luyện Python tại thaydiep.pro/hsg", "Authority & Niche Appeal", None),
    (28, ContentPillar.GIA_TRI_GIAO_DUC, Platform.FACEBOOK_REELS, VideoFormat.SHORT_9_16, "60s",
     "Cách đồng bộ tự động kịch bản & video sản xuất lên Google Drive bằng AI Agent",
     "tự động hóa google drive bằng AI", ["quản lý file xây kênh", "google apps script", "workflow AI"],
     "Ổ cứng đầy ắp file lung tung không tìm thấy kịch bản cũ? Xem hệ thống 6 thư mục chuẩn Agency!",
     "Lưu sơ đồ 6 thư mục Google Drive chuẩn để áp dụng ngay cho team của bạn", "Tech Workflow Authority", None),
    (29, ContentPillar.CHUYEN_DOI, Platform.YOUTUBE_SHORTS, VideoFormat.SHORT_9_16, "65s",
     "Bộ sách nền tảng Tư duy Lập trình & AI Thực chiến cho học sinh và giáo viên",
     "sách học AI và lập trình cho người mới", ["sách tin học hay", "tự học python", "affiliate sách"],
     "Muốn học AI bài bản mà không bị ngợp bởi tin rác mạng xã hội? Bắt đầu từ 2 cuốn sách này!",
     "Link sách bản quyền chính hãng nằm ở phần mô tả & YouTube Shopping", "YouTube Shopping + CPA/CPS", "AFF-BOOK-06"),
    (30, ContentPillar.TRUYEN_CAM_HUNG, Platform.YOUTUBE_LONG, VideoFormat.LONG_16_9, "10 phút",
     "Tổng kết 30 ngày vận hành hệ thống Agency AI xây kênh & Kế hoạch nâng cấp tháng tiếp theo",
     "báo cáo tăng trưởng kênh 30 ngày", ["phân tích chỉ số youtube tiktok", "tối ưu CTR retention", "XMasterAI TMD"],
     "Sau 30 ngày đăng đều đặn với sự trợ giúp của 5 AI Agent: Chỉ số nào tăng vọt và bài học đắt giá nhất?",
     "Đăng ký kênh & tải bộ mẫu Dashboard KPI miễn phí tại thaydiep.pro", "Community + Retention", "DIG-COURSE-01"),
]


class StrategistAgent(BaseAgent):
    name = "StrategistAgent"
    role_description = "Nghiên cứu từ khóa SEO, xu hướng và lập lịch nội dung 30 ngày theo ma trận 3 trụ cột."

    def run(
        self,
        niche: str = "AI, Tin học, STEM & Xây kênh Giáo dục (XMasterAI TMĐ)",
        days: int = 30,
        start_date: Optional[date] = None,
        output_dir: Optional[Path] = None,
    ) -> ContentPlanOutput:
        start = start_date or date.today()
        out_dir = (output_dir or self.config.output_dir) / self.config.google_drive.folders.planning_seo
        out_dir.mkdir(parents=True, exist_ok=True)

        # Build calendar items from curated 30-day blueprint (sliced/repeated cleanly if days != 30)
        calendar: List[CalendarItem] = []
        pillar_counts: Dict[str, int] = {p.value: 0 for p in ContentPillar}
        keyword_clusters: List[KeywordCluster] = []
        seen_primary_kw: set[str] = set()

        for i in range(days):
            row = _DEFAULT_30_DAY_BLUEPRINT[i % len(_DEFAULT_30_DAY_BLUEPRINT)]
            _, pillar, platform, vformat, duration_lbl, topic, primary_kw, sec_kws, hook, cta, mon_type, aff_id = row
            day_num = i + 1
            pub_date = (start + timedelta(days=i)).isoformat()
            content_id = f"XMA-D{day_num:02d}-{platform.name[:3]}"

            item = CalendarItem(
                day=day_num,
                publish_date=pub_date,
                content_id=content_id,
                pillar=pillar,
                platform=platform,
                video_format=vformat,
                target_duration_label=duration_lbl,
                topic=topic,
                primary_keyword=primary_kw,
                secondary_keywords=list(sec_kws),
                hook_angle=hook,
                cta_goal=cta,
                monetization_type=mon_type,
                affiliate_product_id=aff_id,
            )
            calendar.append(item)
            pillar_counts[pillar.value] = pillar_counts.get(pillar.value, 0) + 1

            if primary_kw not in seen_primary_kw:
                seen_primary_kw.add(primary_kw)
                intent = (
                    "Transactional"
                    if pillar == ContentPillar.CHUYEN_DOI
                    else ("Inspirational" if pillar == ContentPillar.TRUYEN_CAM_HUNG else "Informational")
                )
                comp = "Low" if "5512" in primary_kw or "R-C-D-S-O" in primary_kw or "linux" in primary_kw else "Medium"
                keyword_clusters.append(
                    KeywordCluster(
                        primary_keyword=primary_kw,
                        secondary_keywords=list(sec_kws),
                        search_intent=intent,
                        estimated_competition=comp,
                        target_platforms=[platform],
                        pillar=pillar,
                    )
                )

        # Export CSV (UTF-8 with BOM for Google Sheets & Excel Vietnamese compatibility)
        csv_path = out_dir / "lich_dang_30_ngay_xmasterai.csv"
        with csv_path.open("w", encoding="utf-8-sig", newline="") as fh:
            writer = csv.writer(fh)
            writer.writerow([
                "Ngày",
                "Ngày đăng",
                "Mã nội dung",
                "Trụ cột nội dung",
                "Nền tảng chính",
                "Tỷ lệ khung hình",
                "Thời lượng mục tiêu",
                "Chủ đề / Ý tưởng",
                "Từ khóa chính (SEO)",
                "Từ khóa phụ",
                "Góc Hook 3s đầu",
                "Mục tiêu CTA",
                "Cơ chế Kiếm tiền",
                "Mã SP Affiliate",
                "Trạng thái",
            ])
            for item in calendar:
                writer.writerow([
                    item.day,
                    item.publish_date,
                    item.content_id,
                    item.pillar.value,
                    item.platform.value,
                    item.video_format.value,
                    item.target_duration_label,
                    item.topic,
                    item.primary_keyword,
                    ", ".join(item.secondary_keywords),
                    item.hook_angle,
                    item.cta_goal,
                    item.monetization_type,
                    item.affiliate_product_id or "",
                    item.status,
                ])

        # Export JSON
        json_path = out_dir / "lich_dang_30_ngay_xmasterai.json"
        plan = ContentPlanOutput(
            niche=niche,
            total_days=len(calendar),
            pillar_distribution=pillar_counts,
            keyword_clusters=keyword_clusters,
            calendar=calendar,
            artifact_paths={},
        )

        # Export Keyword & Competitor Strategy Report (.md)
        kw_report_path = out_dir / "bao_cao_tu_khoa_seo_va_doi_thu.md"
        kw_md = self._build_keyword_report_md(niche, calendar, keyword_clusters, pillar_counts)
        kw_report_path.write_text(kw_md, encoding="utf-8")

        plan.artifact_paths = {
            "calendar_csv": str(csv_path),
            "calendar_json": str(json_path),
            "keyword_report_md": str(kw_report_path),
        }
        json_path.write_text(plan.model_dump_json(indent=2), encoding="utf-8")
        return plan

    def _build_keyword_report_md(
        self,
        niche: str,
        calendar: List[CalendarItem],
        clusters: List[KeywordCluster],
        pillar_counts: Dict[str, int],
    ) -> str:
        total = max(len(calendar), 1)
        lines = [
            f"# BÁO CÁO CHIẾN LƯỢC TỪ KHÓA SEO & PHÂN TÍCH ĐỐI THỦ — {self.config.brand.name}",
            "",
            f"- **Chủ sở hữu:** {self.config.brand.owner} (`{self.config.brand.email}`)",
            f"- **Khẩu hiệu:** *{self.config.brand.slogan}*",
            f"- **Ngách trọng tâm:** {niche}",
            f"- **Tổng số nội dung kế hoạch:** {len(calendar)} bài ({calendar[0].publish_date} → {calendar[-1].publish_date})",
            "",
            "## 1. Phân bổ Ma trận 3 Trụ cột Nội dung",
            "",
            "| Trụ cột nội dung | Số lượng | Tỷ lệ (%) | Vai trò trong phễu tăng trưởng |",
            "| :--- | :---: | :---: | :--- |",
        ]
        role_map = {
            ContentPillar.GIA_TRI_GIAO_DUC.value: "Kéo tìm kiếm tự nhiên (SEO), lượt Lưu & Thời gian xem (Watch Time)",
            ContentPillar.TRUYEN_CAM_HUNG.value: "Xây niềm tin thương hiệu cá nhân, tăng tỷ lệ Follow & Chia sẻ",
            ContentPillar.CHUYEN_DOI.value: "Tạo doanh thu Affiliate (Shopee/YouTube Shopping) & Lead về thaydiep.pro",
        }
        for pillar_name, count in pillar_counts.items():
            pct = round((count / total) * 100, 1)
            lines.append(f"| {pillar_name} | {count} | {pct}% | {role_map.get(pillar_name, '')} |")

        lines.extend([
            "",
            "## 2. Bộ Cụm Từ Khóa SEO Ưu Tiên (YouTube Search & TikTok Search)",
            "",
            "| # | Từ khóa chính | Từ khóa phụ (Long-tail) | Ý định tìm kiếm | Độ cạnh tranh | Trụ cột |",
            "| :-: | :--- | :--- | :---: | :---: | :--- |",
        ])
        for idx, kc in enumerate(clusters, 1):
            lines.append(
                f"| {idx} | `{kc.primary_keyword}` | {', '.join(kc.secondary_keywords)} | "
                f"{kc.search_intent} | {kc.estimated_competition} | {kc.pillar.value.split(' (')[0]} |"
            )

        lines.extend([
            "",
            "## 3. Phân tích Khoảng trống Đối thủ (Competitor Gap Analysis)",
            "",
            "| Nhóm kênh hiện có trên thị trường | Điểm mạnh | Điểm yếu / Khoảng trống | Lợi thế cạnh tranh của XMasterAI TMĐ |",
            "| :--- | :--- | :--- | :--- |",
            "| Kênh tin tức AI tổng hợp (AI News) | Bắt trend nhanh, view bùng nổ ngắn hạn | Thiếu quy trình thực hành sâu, dễ lỗi thời sau 1 tuần | Cung cấp quy trình **R-C-D-S-O** & demo thực chiến áp dụng được ngay cho dạy và học |",
            "| Kênh MMO / Kiếm tiền AI đại trà | Tiêu đề giật gân, CTR ban đầu cao | Nhiều nội dung phóng đại, rủi ro tắt kiếm tiền & mất uy tín | Định vị **minh bạch, hợp pháp, nói không với bẫy MMO & phần mềm crack** |",
            "| Kênh Tin học / Giáo dục truyền thống | Kiến thức chuẩn sách giáo khoa | Nhịp dựng chậm, thiếu Hook 3s và chưa tối ưu định dạng 9:16 | Kết hợp **chuẩn sư phạm GDPT 2018 / CV 5512** với nhịp dựng Faceless/Short hiện đại |",
            "",
            "## 4. Chiến thuật Phát hành Đa nền tảng (COPE Framework)",
            "- **Thứ 6 hàng tuần:** Ra mắt 1 video trụ cột YouTube Long (16:9, 10–15 phút) đánh từ khóa Evergreen (giá trị tìm kiếm dài hạn).",
            "- **Hàng ngày (T2–CN):** Phát hành 1 video ngắn 9:16 (30–90s) xoay vòng YouTube Shorts → TikTok → Facebook Reels → Shopee Video.",
            "- **Chống Reused Content:** Xuất file master sạch không watermark từ Production Agent trước khi phân phối riêng từng nền tảng.",
        ])
        return "\n".join(lines) + "\n"

    def summarize_result(self, result: ContentPlanOutput) -> str:
        return (
            f"Generated {result.total_days}-day content calendar with "
            f"{len(result.keyword_clusters)} SEO keyword clusters."
        )
