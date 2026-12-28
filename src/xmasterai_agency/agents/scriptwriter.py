"""Agent 2: Scriptwriter & SEO Agent — Short (9:16) & Long (16:9) Scripts + SEO Pack + DOCX/MD Export."""

from __future__ import annotations

import re
from pathlib import Path
from typing import List, Optional, Tuple
from docx import Document
from docx.shared import Pt, RGBColor

from xmasterai_agency.agents.base import BaseAgent
from xmasterai_agency.models import (
    CalendarItem,
    ContentPillar,
    Platform,
    ScriptOutput,
    ScriptSection,
    SEOPack,
    VideoFormat,
)


def _slugify(text: str, max_len: int = 45) -> str:
    replacements = {
        "àáạảãâầấậẩẫăằắặẳẵ": "a",
        "èéẹẻẽêềếệểễ": "e",
        "ìíịỉĩ": "i",
        "òóọỏõôồốộổỗơờớợởỡ": "o",
        "ùúụủũưừứựửữ": "u",
        "ỳýỵỷỹ": "y",
        "đ": "d",
    }
    lowered = text.lower()
    for chars, rep in replacements.items():
        for ch in chars:
            lowered = lowered.replace(ch, rep)
    slug = re.sub(r"[^a-z0-9]+", "_", lowered).strip("_")
    return slug[:max_len].strip("_") or "script"


def _platform_subfolder(platform: Platform) -> str:
    mapping = {
        Platform.YOUTUBE_LONG: "YouTube",
        Platform.YOUTUBE_SHORTS: "YouTube",
        Platform.TIKTOK: "TikTok",
        Platform.FACEBOOK_REELS: "Facebook_Reels",
        Platform.SHOPEE_VIDEO: "Shopee_Video",
    }
    return mapping.get(platform, "YouTube")


def enforce_tags_limit(tags: List[str], max_chars: int = 500) -> Tuple[List[str], int]:
    """Ensure comma-separated YouTube tags strictly never exceed 500 characters."""
    cleaned: List[str] = []
    seen: set[str] = set()
    total_len = 0
    for tag in tags:
        t = tag.strip()
        if not t or t.lower() in seen:
            continue
        added_len = len(t) if not cleaned else len(t) + 2  # ", "
        if total_len + added_len > max_chars:
            break
        cleaned.append(t)
        seen.add(t.lower())
        total_len += added_len
    return cleaned, total_len


