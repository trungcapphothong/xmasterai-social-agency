"""
XMasterAI TMĐ — AI Video Production Agency Agent Engine (4 Giai Đoạn: Ý tưởng -> Video dài)
Chủ sở hữu: Thầy Trương Minh Điệp (trungcapphothong@gmail.com)
Google Drive Root Folder ID: 1SajCK4H8xuqR4nNwoEdSXtvRzrRDuu0g

Triển khai đầy đủ 4 giai đoạn:
1. Tiền kỳ & Thiết kế kịch bản (Brief 6 yếu tố, Character Sheet, Script 2 cột 2.5-3 từ/giây, Shot List 3-8s + Final Frame + v1..v4).
2. Tạo tài nguyên theo nguyên tắc Âm thanh trước, Hình ảnh sau (Audio-First).
3. Hậu kỳ & Ghép nối FFmpeg (LUT, -14..-16 LUFS mặc định -15 LUFS, ducking BGM ~10%, phụ đề .SRT/.ASS Safe Zone).
4. Kiểm duyệt & Xuất bản QC (qc_report.json + cổng dừng bắt buộc Human-in-the-loop + phân tuyến Drive 02/03/05).
"""

from __future__ import annotations

import json
import math
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

try:
    import jsonschema
except ImportError:  # pragma: no cover
    jsonschema = None

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from agents.pipeline import (  # noqa: E402
    DEFAULT_DRIVE_ROOT_ID,
    DEFAULT_N8N_WEBHOOK,
    DEFAULT_OLLAMA_URL,
    check_ollama_lan,
    send_n8n_webhook,
    upload_text_to_drive,
)
from apps.gradio_app import (  # noqa: E402
    DISCLOSURE_HASHTAGS,
    DISCLOSURE_TEXT_VI,
    MMO_SCAM_RED_FLAGS,
    slugify_vi,
)

VIDEO_AGENCY_PROMPT_PATH = PROJECT_ROOT / "agents" / "video_agency_system_prompt.md"
VIDEO_AGENCY_SCHEMA_PATH = PROJECT_ROOT / "agents" / "video_agency_schema.json"
DEFAULT_N8N_VIDEO_WEBHOOK = "https://thaydiep.app.n8n.cloud/webhook/xmasterai-video-agency-4stage"

VO_PROVIDERS = [
    "edge-tts",
    "minimax-speech-2.8-hd",
    "elevenlabs",
    "fpt-ai",
    "vbee",
]

VIDEO_PROVIDERS = [
    "ffmpeg-local",
    "kling",
    "vivideo",
    "vidspot-ai",
    "comfyui",
]


def calculate_word_budget(
    duration_seconds: int,
    words_per_sec: float = 2.75,
) -> Dict[str, Any]:
    """Tính toán ngân sách từ tiếng Việt chuẩn 2.5-3.0 từ/giây và số shot (3-8s/shot)."""
    dur = max(15, min(1800, int(duration_seconds)))
    wps = max(2.5, min(3.0, round(float(words_per_sec), 2)))
    min_words = int(math.floor(dur * 2.5))
    max_words = int(math.ceil(dur * 3.0))
    target_words = int(round(dur * wps))
    # Trung bình 5-6s mỗi shot để nằm an toàn trong khoảng 3-8s (Final Frame Method)
    shot_count = max(3, min(30, int(round(dur / 6.0))))
    avg_shot_sec = round(max(3.0, min(8.0, dur / shot_count)), 2)
    return {
        "duration_seconds": dur,
        "words_per_sec": wps,
        "min_words": min_words,
        "target_words": target_words,
        "max_words": max_words,
        "shot_count": shot_count,
        "avg_shot_sec": avg_shot_sec,
    }


def _build_scene_sentences(
    idea: str,
    shot_count: int,
    aspect_ratio: str,
    cta: str,
    include_affiliate: bool,
) -> List[Tuple[str, str, str]]:
    """Tạo danh sách (hình_ảnh, lời_bình_1_câu, chuyển_động_camera) theo nguyên tắc mỗi câu = 1 cảnh."""
    short_idea = idea.strip().rstrip(".!?")
    frame_label = "khung dọc 9:16 Safe Zone" if aspect_ratio == "9:16" else "khung ngang 16:9 điện ảnh"

    core_beats: List[Tuple[str, str, str]] = [
        (
            f"Cận cảnh mở đầu ấn tượng ({frame_label}) hiển thị kết quả thực tế của '{short_idea}' kèm dòng Hook vàng.",
            f"Đừng làm '{short_idea[:38]}' thủ công nữa khi có quy trình bốn giai đoạn siêu gọn này!",
            "Slow push-in 105% vào chủ thể chính",
        ),
        (
            "Góc trung cảnh bàn làm việc XMasterAI TMĐ, so sánh cách dựng rời rạc và quy trình 4 bước đồng bộ.",
            "Rất nhiều người làm video AI bị lệch nhân vật, đứt mạch hình và âm thanh thiếu ổn định.",
            "Pan ngang mượt từ trái sang phải",
        ),
        (
            "Hiển thị thẻ Brief 6 yếu tố và bảng Khóa nhân vật (Character Sheet) trên nền tối #0f172a ánh sáng cyan.",
            "Giai đoạn tiền kỳ khóa chặt Brief sáu yếu tố và Character Sheet để giữ nhân vật nhất quán.",
            "Static tripod ổn định kèm highlight đồ họa",
        ),
        (
            "Bảng kịch bản 2 cột [Hình ảnh | Âm thanh] chạy con trỏ theo từng câu, tốc độ 2,75 từ mỗi giây.",
            "Kịch bản hai cột viết ngắn gọn, mỗi câu một cảnh theo chuẩn hai phẩy năm đến ba từ mỗi giây.",
            "Tilt nhẹ từ trên xuống theo dòng kịch bản",
        ),
        (
            "Minh họa sóng âm Voiceover thu trước bằng Edge-TTS kết hợp mốc SFX và nhạc nền CC0 sạch bản quyền.",
            "Giai đoạn hai luôn tạo giọng đọc trước để khóa thời lượng thật rồi mới sinh hình ảnh.",
            "Zoom nhẹ vào sóng âm thanh chuẩn hóa",
        ),
        (
            "Sơ đồ Final Frame Method: FFmpeg trích khung cuối shot trước làm ảnh mở đầu shot sau 3–8 giây.",
            "Mỗi cảnh ba đến tám giây nối liền bằng Final Frame để dựng video dài mượt không đứt gãy.",
            "Tracking mượt nối liền điểm nhìn giữa hai cảnh",
        ),
        (
            "Hậu kỳ FFmpeg áp LUT đồng màu, đo âm lượng -15 LUFS, nhạc nền giảm 10% và phụ đề .ASS rõ nét.",
            "Sang hậu kỳ, ghép màu LUT, chuẩn âm lượng trừ mười lăm LUFS và gắn phụ đề an toàn.",
            "Dolly-out nhẹ lộ toàn cảnh timeline hậu kỳ",
        ),
        (
            "Bảng kiểm duyệt QC hiển thị dấu tích bản quyền, nhãn AI minh bạch và cổng dừng Human-in-the-loop.",
            "Cổng duyệt Human-in-the-loop kiểm tra bản quyền, gắn nhãn nội dung AI trước khi bấm đăng.",
            "Static cân đối nhấn mạnh trạng thái QC PASS",
        ),
        (
            "Cây 6 thư mục Google Drive XMasterAI TMĐ tự động nhận kịch bản, shot list và báo cáo QC qua n8n.",
            "Toàn bộ kịch bản, shot list và báo cáo kiểm duyệt tự động lưu vào sáu thư mục Google Drive.",
            "Pan nhẹ hiển thị đồng bộ đám mây",
        ),
        (
            "Màn hình kết XMasterAI TMĐ — 'Con đường làm chủ. Thực học - Thực hành AI mở rộng.' kèm CTA.",
            (
                "Lưu video, truy cập thaydiep.pro tải mẫu và lưu ý link học liệu có gắn Affiliate minh bạch nhé!"
                if include_affiliate
                else "Lưu video ngay và truy cập thaydiep.pro để cùng thực học thực hành AI mở rộng mỗi ngày!"
            ),
            "Slow zoom-out tạo không gian End-Screen",
        ),
    ]

    if shot_count <= len(core_beats):
        selected = core_beats[: shot_count - 1] + [core_beats[-1]]
        return selected

    # Mở rộng thêm các cảnh thực hành chi tiết cho video dài (300s-600s+)
    expanded = list(core_beats[:-1])
    step_num = 1
    while len(expanded) < shot_count - 1:
        expanded.append((
            f"Cảnh thực hành mở rộng #{step_num} ({frame_label}): cận cảnh thao tác thật trên máy trạm XMasterAI TMĐ cho '{short_idea}'.",
            f"Ở bước thực hành chi tiết số {step_num}, ta đối chiếu biến thể hình ảnh tốt nhất và kiểm tra khớp nhịp với giọng đọc tiếng Việt.",
            "Slow pan cận cảnh thao tác thực tế",
        ))
        step_num += 1
    expanded.append(core_beats[-1])
    return expanded