class ScriptwriterAgent(BaseAgent):
    name = "ScriptwriterAgent"
    role_description = "Biên kịch video 9:16 (30-90s) và 16:9 (8-15p) theo công thức Hook 3s -> Giá trị -> CTA + SEO Pack."

    def run(
        self,
        item: CalendarItem,
        output_dir: Optional[Path] = None,
    ) -> ScriptOutput:
        base_out = (output_dir or self.config.output_dir) / self.config.google_drive.folders.scripts_content
        platform_dir = base_out / _platform_subfolder(item.platform)
        platform_dir.mkdir(parents=True, exist_ok=True)

        if item.video_format == VideoFormat.LONG_16_9:
            sections, target_sec = self._build_long_sections(item)
        else:
            sections, target_sec = self._build_short_sections(item)

        # Optional LLM polish if user enabled Gemini/Ollama/OpenAI
        prompt = self.llm.build_rcdso_prompt(
            role="Biên kịch Video & Chuyên gia SEO Đa nền tảng của XMasterAI TMĐ",
            context=f"Thương hiệu {self.config.brand.name} ({self.config.brand.slogan}), nền tảng {item.platform.value}.",
            data=f"Chủ đề: {item.topic} | Từ khóa: {item.primary_keyword} | Hook: {item.hook_angle} | CTA: {item.cta_goal}",
            standard="Hook 3 giây đầu cực mạnh, tiếng Việt tự nhiên, không phóng đại thu nhập, thẻ tags <= 500 ký tự.",
            output_spec="Chỉ trả về lời bình tự nhiên cho đoạn mở đầu.",
        )
        llm_hook = self.llm.generate(prompt)
        if llm_hook and len(llm_hook.strip()) > 10:
            sections[0].voiceover = llm_hook.strip()

        full_vo = "\n\n".join(s.voiceover for s in sections)
        seo = self._build_seo_pack(item, sections)

        script = ScriptOutput(
            content_id=item.content_id,
            platform=item.platform,
            video_format=item.video_format,
            pillar=item.pillar,
            target_duration_seconds=target_sec,
            hook_3s=sections[0].voiceover,
            sections=sections,
            full_voiceover_text=full_vo,
            cta_text=item.cta_goal,
            seo=seo,
            affiliate_product_id=item.affiliate_product_id,
            artifact_paths={},
        )

        file_stem = f"{item.content_id}_{_slugify(item.topic)}"
        md_path = platform_dir / f"{file_stem}.md"
        docx_path = platform_dir / f"{file_stem}.docx"

        md_path.write_text(self._render_markdown(item, script), encoding="utf-8")
        self._render_docx(item, script, docx_path)

        script.artifact_paths = {
            "script_md": str(md_path),
            "script_docx": str(docx_path),
        }
        return script

    def _build_short_sections(self, item: CalendarItem) -> Tuple[List[ScriptSection], int]:
        sections = [
            ScriptSection(
                section_name="1. HOOK 3 GIÂY ĐẦU (Giữ chân tức thì)",
                time_range="00:00 - 00:03",
                voiceover=item.hook_angle,
                visual_cue="Cận cảnh tiêu đề lớn tương phản cao (#00D4FF trên nền #0B132B), hiệu ứng zoom nhẹ 105%.",
                on_screen_text=item.hook_angle.upper()[:70],
            ),
            ScriptSection(
                section_name="2. BỐI CẢNH & NỖI ĐAU THỰC TẾ",
                time_range="00:03 - 00:12",
                voiceover=(
                    f"Rất nhiều thầy cô, học sinh và người mới khi tìm hiểu về {item.primary_keyword} "
                    f"thường làm theo cảm tính nên vừa tốn thời gian vừa không ra kết quả mong muốn."
                ),
                visual_cue="Hiển thị thẻ so sánh 'Cách làm cũ (mất thời gian)' vs 'Cách làm chuẩn XMasterAI TMĐ'.",
                on_screen_text=f"Vấn đề phổ biến: {item.primary_keyword}",
            ),
            ScriptSection(
                section_name="3. GIÁ TRỊ CỐT LÕI — BƯỚC 1 & BƯỚC 2",
                time_range="00:12 - 00:38",
                voiceover=(
                    f"Để làm chủ chủ đề {item.topic}, hãy áp dụng đúng 3 bước thực hành của hệ sinh thái XMasterAI TMĐ. "
                    f"Bước một: xác định rõ mục tiêu đầu ra và dữ liệu thực tế thay vì yêu cầu chung chung. "
                    f"Bước hai: áp dụng khung chuẩn hóa R-C-D-S-O và công cụ mã nguồn mở hợp pháp để tự động hóa khâu lặp lại."
                ),
                visual_cue="Minh họa trực quan 3 thẻ bước (Bước 1 -> Bước 2 -> Bước 3) cùng từ khóa nổi bật màu vàng #FFB703.",
                on_screen_text="BƯỚC 1: RÕ MỤC TIÊU · BƯỚC 2: CHUẨN HÓA R-C-D-S-O",
            ),
            ScriptSection(
                section_name="4. GIÁ TRỊ CỐT LÕI — BƯỚC 3 & KIỂM CHỨNG",
                time_range="00:38 - 00:52",
                voiceover=(
                    f"Bước ba: luôn kiểm chứng lại kết quả thực tế và tối ưu dần theo phản hồi người xem. "
                    f"Nhớ nguyên tắc Thực học, Thực hành: công nghệ chỉ mạnh khi chính bạn là người làm chủ nó."
                ),
                visual_cue="Hiển thị kết quả demo thực tế và dấu tích xanh xác thực kiểm chứng.",
                on_screen_text="BƯỚC 3: KIỂM CHỨNG · THỰC HỌC - THỰC HÀNH",
            ),
            ScriptSection(
                section_name="5. CALL-TO-ACTION (CTA)",
                time_range="00:52 - 01:02",
                voiceover=(
                    f"{item.cta_goal}. "
                    f"Theo dõi XMasterAI TMĐ để cùng nhau đi trên con đường làm chủ công nghệ bền vững nhé!"
                ),
                visual_cue="Thẻ kết thương hiệu XMasterAI TMĐ + mũi tên chỉ xuống nút Lưu/Follow/Mô tả.",
                on_screen_text=f"XMASTERAI TMĐ · {item.cta_goal[:48]}",
            ),
        ]
        return sections, 62

    def _build_long_sections(self, item: CalendarItem) -> Tuple[List[ScriptSection], int]:
        sections = [
            ScriptSection(
                section_name="1. HOOK 3 GIÂY & CAM KẾT GIÁ TRỊ",
                time_range="00:00 - 00:40",
                voiceover=(
                    f"{item.hook_angle} "
                    f"Trong video hướng dẫn thực chiến hôm nay từ XMasterAI TMĐ, thầy Trương Minh Điệp sẽ đi cùng bạn "
                    f"từng bước một về chủ đề: {item.topic}, giúp bạn áp dụng được ngay sau khi xem xong."
                ),
                visual_cue="Mở đầu 16:9 bằng kết quả demo hoàn chỉnh trong 5 giây đầu, sau đó chuyển sang slide tiêu đề.",
                on_screen_text=f"{item.topic[:68]}",
            ),
            ScriptSection(
                section_name="2. BẢN ĐỒ NỘI DUNG & TƯ DUY NỀN TẢNG",
                time_range="00:40 - 02:30",
                voiceover=(
                    f"Video gồm 4 phần rõ ràng: Phần một là tư duy cốt lõi để không đi sai hướng với {item.primary_keyword}. "
                    f"Phần hai là chuẩn bị công cụ miễn phí, hợp pháp không vi phạm bản quyền. "
                    f"Phần ba là thực hành trực tiếp từng bước. Và phần bốn là danh sách lỗi sai phổ biến cần tránh."
                ),
                visual_cue="Hiển thị lộ trình 4 chương (Chapters) rõ ràng để giữ chân người xem YouTube.",
                on_screen_text="LỘ TRÌNH 4 PHẦN · THỰC HỌC - THỰC HÀNH",
            ),
            ScriptSection(
                section_name="3. THỰC HÀNH CHUYÊN SÂU (STEP-BY-STEP)",
                time_range="02:30 - 08:30",
                voiceover=(
                    f"Bây giờ chúng ta bước vào phần thực hành cốt lõi cho {item.topic}. "
                    f"Trước tiên, áp dụng khung chuẩn hóa R-C-D-S-O gồm Vai trò, Bối cảnh, Dữ liệu thực tế, Tiêu chuẩn và Định dạng đầu ra. "
                    f"Tiếp theo, chuẩn hóa thư mục lưu trữ đồng bộ lên Google Drive để tái sử dụng cho nhiều nền tảng mà không thất lạc dữ liệu. "
                    f"Cuối cùng, kiểm tra kỹ chất lượng âm thanh, hình ảnh và các tiêu chí SEO để video tiếp cận đúng đối tượng cần."
                ),
                visual_cue="Quay màn hình thao tác thật (Screen Recording) phóng to vùng thao tác + khung chú thích màu Cyan.",
                on_screen_text="DEMO THỰC TẾ · KHUNG R-C-D-S-O & QUY TRÌNH CHUẨN",
            ),
            ScriptSection(
                section_name="4. SAI LẦM CẦN TRÁNH & RỦI RO CHÍNH SÁCH",
                time_range="08:30 - 10:30",
                voiceover=(
                    "Có 3 lỗi sai khiến rất nhiều người làm mất công mà không có kết quả: "
                    "Thứ nhất là dùng nhạc hoặc hình ảnh dính bản quyền làm giảm đề xuất hoặc tắt kiếm tiền. "
                    "Thứ hai là chạy theo những lời hứa kiếm tiền thụ động ảo, thiếu bền vững. "
                    "Thứ ba là quên tối ưu 3 giây đầu và phần mô tả chuẩn SEO."
                ),
                visual_cue="Thẻ cảnh báo 3 điểm đỏ (Red Flags) kèm giải pháp khắc phục xanh lá.",
                on_screen_text="3 LỖI SAI CẦN TRÁNH KHI TRIỂN KHAI",
            ),
            ScriptSection(
                section_name="5. TỔNG KẾT & CALL-TO-ACTION",
                time_range="10:30 - 11:30",
                voiceover=(
                    f"Tóm lại, chìa khóa thành công luôn nằm ở sự kiên trì Thực học và Thực hành đều đặn mỗi ngày. "
                    f"{item.cta_goal}. Nếu bạn có câu hỏi, hãy bình luận ngay bên dưới để thầy giải đáp trong video tiếp theo!"
                ),
                visual_cue="Màn hình kết YouTube End-Screen (chừa khung cho 2 video gợi ý + nút Đăng ký kênh).",
                on_screen_text="ĐĂNG KÝ KÊNH XMASTERAI TMĐ · THAYDIEP.PRO",
            ),
        ]
        return sections, 690

    def _build_seo_pack(self, item: CalendarItem, sections: List[ScriptSection]) -> SEOPack:
        kw = item.primary_keyword
        ctr_titles = [
            f"{item.topic[:58]} | XMasterAI TMĐ",
            f"Bí quyết {kw}: Làm chủ trong 3 bước thực chiến (2026)",
            f"Đừng bỏ lỡ cách {kw} chuẩn chỉnh, miễn phí và hiệu quả nhất!",
        ]
        selected_title = ctr_titles[0]

        timestamps_block = "\n".join(f"- {s.time_range} — {s.section_name}" for s in sections)
        description = (
            f"{item.topic} — Hướng dẫn thực chiến từ {self.config.brand.owner} ({self.config.brand.name}).\n"
            f"👉 {item.cta_goal}\n\n"
            f"📌 MỐC THỜI GIAN (TIMESTAMPS):\n{timestamps_block}\n\n"
            f"🌐 HỆ SINH THÁI THỰC HỌC - THỰC HÀNH:\n"
            f"- Cổng học liệu AI & Tin học: https://thaydiep.pro\n"
            f"- Thực hành môn Tin học: https://montinhoc.vercel.app\n"
            f"- Câu lạc bộ Tin học & STEM: https://caulacbotinhoc.vercel.app\n\n"
            f"🔍 Từ khóa chủ đề: {kw}, {', '.join(item.secondary_keywords)}\n"
        )

        raw_tags = [
            kw,
            *item.secondary_keywords,
            "XMasterAI TMD",
            "Thay Truong Minh Diep",
            "Thuc hoc Thuc hanh AI",
            "huong dan AI tieng Viet",
            "xay kenh mang xa hoi",
            "tin hoc STEM",
            item.platform.value,
            "tu dong hoa AI",
            "thaydiep pro",
        ]
        tags, char_count = enforce_tags_limit(raw_tags, max_chars=self.config.seo.max_tags_chars)

        hashtags = [
            "#XMasterAITMD",
            "#ThucHocThucHanhAI",
            f"#{_slugify(kw, 24).replace('_', '')}",
            "#CongNgheGiaoDuc",
        ]
        if item.pillar == ContentPillar.CHUYEN_DOI:
            hashtags.append("#ReviewCongNghe")

        thumbnail = (
            f"Nền tối Deep Navy (#0B132B), chữ nổi 3-4 từ khóa vàng (#FFB703) + cyan (#00D4FF): "
            f"'{kw.upper()[:28]}', kèm biểu tượng minh họa trực quan kết quả trước/sau."
        )
        pinned_comment = (
            f"🎁 {item.cta_goal} — Bạn muốn thầy làm tiếp chủ đề nào về AI, Tin học hoặc xây kênh bền vững? "
            f"Để lại bình luận bên dưới nhé!"
        )

        return SEOPack(
            ctr_titles=ctr_titles,
            selected_title=selected_title,
            description=description,
            tags=tags,
            tags_char_count=char_count,
            hashtags=hashtags,
            thumbnail_concept=thumbnail,
            pinned_comment=pinned_comment,
        )

    def _render_markdown(self, item: CalendarItem, script: ScriptOutput) -> str:
        lines = [
            f"# KỊCH BẢN VIDEO: {item.topic}",
            "",
            f"- **Mã nội dung:** `{script.content_id}`",
            f"- **Nền tảng:** {script.platform.value} (`{script.video_format.value}`)",
            f"- **Trụ cột:** {script.pillar.value}",
            f"- **Thời lượng mục tiêu:** {item.target_duration_label} (~{script.target_duration_seconds}s)",
            f"- **Thương hiệu:** {self.config.brand.name} — *{self.config.brand.slogan}*",
            "",
            "---",
            "## 1. BẢNG PHÂN CẢNH & LỜI BÌNH (HOOK 3S → GIÁ TRỊ → CTA)",
            "",
            "| Thời gian | Phân đoạn | Lời bình (Voiceover) | Gợi ý hình ảnh (Visual Cue) | Chữ trên màn hình |",
            "| :---: | :--- | :--- | :--- | :--- |",
        ]
        for s in script.sections:
            lines.append(
                f"| `{s.time_range}` | **{s.section_name}** | {s.voiceover} | {s.visual_cue} | `{s.on_screen_text}` |"
            )

        lines.extend([
            "",
            "---",
            "## 2. TOÀN VĂN LỜI ĐỌC CHO EDGE-TTS (VOICEOVER SCRIPT)",
            "",
            "```text",
            script.full_voiceover_text,
            "```",
            "",
            "---",
            "## 3. BỘ TỐI ƯU SEO (CTR TITLE · MÔ TẢ · TAGS ≤ 500 KÝ TỰ)",
            "",
            "### 3.1. Gợi ý Tiêu đề chuẩn CTR",
            *[f"- {idx}. {t}" for idx, t in enumerate(script.seo.ctr_titles, 1)],
            "",
            "### 3.2. Mô tả chuẩn SEO",
            "```text",
            script.seo.description.strip(),
            "```",
            "",
            f"### 3.3. Thẻ Tags ({script.seo.tags_char_count}/{self.config.seo.max_tags_chars} ký tự)",
            "```text",
            ", ".join(script.seo.tags),
            "```",
            "",
            f"### 3.4. Hashtags",
            " ".join(script.seo.hashtags),
            "",
            f"### 3.5. Ý tưởng Thumbnail",
            script.seo.thumbnail_concept,
            "",
            f"### 3.6. Bình luận ghim (Pinned Comment)",
            script.seo.pinned_comment,
            "",
        ])
        return "\n".join(lines)

    def _render_docx(self, item: CalendarItem, script: ScriptOutput, docx_path: Path) -> None:
        doc = Document()
        title = doc.add_heading(f"KỊCH BẢN VIDEO: {item.topic}", level=1)
        for run in title.runs:
            run.font.color.rgb = RGBColor(0x0B, 0x13, 0x2B)

        meta = doc.add_paragraph()
        meta.add_run(f"Mã nội dung: ").bold = True
        meta.add_run(f"{script.content_id}   |   ")
        meta.add_run("Nền tảng: ").bold = True
        meta.add_run(f"{script.platform.value} ({script.video_format.value})   |   ")
        meta.add_run("Thời lượng: ").bold = True
        meta.add_run(f"{item.target_duration_label}\n")
        meta.add_run("Trụ cột: ").bold = True
        meta.add_run(f"{script.pillar.value}\n")
        meta.add_run("Hệ sinh thái: ").bold = True
        meta.add_run(f"{self.config.brand.name} — {self.config.brand.slogan}")

        doc.add_heading("1. Phân cảnh & Lời bình (Hook 3s → Giá trị → CTA)", level=2)
        table = doc.add_table(rows=1, cols=4)
        table.style = "Light Grid Accent 1"
        headers = ["Thời gian", "Phân đoạn", "Lời bình (Voiceover)", "Hình ảnh / On-screen Text"]
        for i, h in enumerate(headers):
            cell = table.rows[0].cells[i]
            cell.text = h
            for p in cell.paragraphs:
                for r in p.runs:
                    r.bold = True

        for s in script.sections:
            row = table.add_row().cells
            row[0].text = s.time_range
            row[1].text = s.section_name
            row[2].text = s.voiceover
            row[3].text = f"{s.visual_cue}\n[Text]: {s.on_screen_text}"

        doc.add_heading("2. Bộ SEO & Đóng gói Xuất bản", level=2)
        p_seo = doc.add_paragraph()
        p_seo.add_run("Tiêu đề chọn: ").bold = True
        p_seo.add_run(f"{script.seo.selected_title}\n")
        p_seo.add_run(f"Tags ({script.seo.tags_char_count}/500 ký tự): ").bold = True
        p_seo.add_run(", ".join(script.seo.tags) + "\n")
        p_seo.add_run("Hashtags: ").bold = True
        p_seo.add_run(" ".join(script.seo.hashtags) + "\n")
        p_seo.add_run("Ý tưởng Thumbnail: ").bold = True
        p_seo.add_run(script.seo.thumbnail_concept + "\n")
        p_seo.add_run("Bình luận ghim: ").bold = True
        p_seo.add_run(script.seo.pinned_comment)

        doc.add_heading("3. Mô tả chuẩn SEO", level=2)
        desc_p = doc.add_paragraph(script.seo.description)
        for run in desc_p.runs:
            run.font.size = Pt(10)

        doc.save(str(docx_path))

    def summarize_result(self, result: ScriptOutput) -> str:
        return (
            f"Scripted {result.content_id} ({result.platform.value}, {result.video_format.value}) "
            f"with {result.seo.tags_char_count}/500 tag chars."
        )