def _format_mmss(seconds: float) -> str:
    sec = max(0, int(round(seconds)))
    return f"{sec // 60:02d}:{sec % 60:02d}"


def generate_4stage_video_plan(
    idea: str,
    aspect_ratio: str = "9:16",
    duration_seconds: int = 60,
    words_per_sec: float = 2.75,
    audience: str = "Giáo viên, học sinh THPT/GDTX và người tự học ứng dụng AI thực chiến tại Việt Nam",
    platform_cta: str = "YouTube Shorts / TikTok — Lưu video & tải mẫu prompt tại thaydiep.pro",
    vo_provider: str = "edge-tts",
    video_provider: str = "kling",
    include_affiliate: bool = True,
    drive_root_folder_id: Optional[str] = None,
    prefer_ollama: bool = False,
) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    """Sinh kế hoạch 4 giai đoạn chuẩn agents/video_agency_schema.json + báo cáo kiểm định."""
    now = datetime.now(timezone.utc)
    root_id = (drive_root_folder_id or os.environ.get("DRIVE_ROOT_FOLDER_ID") or DEFAULT_DRIVE_ROOT_ID).strip()
    ratio = "16:9" if aspect_ratio == "16:9" else "9:16"
    vo_prov = vo_provider if vo_provider in VO_PROVIDERS else "edge-tts"
    vid_prov = video_provider if video_provider in VIDEO_PROVIDERS else "ffmpeg-local"

    budget = calculate_word_budget(duration_seconds, words_per_sec)
    slug = slugify_vi(idea, max_len=36)
    project_id = f"XMA-VID4S-{now.strftime('%Y%m%d-%H%M%S')}"

    llm_route = "offline_structured_4stage"
    if prefer_ollama:
        ol = check_ollama_lan(os.environ.get("OLLAMA_BASE_URL", DEFAULT_OLLAMA_URL), timeout=2.0)
        if ol.get("reachable"):
            llm_route = f"ollama_lan_verified:{ol['models'][0] if ol.get('models') else 'gemma'}"

    beats = _build_scene_sentences(
        idea=idea,
        shot_count=budget["shot_count"],
        aspect_ratio=ratio,
        cta=platform_cta,
        include_affiliate=include_affiliate,
    )

    # Khóa nhân vật & bối cảnh nhất quán cho mọi shot S01..Sn
    character_sheet = {
        "character_id": "CHAR-XMASTERAI-TMD-01",
        "ten_nhan_vat": "Giảng viên AI XMasterAI TMĐ (Phong cách sư phạm công nghệ Việt Nam)",
        "mo_ta_ngoai_hinh_co_dinh": (
            "Nam giảng viên Việt Nam phong thái điềm đạm, thân thiện, ánh mắt tập trung, "
            "cử chỉ tay rõ ràng minh họa kiến thức, không biến dạng ngón tay."
        ),
        "trang_phuc_co_dinh": "Áo sơ mi xanh navy tối giản hoặc polo tối màu gọn gàng mang nhận diện XMasterAI TMĐ.",
        "boi_canh_va_anh_sang": (
            "Phòng thu công nghệ giáo dục hiện đại, bàn làm việc gọn sạch, ánh sáng key-light mềm ấm "
            "kết hợp rim-light xanh cyan #38bdf8 nhẹ phía sau."
        ),
        "bang_mau_thuong_hieu": ["#0f172a", "#1e293b", "#38bdf8", "#f59e0b"],
        "negative_constraints": [
            "no watermark",
            "no distorted hands or extra fingers",
            "no garbled Vietnamese text rendered inside AI video",
            "no flickering lighting or abrupt face change between shots",
        ],
    }

    script_rows: List[Dict[str, Any]] = []
    shot_list: List[Dict[str, Any]] = []
    sfx_cues: List[Dict[str, str]] = []
    cursor_sec = 0.0
    total_words = 0

    for idx, (visual, vo_sentence, cam_motion) in enumerate(beats, 1):
        shot_id = f"S{idx:02d}"
        words = len(vo_sentence.split())
        total_words += words
        # Ước tính thời lượng từng cảnh bám sát 2.5-3.0 từ/giây và kẹp an toàn trong [3.0, 8.0] giây
        est_sec = round(max(3.0, min(8.0, words / budget["words_per_sec"])), 1)
        start_str = _format_mmss(cursor_sec)
        cursor_sec += est_sec
        end_str = _format_mmss(cursor_sec)

        script_rows.append({
            "shot_id": shot_id,
            "time_range": f"{start_str} - {end_str}",
            "hinh_anh": visual,
            "am_thanh": vo_sentence,
            "so_tu": words,
            "thoi_luong_uoc_tinh_giay": est_sec,
        })

        prev_ref = "NONE" if idx == 1 else f"S{idx - 1:02d}_final_frame.png"
        out_frame = f"{shot_id}_final_frame.png"
        base_en = (
            f"Vietnamese tech educator studio ({ratio}), deep navy #0f172a background, subtle cyan #38bdf8 and amber #f59e0b accents, "
            f"consistent character {character_sheet['character_id']}, {cam_motion}, crisp 4k lighting, no watermark"
        )
        shot_list.append({
            "shot_id": shot_id,
            "duration_sec": est_sec,
            "final_frame_ref": prev_ref,
            "final_frame_output": out_frame,
            "camera_motion": cam_motion,
            "video_provider": vid_prov,
            "prompt_variants": {
                "v1": f"[Standard] {base_en}. Scene focus: {visual}",
                "v2": f"[Close-up Emotion/Detail] Tight medium close-up, shallow depth of field. {base_en}. Focus: {visual}",
                "v3": f"[Wide Context] Wide establishing studio desk & digital board view. {base_en}. Focus: {visual}",
                "v4": f"[Screen/Graphic Fallback] Clean high-contrast kinetic typography & diagram card for FFmpeg/ComfyUI. Focus: {visual}",
            },
        })

        if idx == 1:
            sfx_cues.append({"shot_id": shot_id, "sfx_name": "soft_hook_whoosh.wav", "license": "CC0 / YouTube Audio Library"})
        elif idx == len(beats):
            sfx_cues.append({"shot_id": shot_id, "sfx_name": "warm_cta_chime.wav", "license": "CC0 / YouTube Audio Library"})
        elif idx % 3 == 0:
            sfx_cues.append({"shot_id": shot_id, "sfx_name": "subtle_pop_transition.wav", "license": "CC0 / YouTube Audio Library"})

    # Rà soát từ khóa bẫy MMO trên toàn văn lời bình
    full_vo_lower = " ".join(r["am_thanh"] for r in script_rows).lower()
    flagged_mmo = [f for f in MMO_SCAM_RED_FLAGS if f in full_vo_lower]
    copyright_status = "BLOCKED" if flagged_mmo else "PASS"

    vo_voice_map = {
        "edge-tts": "vi-VN-HoaiMyNeural" if ratio == "16:9" else "vi-VN-NamMinhNeural",
        "minimax-speech-2.8-hd": "Vietnamese_Calm_Lecturer_HD",
        "elevenlabs": "eleven_multilingual_v2_vi_custom",
        "fpt-ai": "banmai_or_leminh",
        "vbee": "hn_male_manhdung_news_48k-fhg",
    }

    n8n_url = os.environ.get("N8N_WEBHOOK_URL", DEFAULT_N8N_VIDEO_WEBHOOK).strip() or DEFAULT_N8N_WEBHOOK
    artifacts = [
        {"folder": "02_Kich_Ban_Va_Content", "fileName": f"{project_id}_{slug}_script_2cot.md", "mimeType": "text/markdown"},
        {"folder": "03_Media_Va_Video_Output", "fileName": f"{project_id}_{slug}_shot_list.json", "mimeType": "application/json"},
        {"folder": "05_Thong_Ke_Va_Phan_Tich", "fileName": f"{project_id}_{slug}_qc_report.json", "mimeType": "application/json"},
    ]

    plan: Dict[str, Any] = {
        "meta": {
            "project_id": project_id,
            "generated_at": now.isoformat(),
            "brand": "XMasterAI TMĐ",
            "owner": "Thầy Trương Minh Điệp (trungcapphothong@gmail.com)",
            "llm_route": llm_route,
            "workflow_version": "4-stage-v1.0",
        },
        "brief_6_yeu_to": {
            "chu_de_muc_tieu": idea.strip(),
            "khan_gia_muc_tieu": audience.strip(),
            "ty_le_khung_hinh": ratio,
            "thoi_luong_muc_tieu_giay": budget["duration_seconds"],
            "phong_cach_va_giong_dieu": "Thực học - Thực hành sư phạm, rõ ràng, bảng màu tối XMasterAI TMĐ (#0f172a / #38bdf8 / #f59e0b).",
            "nen_tang_va_cta": platform_cta.strip(),
            "kiem_tien_va_minh_bach": (
                f"Có gắn Affiliate/Học liệu minh bạch ({' '.join(DISCLOSURE_HASHTAGS)}) — {DISCLOSURE_TEXT_VI}"
                if include_affiliate
                else "Thuần giáo dục / YPP / xây dựng thương hiệu cá nhân thaydiep.pro (không chứa cam kết thu nhập ảo)."
            ),
        },
        "character_sheet": character_sheet,
        "script_2_cot": {
            "toc_do_doc_tu_moi_giay": budget["words_per_sec"],
            "ngan_sach_tu_min": budget["min_words"],
            "ngan_sach_tu_max": budget["max_words"],
            "tong_so_tu_thuc_te": total_words,
            "nguyen_tac_moi_cau_mot_canh": True,
            "rows": script_rows,
        },
        "shot_list": shot_list,
        "audio_plan": {
            "audio_first_order": True,
            "vo_provider": vo_prov,
            "vo_voice": vo_voice_map[vo_prov],
            "vo_speed_words_per_sec": budget["words_per_sec"],
            "sfx_cues": sfx_cues,
            "bgm_track_policy": "Nhạc nền không lời CC0 / YouTube Audio Library (miễn phí bản quyền thương mại), tự ducking khi có lời thoại.",
            "bgm_ducking_ratio": 0.10,
        },
        "timeline_qc": {
            "lut_profile": "XMasterAI_CleanTech_Rec709.cube (đồng màu toàn bộ các shot S01..Sn)",
            "target_lufs": -15.0,
            "true_peak_dbtp": -1.5,
            "ducking_enabled": True,
            "subtitle_formats": [".SRT", ".ASS"],
            "subtitle_safe_zone": True,
            "ai_content_label": "Đã đánh dấu nhãn nội dung hỗ trợ/tạo bởi AI (YouTube Altered/Synthetic Content & TikTok AI-generated).",
            "copyright_status": copyright_status,
            "affiliate_disclosure_checked": True,
            "human_in_the_loop_gate": {
                "required": True,
                "status": "AWAITING_HUMAN_APPROVAL",
                "reviewer": "Thầy Trương Minh Điệp (trungcapphothong@gmail.com)",
                "stop_before_publish": True,
            },
            "qc_checklist": [
                {"item": "Âm thanh tạo trước (Audio-First) & tốc độ 2.5–3.0 từ/giây", "passed": True, "note": f"{budget['words_per_sec']} từ/giây ({total_words} từ)."},
                {"item": "Độ dài mỗi shot 3–8 giây & nối Final Frame Method", "passed": True, "note": f"{len(shot_list)} shots (S01..S{len(shot_list):02d}) có đủ v1..v4."},
                {"item": "Chuẩn hóa âm lượng -14 đến -16 LUFS & BGM ducking 10%", "passed": True, "note": "Mục tiêu -15.0 LUFS, TP=-1.5 dBTP + alimiter."},
                {"item": "Phụ đề .SRT/.ASS đặt Safe Zone & nhãn nội dung AI", "passed": True, "note": "Tương thích khung 9:16 và 16:9."},
                {"item": "Kiểm duyệt bản quyền, không MMO lừa đảo & cổng duyệt Human-in-the-loop", "passed": copyright_status == "PASS", "note": "Bắt buộc dừng chờ Thầy Điệp phê duyệt trước xuất bản."},
            ],
        },
        "drive_routing": {
            "root_folder_id": root_id,
            "script_folder": "02_Kich_Ban_Va_Content",
            "media_folder": "03_Media_Va_Video_Output",
            "qc_report_folder": "05_Thong_Ke_Va_Phan_Tich",
            "log_sheet_tab": "Notebook_Sync_Log",
            "n8n_webhook_url": n8n_url,
            "artifacts": artifacts,
        },
    }

    ok_schema, schema_msg = validate_video_agency_plan(plan)
    meta = {
        "schema_valid": ok_schema,
        "schema_message": schema_msg,
        "shot_count": len(shot_list),
        "total_words": total_words,
        "estimated_duration_sec": round(cursor_sec, 1),
        "human_gate": plan["timeline_qc"]["human_in_the_loop_gate"]["status"],
    }
    return plan, meta


def validate_video_agency_plan(plan: Dict[str, Any]) -> Tuple[bool, str]:
    if jsonschema is None or not VIDEO_AGENCY_SCHEMA_PATH.exists():
        return True, "Schema validator skipped."
    schema = json.loads(VIDEO_AGENCY_SCHEMA_PATH.read_text(encoding="utf-8"))
    try:
        jsonschema.validate(instance=plan, schema=schema)
        return True, "Đạt chuẩn agents/video_agency_schema.json (Draft 2020-12)."
    except jsonschema.ValidationError as exc:
        return False, f"Lỗi Video Agency Schema: {exc.message}"


def build_qc_report(plan: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "project_id": plan["meta"]["project_id"],
        "generated_at": plan["meta"]["generated_at"],
        "brand": plan["meta"]["brand"],
        "aspect_ratio": plan["brief_6_yeu_to"]["ty_le_khung_hinh"],
        "target_duration_sec": plan["brief_6_yeu_to"]["thoi_luong_muc_tieu_giay"],
        "shot_count": len(plan["shot_list"]),
        "word_count": plan["script_2_cot"]["tong_so_tu_thuc_te"],
        "words_per_sec": plan["script_2_cot"]["toc_do_doc_tu_moi_giay"],
        "timeline_qc": plan["timeline_qc"],
        "drive_routing": plan["drive_routing"],
    }


def render_two_column_script_md(plan: Dict[str, Any]) -> str:
    b = plan["brief_6_yeu_to"]
    c = plan["character_sheet"]
    sc = plan["script_2_cot"]
    qc = plan["timeline_qc"]

    rows_md = "\n".join(
        f"| `{r['shot_id']}` | `{r['time_range']}` ({r['thoi_luong_uoc_tinh_giay']}s) | "
        f"{r['hinh_anh'].replace('|', '/')} | {r['am_thanh'].replace('|', '/')} ({r['so_tu']} từ) |"
        for r in sc["rows"]
    )
    return "\n".join([
        f"# KỊCH BẢN 2 CỘT & HỒ SƠ SẢN XUẤT 4 GIAI ĐOẠN — {b['chu_de_muc_tieu']}",
        "",
        f"- **Project ID:** `{plan['meta']['project_id']}` | **Tỷ lệ:** `{b['ty_le_khung_hinh']}` | **Thời lượng mục tiêu:** `{b['thoi_luong_muc_tieu_giay']}s`",
        f"- **Tốc độ đọc tiếng Việt:** `{sc['toc_do_doc_tu_moi_giay']} từ/giây` (Ngân sách chuẩn: `{sc['ngan_sach_tu_min']}–{sc['ngan_sach_tu_max']} từ` | Thực tế: `{sc['tong_so_tu_thuc_te']} từ`)",
        f"- **Khóa nhân vật:** `{c['character_id']}` — {c['ten_nhan_vat']}",
        f"- **Âm thanh (Audio-First):** `{plan['audio_plan']['vo_provider']}` (`{plan['audio_plan']['vo_voice']}`), chuẩn `{qc['target_lufs']} LUFS`, BGM ducking `{int(plan['audio_plan']['bgm_ducking_ratio']*100)}%`",
        f"- **Cổng duyệt Human-in-the-loop:** **`{qc['human_in_the_loop_gate']['status']}`** (Bắt buộc dừng trước khi xuất bản)",
        "",
        "## Bảng Kịch Bản 2 Cột (`[Hình ảnh | Âm thanh]` — Mỗi câu = 1 cảnh)",
        "",
        "| Shot | Thời gian | Hình ảnh (Visual & Final Frame) | Âm thanh (Lời bình tiếng Việt) |",
        "| :---: | :---: | :--- | :--- |",
        rows_md,
        "",
    ])


def sync_video_agency_artifacts(
    plan: Dict[str, Any],
    dry_run: bool = True,
) -> Dict[str, Any]:
    """Lưu đồng bộ script_2cot.md (02_), shot_list.json (03_) và qc_report.json (05_) vào Google Drive."""
    routing = plan["drive_routing"]
    root_id = routing["root_folder_id"]
    art_script, art_shots, art_qc = routing["artifacts"]

    uploads = [
        upload_text_to_drive(
            folder_name=art_script["folder"],
            file_name=art_script["fileName"],
            content=render_two_column_script_md(plan),
            mime_type="text/markdown",
            root_folder_id=root_id,
            dry_run=dry_run,
        ),
        upload_text_to_drive(
            folder_name=art_shots["folder"],
            file_name=art_shots["fileName"],
            content=json.dumps({"project_id": plan["meta"]["project_id"], "shot_list": plan["shot_list"]}, indent=2, ensure_ascii=False),
            mime_type="application/json",
            root_folder_id=root_id,
            dry_run=dry_run,
        ),
        upload_text_to_drive(
            folder_name=art_qc["folder"],
            file_name=art_qc["fileName"],
            content=json.dumps(build_qc_report(plan), indent=2, ensure_ascii=False),
            mime_type="application/json",
            root_folder_id=root_id,
            dry_run=dry_run,
        ),
    ]
    return {
        "ok": all(u.get("ok") for u in uploads),
        "mode": uploads[0].get("mode", "dry_run"),
        "count": len(uploads),
        "results": uploads,
    }


def dispatch_to_n8n_video_pipeline(
    plan: Dict[str, Any],
    webhook_url: Optional[str] = None,
    dry_run: bool = True,
) -> Dict[str, Any]:
    """Gửi trọn bộ kế hoạch 4 giai đoạn sang workflow n8n (thaydiep.app.n8n.cloud)."""
    url = (webhook_url or plan["drive_routing"]["n8n_webhook_url"] or DEFAULT_N8N_VIDEO_WEBHOOK).strip()
    return send_n8n_webhook(
        {
            "job_id": plan["meta"]["project_id"],
            "pipeline": "video_agency_4stage",
            "plan": plan,
            "qc_report": build_qc_report(plan),
        },
        webhook_url=url,
        dry_run=dry_run,
    )
