#!/usr/bin/env python3
"""
XMasterAI TMĐ — Social Media Agency Agent (Gradio Studio App)
Chủ sở hữu: Thầy Trương Minh Điệp (trungcapphothong@gmail.com)
Google Drive Root Folder ID: 1SajCK4H8xuqR4nNwoEdSXtvRzrRDuu0g
Tham chiếu: Bí Quyết Xây Kênh và Kiếm Tiền Mạng Xã Hội

Chạy cục bộ hoặc Google Colab:
    python apps/gradio_app.py
    python apps/gradio_app.py --share --port 7860
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import mimetypes
import os
import re
import sys
import unicodedata
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import requests

try:
    import jsonschema
except ImportError:  # pragma: no cover
    jsonschema = None

# Ensure src/ is importable if running directly from repo root or Colab
PROJECT_ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = PROJECT_ROOT / "src"
if SRC_DIR.exists() and str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

PROMPTS_PATH = PROJECT_ROOT / "agents" / "prompts" / "agency_prompts.json"
SCHEMA_PATH = PROJECT_ROOT / "agents" / "schemas" / "output_schema.json"
LOGS_DIR = PROJECT_ROOT / "logs"
HISTORY_FILE = LOGS_DIR / "gradio_history.json"
EXPORTS_DIR = PROJECT_ROOT / "tmp" / "gradio_exports"

DEFAULT_DRIVE_ROOT_ID = "1SajCK4H8xuqR4nNwoEdSXtvRzrRDuu0g"
DEFAULT_ACCOUNT_EMAIL = "trungcapphothong@gmail.com"
DEFAULT_N8N_WEBHOOK = "https://thaydiep.app.n8n.cloud/webhook/xmasterai-social-render"
DEFAULT_OLLAMA_URL = "http://192.168.1.168:11434"

STANDARD_FOLDERS = [
    "00_Quan_Tri_He_Thong",
    "01_Ke_Hoach_Va_SEO",
    "02_Kich_Ban_Va_Content",
    "03_Media_Va_Video_Output",
    "04_Affiliate_Va_Kiem_Tien",
    "05_Thong_Ke_Va_Phan_Tich",
]

PLATFORM_SUBFOLDERS = {
    "YouTube": "YouTube",
    "TikTok": "TikTok",
    "Facebook Reels": "Facebook_Reels",
    "Shopee Video": "Shopee_Video",
}

PILLARS = [
    "Giá trị / Giáo dục (AI, Tin học, STEM, Đời sống)",
    "Truyền cảm hứng (Thực học - Thực hành)",
    "Chuyển đổi (Affiliate / Sản phẩm số)",
]

DISCLOSURE_TEXT_VI = (
    "Lưu ý minh bạch: Một số đường link bên dưới là liên kết tiếp thị (Affiliate). "
    "Khi bạn mua hàng qua link, kênh XMasterAI TMĐ có thể nhận hoa hồng nhỏ để duy trì "
    "sản xuất nội dung miễn phí mà bạn không tốn thêm chi phí nào."
)
DISCLOSURE_HASHTAGS = ["#QuangCao", "#TiepThiLienKet", "#XMasterAITMD"]
TAX_NOTE_VI = (
    "Nghĩa vụ thuế VN: Ghi nhận đầy đủ hoa hồng Affiliate/YPP/Stars; lưu chứng từ khấu trừ "
    "thuế TNCN 10% tại nguồn đối với khoản chi trả vãng lai >= 2.000.000 VNĐ/lần và quyết toán thuế cuối năm."
)

MMO_SCAM_RED_FLAGS = [
    "cam kết thu nhập",
    "kiếm tiền thụ động 100%",
    "không cần làm gì vẫn có tiền",
    "làm giàu sau 1 đêm",
    "nhân đôi tài khoản",
    "chắc chắn 100% giàu",
    "bí mật nhà cái",
    "tool buff view",
    "hack follow",
    "bẻ khóa phần mềm",
    "crack bản quyền",
]

COPYRIGHT_RED_FLAGS = [
    "reup video",
    "tải video tiktok có logo",
    "nhạc trend có bản quyền",
    "windows crack",
    "office crack",
]

EDUCATIONAL_WARNING_CUES = [
    "cảnh báo",
    "bẫy",
    "tránh",
    "đừng",
    "không nên",
    "nói không",
    "lừa đảo",
]

AFFILIATE_CATALOG: Dict[str, Dict[str, str]] = {
    "AFF-MIC-01": {
        "id": "AFF-MIC-01",
        "name": "Micro thu âm cài áo không dây lọc ồn chủ động (Type-C / Lightning)",
        "network": "Shopee Affiliate",
        "url": "https://s.shopee.vn/xmasterai-micro-cai-ao",
    },
    "AFF-STEM-02": {
        "id": "AFF-STEM-02",
        "name": "Bộ Kit Học tập STEM IoT ESP32 / Arduino UNO R3 đầy đủ cảm biến",
        "network": "YouTube Shopping",
        "url": "https://s.shopee.vn/xmasterai-kit-stem-esp32",
    },
    "AFF-LIGHT-03": {
        "id": "AFF-LIGHT-03",
        "name": "Đèn LED kẹp bàn quay video CRI >90 bảo vệ mắt",
        "network": "Shopee Affiliate",
        "url": "https://s.shopee.vn/xmasterai-den-led-cri90",
    },
    "AFF-KB-05": {
        "id": "AFF-KB-05",
        "name": "Combo Bàn phím cơ Silent & Chuột công thái học chống mỏi cổ tay",
        "network": "Shopee Affiliate",
        "url": "https://s.shopee.vn/xmasterai-ban-phim-silent",
    },
    "DIG-COURSE-01": {
        "id": "DIG-COURSE-01",
        "name": "Kho tài nguyên Thực học - Thực hành AI & Khung Prompt R-C-D-S-O",
        "network": "XMasterAI Digital",
        "url": "https://thaydiep.pro/ai",
    },
}

DRIVE_SCOPES = ["https://www.googleapis.com/auth/drive"]


# ==============================================================================
# 1. CẤU HÌNH & TIỆN ÍCH CỐT LÕI
# ==============================================================================

def load_runtime_config() -> Dict[str, str]:
    """Đọc cấu hình hiện tại từ biến môi trường (ưu tiên .env nếu có)."""
    env_file = PROJECT_ROOT / ".env"
    file_vars: Dict[str, str] = {}
    if env_file.exists():
        for line in env_file.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            file_vars[k.strip()] = v.strip().strip('"').strip("'")

    def _get(key: str, default: str = "") -> str:
        return os.environ.get(key) or file_vars.get(key) or default

    return {
        "DRIVE_ROOT_FOLDER_ID": _get("DRIVE_ROOT_FOLDER_ID", DEFAULT_DRIVE_ROOT_ID),
        "ACCOUNT_EMAIL": _get("ACCOUNT_EMAIL", DEFAULT_ACCOUNT_EMAIL),
        "APPS_SCRIPT_WEBHOOK_URL": _get("APPS_SCRIPT_WEBHOOK_URL", ""),
        "APPS_SCRIPT_API_TOKEN": _get("APPS_SCRIPT_API_TOKEN", ""),
        "N8N_WEBHOOK_URL": _get("N8N_WEBHOOK_URL", DEFAULT_N8N_WEBHOOK),
        "GEMINI_API_KEY": _get("GEMINI_API_KEY", ""),
        "OLLAMA_BASE_URL": _get("OLLAMA_BASE_URL", DEFAULT_OLLAMA_URL),
    }


def save_runtime_config(
    drive_root_id: str,
    account_email: str,
    apps_script_url: str,
    apps_script_token: str,
    n8n_url: str,
    gemini_key: str,
    ollama_url: str,
    persist_env_file: bool = False,
) -> Tuple[Dict[str, str], str]:
    """Cập nhật biến môi trường runtime (và tùy chọn lưu tệp .env đã được .gitignore chặn)."""
    cfg = {
        "DRIVE_ROOT_FOLDER_ID": (drive_root_id or DEFAULT_DRIVE_ROOT_ID).strip(),
        "ACCOUNT_EMAIL": (account_email or DEFAULT_ACCOUNT_EMAIL).strip(),
        "APPS_SCRIPT_WEBHOOK_URL": (apps_script_url or "").strip(),
        "APPS_SCRIPT_API_TOKEN": (apps_script_token or "").strip(),
        "N8N_WEBHOOK_URL": (n8n_url or DEFAULT_N8N_WEBHOOK).strip(),
        "GEMINI_API_KEY": (gemini_key or "").strip(),
        "OLLAMA_BASE_URL": (ollama_url or DEFAULT_OLLAMA_URL).strip(),
    }
    for k, v in cfg.items():
        os.environ[k] = v

    note = "Đã lưu cấu hình vào phiên làm việc hiện tại (biến môi trường runtime)."
    if persist_env_file:
        env_path = PROJECT_ROOT / ".env"
        lines = [
            "# Tệp cấu hình cục bộ XMasterAI TMĐ (đã bị chặn trong .gitignore — không commit)",
            *[f"{k}={v}" for k, v in cfg.items()],
            "",
        ]
        env_path.write_text("\n".join(lines), encoding="utf-8")
        note = f"Đã lưu cấu hình vào biến môi trường và tệp cục bộ `{env_path.name}` (gitignored)."
    return cfg, note


def slugify_vi(text: str, max_len: int = 42) -> str:
    nfd = unicodedata.normalize("NFD", str(text or ""))
    no_marks = "".join(ch for ch in nfd if unicodedata.category(ch) != "Mn")
    no_marks = no_marks.replace("đ", "d").replace("Đ", "D").lower()
    slug = re.sub(r"[^a-z0-9]+", "_", no_marks).strip("_")
    return (slug[:max_len].strip("_")) or "noi_dung"


def enforce_tags_limit(tags: List[str], max_chars: int = 500) -> Tuple[List[str], int]:
    cleaned: List[str] = []
    seen: set[str] = set()
    total = 0
    for raw in tags:
        t = str(raw or "").strip()
        if not t or t.lower() in seen:
            continue
        added = len(t) if not cleaned else len(t) + 2
        if total + added > max_chars:
            break
        cleaned.append(t)
        seen.add(t.lower())
        total += added
    return cleaned, total


def load_prompts_config() -> Dict[str, Any]:
    if PROMPTS_PATH.exists():
        return json.loads(PROMPTS_PATH.read_text(encoding="utf-8"))
    return {"agents": {}}


def validate_against_schema(payload: Dict[str, Any]) -> Tuple[bool, str]:
    if jsonschema is None or not SCHEMA_PATH.exists():
        return True, "Schema validator skipped (jsonschema chưa cài hoặc thiếu schema)."
    schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
    try:
        jsonschema.validate(instance=payload, schema=schema)
        return True, "Đạt chuẩn JSON Schema Draft 2020-12 (output_schema.json)."
    except jsonschema.ValidationError as exc:
        return False, f"Lỗi Schema: {exc.message}"


# ==============================================================================
# 2. ENGINE 5 AGENT + COMPLIANCE CHECK + LỊCH 30 NGÀY CSV
# ==============================================================================

def run_compliance_check(payload: Dict[str, Any]) -> Dict[str, Any]:
    """Kiểm duyệt chính sách YPP/TikTok/FB Reels, chống bẫy MMO lừa đảo, Tags <= 500 & công khai Affiliate."""
    sw = payload["scriptwriter"]
    seo = sw["seo"]
    title = seo.get("selected_title", "")
    vo = sw.get("full_voiceover", "")
    desc = seo.get("description", "")
    tags = seo.get("tags", [])
    tags_joined = ", ".join(tags)
    full_lower = f"{title}\n{vo}\n{desc}".lower()

    issues: List[Dict[str, str]] = []
    risk_score = 0

    for phrase in MMO_SCAM_RED_FLAGS:
        idx = full_lower.find(phrase)
        if idx != -1:
            window = full_lower[max(0, idx - 60) : idx + len(phrase) + 40]
            if any(cue in window for cue in EDUCATIONAL_WARNING_CUES):
                issues.append({
                    "severity": "LOW",
                    "category": "Cảnh báo MMO (Ngữ cảnh giáo dục)",
                    "message": f"Có cụm từ nhạy cảm '{phrase}' nhưng thuộc ngữ cảnh cảnh báo giáo dục.",
                    "recommendation": "Giữ nguyên giọng điệu cảnh báo, tránh cắt câu tách rời khi làm phụ đề ngắn.",
                })
                risk_score += 5
            else:
                issues.append({
                    "severity": "CRITICAL",
                    "category": "Vi phạm chính sách chống lừa đảo MMO",
                    "message": f"Phát hiện cụm từ cấm/phóng đại thu nhập: '{phrase}'.",
                    "recommendation": "Xóa lời hứa thu nhập ảo; thay bằng chia sẻ kỹ năng Thực học - Thực hành minh bạch.",
                })
                risk_score += 50

    for phrase in COPYRIGHT_RED_FLAGS:
        idx = full_lower.find(phrase)
        if idx != -1:
            window = full_lower[max(0, idx - 50) : idx + len(phrase) + 35]
            if not any(cue in window for cue in EDUCATIONAL_WARNING_CUES):
                issues.append({
                    "severity": "HIGH",
                    "category": "Rủi ro Bản quyền & Reused Content",
                    "message": f"Đề cập '{phrase}' có nguy cơ bị tắt kiếm tiền YPP / Facebook Reels.",
                    "recommendation": "Chỉ dùng nhạc CC0/YouTube Audio Library và phần mềm nguồn mở hợp pháp.",
                })
                risk_score += 30

    if len(tags_joined) > 500:
        issues.append({
            "severity": "MEDIUM",
            "category": "Giới hạn nền tảng SEO (YouTube Tags)",
            "message": f"Tổng độ dài thẻ Tags hiện là {len(tags_joined)}/500 ký tự.",
            "recommendation": "Cắt bớt thẻ phụ để tổng độ dài <= 500 ký tự.",
        })
        risk_score += 15

    aff_product = payload.get("compliance", {}).get("affiliate_product")
    has_aff_signal = (
        bool(aff_product)
        or payload["meta"]["platform"] == "Shopee Video"
        or "Chuyển đổi" in payload["strategist"]["pillar"]
        or bool(re.search(r"shopee\.vn|s\.shopee|affiliate|tiếp thị|giỏ hàng", desc, flags=re.I))
    )
    has_disc_text = bool(re.search(r"lưu ý minh bạch|liên kết tiếp thị|hoa hồng|affiliate", desc, flags=re.I))
    has_disc_tag = bool(re.search(r"#quangcao|#tiepthilienket", desc, flags=re.I)) or any(
        re.search(r"#quangcao|#tiepthilienket", h, flags=re.I) for h in seo.get("hashtags", [])
    )
    affiliate_disclosed = has_disc_text and has_disc_tag

    if has_aff_signal and not affiliate_disclosed:
        issues.append({
            "severity": "HIGH",
            "category": "Thiếu công khai minh bạch Affiliate / Quảng cáo",
            "message": "Nội dung có yếu tố tiếp thị liên kết nhưng thiếu tuyên bố minh bạch hoặc nhãn #QuangCao / #TiepThiLienKet.",
            "recommendation": "Bật tùy chọn công khai Affiliate hoặc bấm bổ sung nhãn minh bạch trước khi lưu Drive.",
        })
        risk_score += 25

    risk_score = min(100, risk_score)
    has_critical = any(i["severity"] == "CRITICAL" for i in issues)
    if has_critical or risk_score >= 50:
        status, approved = "BLOCKED", False
    elif issues:
        status, approved = "WARN", True
    else:
        status, approved = "PASS", True

    payload["compliance"] = {
        "status": status,
        "approved": approved,
        "risk_score": risk_score,
        "affiliate_required": has_aff_signal,
        "affiliate_disclosed": affiliate_disclosed,
        "affiliate_product": aff_product,
        "disclosure_text": DISCLOSURE_TEXT_VI if affiliate_disclosed else "",
        "disclosure_hashtags": list(DISCLOSURE_HASHTAGS) if affiliate_disclosed else [],
        "issues": issues,
        "tax_note": TAX_NOTE_VI,
    }
    return payload["compliance"]


def _generate_offline_payload(
    platform: str,
    video_format: str,
    pillar: str,
    topic: str,
    affiliate_id: str,
    include_disclosure: bool,
    drive_root_id: str,
) -> Dict[str, Any]:
    now = datetime.now(timezone.utc)
    stamp = now.strftime("%Y%m%d-%H%M%S")
    pcode = platform.replace(" ", "")[:3].upper()
    content_id = f"XMA-{pcode}-{stamp}"
    slug = slugify_vi(topic)
    is_long = video_format == "16:9"
    aff_product = AFFILIATE_CATALOG.get(affiliate_id) if affiliate_id and affiliate_id != "NONE" else None

    primary_kw = topic.split(":")[0].strip()[:55] or "ứng dụng AI thực chiến"
    secondary_kws = [
        f"{primary_kw} thực chiến",
        "XMasterAI TMD",
        "Thực học Thực hành AI",
        f"xây kênh {platform}",
    ]

    hook_3s = (
        f"Bạn đang tốn hàng giờ cho '{primary_kw}'? Trong video này, thầy Trương Minh Điệp chia sẻ quy trình 3 bước làm chủ thực tế!"
        if is_long
        else f"Đừng làm '{primary_kw}' theo cách cũ tốn thời gian nữa — áp dụng ngay 3 bước chuẩn XMasterAI TMĐ sau đây!"
    )

    if is_long:
        sections = [
            {
                "name": "1. Hook 3s & Cam kết giá trị",
                "time_range": "00:00 - 00:40",
                "voiceover": hook_3s,
                "visual_cue": "Demo kết quả hoàn chỉnh 16:9 ngay 5 giây đầu kèm tiêu đề nổi bật.",
                "on_screen_text": primary_kw.upper(),
            },
            {
                "name": "2. Tư duy Thực học - Thực hành & Công cụ miễn phí hợp pháp",
                "time_range": "00:40 - 03:00",
                "voiceover": f"Trước khi thao tác chi tiết về {topic}, ta cần nắm vững tư duy làm chủ công nghệ và chỉ sử dụng công cụ mã nguồn mở hợp pháp, nói không với phần mềm crack.",
                "visual_cue": "Sơ đồ kiến trúc Local - Cloud XMasterAI TMĐ.",
                "on_screen_text": "THỰC HỌC - THỰC HÀNH · KHÔNG VI PHẠM BẢN QUYỀN",
            },
            {
                "name": "3. Thực hành từng bước theo khung R-C-D-S-O",
                "time_range": "03:00 - 08:30",
                "voiceover": "Bước một xác định Vai trò và Bối cảnh. Bước hai đưa Dữ liệu thực tế và Tiêu chuẩn đầu ra cụ thể. Bước ba kiểm chứng chất lượng và lưu đồng bộ lên Google Drive theo cấu trúc 6 thư mục.",
                "visual_cue": "Quay màn hình thao tác thật phóng to từng vùng nhập liệu.",
                "on_screen_text": "KHUNG R-C-D-S-O: ROLE · CONTEXT · DATA · STANDARD · OUTPUT",
            },
            {
                "name": "4. Cảnh báo rủi ro & Call-to-Action",
                "time_range": "08:30 - 10:30",
                "voiceover": "Cảnh báo tránh xa các bẫy MMO lừa đảo hứa hẹn thu nhập ảo và không reup nội dung vi phạm bản quyền. Hãy thực hành đều đặn và tải học liệu miễn phí tại thaydiep.pro.",
                "visual_cue": "Thẻ tổng kết 3 nguyên tắc vàng + End-Screen nút Đăng ký kênh.",
                "on_screen_text": "TẢI HỌC LIỆU TẠI THAYDIEP.PRO · ĐĂNG KÝ KÊNH",
            },
        ]
    else:
        sections = [
            {
                "name": "1. Hook 3 giây đầu",
                "time_range": "00:00 - 00:03",
                "voiceover": hook_3s,
                "visual_cue": "Chữ lớn nổi bật trong vùng an toàn (Safe Zone 9:16).",
                "on_screen_text": hook_3s[:62],
            },
            {
                "name": "2. Giá trị cốt lõi (3 bước thực hành)",
                "time_range": "00:03 - 00:48",
                "voiceover": (
                    f"Để làm chủ chủ đề {topic}: Bước một, xác định rõ mục tiêu và dữ liệu thực tế. "
                    "Bước hai, áp dụng khung R-C-D-S-O và công cụ mã nguồn mở miễn phí để tự động hóa khâu lặp lại. "
                    "Bước ba, kiểm chứng kỹ bản quyền, âm thanh và chất lượng trước khi bấm nút đăng."
                ),
                "visual_cue": "Hiển thị 3 thẻ bước tuần tự kèm từ khóa nhấn mạnh.",
                "on_screen_text": "BƯỚC 1: MỤC TIÊU · BƯỚC 2: R-C-D-S-O · BƯỚC 3: KIỂM CHỨNG",
            },
            {
                "name": "3. Call-to-Action (CTA)",
                "time_range": "00:48 - 01:00",
                "voiceover": (
                    f"Lưu video này và xem thông tin {aff_product['name']} thầy đã kiểm thử minh bạch ở phần mô tả/giỏ hàng bên dưới nhé!"
                    if aff_product
                    else "Lưu video và theo dõi XMasterAI TMĐ tại thaydiep.pro để cùng thực học - thực hành AI mỗi ngày nhé!"
                ),
                "visual_cue": "Thẻ thương hiệu XMasterAI TMĐ + mũi tên chỉ nút Lưu/Theo dõi.",
                "on_screen_text": "LƯU VIDEO · FOLLOW XMASTERAI TMĐ",
            },
        ]

    full_vo = "\n\n".join(s["voiceover"] for s in sections)
    ctr_titles = [
        f"{primary_kw} chuẩn thực chiến | XMasterAI TMĐ",
        f"3 bước làm chủ {primary_kw} miễn phí & bền vững (2026)",
        f"Đừng bỏ lỡ cách {primary_kw} hiệu quả nhất cho giáo viên & học sinh",
    ]
    timestamps = "\n".join(f"- {s['time_range']}: {s['name']}" for s in sections)
    desc = (
        f"{topic} — Hướng dẫn thực chiến từ Thầy Trương Minh Điệp (XMasterAI TMĐ).\n"
        "Khẩu hiệu: \"Con đường làm chủ. Thực học - Thực hành AI mở rộng.\"\n\n"
        f"MỐC THỜI GIAN:\n{timestamps}\n\n"
        "HỆ SINH THÁI HỌC LIỆU:\n- https://thaydiep.pro\n- https://montinhoc.vercel.app\n"
    )
    hashtags = ["#XMasterAITMD", "#ThucHocThucHanhAI", f"#{slug.replace('_', '')[:20]}"]

    if aff_product:
        desc += f"\nSẢN PHẨM / HỌC LIỆU GỢI Ý ({aff_product['network']}):\n- {aff_product['name']}: {aff_product['url']}\n"
    if include_disclosure and (aff_product or platform == "Shopee Video" or "Chuyển đổi" in pillar):
        desc += f"\n{DISCLOSURE_TEXT_VI}\n{' '.join(DISCLOSURE_HASHTAGS)}\n"
        for ht in DISCLOSURE_HASHTAGS:
            if ht not in hashtags:
                hashtags.append(ht)

    raw_tags = [
        primary_kw,
        *secondary_kws,
        "Thay Truong Minh Diep",
        "xay kenh mang xa hoi",
        "huong dan AI tieng Viet",
        "tin hoc STEM",
        platform,
    ]
    tags, tags_count = enforce_tags_limit(raw_tags, 500)

    intent = "Transactional" if "Chuyển đổi" in pillar else ("Inspirational" if "Truyền cảm hứng" in pillar else "Informational")
    platform_sub = PLATFORM_SUBFOLDERS.get(platform, "YouTube")

    n8n_job = {
        "job_id": content_id,
        "platform": platform,
        "video_format": video_format,
        "tts": {
            "engine": "edge-tts",
            "voice": "vi-VN-HoaiMyNeural" if is_long else "vi-VN-NamMinhNeural",
            "rate": "+4%",
        },
        "subtitles": {"engine": "faster-whisper", "formats": [".SRT", ".ASS"], "safe_zone": True},
        "ffmpeg": {
            "encoder_priority": ["h264_nvenc", "h264_vaapi", "libx264"],
            "resolution": "1920x1080" if is_long else "1080x1920",
            "fps": 30,
            "bgm_volume": 0.10,
            "audio_filter": "loudnorm=I=-16:TP=-1.5:LRA=11 + alimiter=limit=0.95",
        },
        "drive_destination": {
            "root_folder_id": drive_root_id,
            "folder": "03_Media_Va_Video_Output",
            "subfolder": content_id,
        },
        "voiceover_text": full_vo,
    }

    payload: Dict[str, Any] = {
        "meta": {
            "content_id": content_id,
            "generated_at": now.isoformat(),
            "platform": platform,
            "topic": topic,
            "engine_mode": "offline_template",
            "brand": "XMasterAI TMĐ",
        },
        "strategist": {
            "pillar": pillar,
            "search_intent": intent,
            "primary_keyword": primary_kw,
            "secondary_keywords": secondary_kws,
            "target_audience": "Giáo viên, học sinh THPT/GDTX, sinh viên và người tự học công nghệ tại Việt Nam.",
            "hook_angle": hook_3s,
            "monetization_path": (
                f"{aff_product['network']} ({aff_product['id']}) + Thương hiệu XMasterAI TMĐ"
                if aff_product
                else "YouTube YPP / Facebook Stars & Reels + Phễu thaydiep.pro"
            ),
            "content_calendar_slot": f"{now.strftime('%Y-%m-%d')} · {platform} ({video_format})",
        },
        "scriptwriter": {
            "video_format": video_format,
            "duration_seconds": 630 if is_long else 60,
            "hook_3s": hook_3s,
            "sections": sections,
            "full_voiceover": full_vo,
            "cta": sections[-1]["voiceover"],
            "seo": {
                "ctr_titles": ctr_titles,
                "selected_title": ctr_titles[0],
                "description": desc,
                "tags": tags,
                "tags_char_count": tags_count,
                "hashtags": hashtags,
                "thumbnail_concept": f"Nền tối sâu chuyên nghiệp, chữ lớn tương phản cao '{primary_kw.upper()[:26]}', minh họa trước/sau rõ nét.",
                "pinned_comment": f"Bạn đang gặp khó khăn gì với '{primary_kw}'? Bình luận ngay để thầy Trương Minh Điệp giải đáp nhé!",
            },
        },
        "production": {
            "offload_target": "n8n_cloud_or_ubuntu_server",
            "tts_voice": n8n_job["tts"]["voice"],
            "tts_rate": "+4%",
            "subtitle_formats": [".SRT", ".ASS"],
            "ffmpeg_profile": {
                "encoder_priority": ["h264_nvenc", "h264_vaapi", "libx264"],
                "resolution": n8n_job["ffmpeg"]["resolution"],
                "fps": 30,
                "audio_loudnorm": "-16 LUFS + alimiter (BGM 10%)",
            },
            "bgm_volume_ratio": 0.10,
            "scene_prompts": [
                f"Modern Vietnamese tech education workspace illustrating {primary_kw}, clean teal and amber lighting, editorial photography, no text",
                "Minimalist 3-step AI workflow diagram card on studio desk, crisp lighting, no watermark",
            ],
            "n8n_job_payload": n8n_job,
        },
        "compliance": {
            "status": "PASS",
            "approved": True,
            "risk_score": 0,
            "affiliate_required": bool(aff_product),
            "affiliate_disclosed": False,
            "affiliate_product": aff_product,
            "disclosure_text": "",
            "disclosure_hashtags": [],
            "issues": [],
            "tax_note": TAX_NOTE_VI,
        },
        "archivist": {
            "root_folder_id": drive_root_id,
            "content_id": content_id,
            "file_slug": slug,
            "files_to_sync": [
                {
                    "folder": "02_Kich_Ban_Va_Content",
                    "subfolder": platform_sub,
                    "fileName": f"{content_id}_{slug}.md",
                    "mimeType": "text/markdown",
                },
                {
                    "folder": "01_Ke_Hoach_Va_SEO",
                    "subfolder": "",
                    "fileName": f"{content_id}_{slug}_agency_payload.json",
                    "mimeType": "application/json",
                },
                {
                    "folder": "04_Affiliate_Va_Kiem_Tien",
                    "subfolder": "",
                    "fileName": f"{content_id}_compliance_affiliate.csv",
                    "mimeType": "text/csv",
                },
            ],
        },
    }
    run_compliance_check(payload)
    return payload


def run_five_agents(
    platform: str,
    video_format: str,
    pillar: str,
    topic: str,
    affiliate_id: str = "NONE",
    include_disclosure: bool = True,
    gemini_api_key: Optional[str] = None,
    drive_root_id: Optional[str] = None,
) -> Tuple[Dict[str, Any], str]:
    """Chạy trọn bộ 5 Agent (gọi Gemini API nếu có key hợp lệ, ngược lại fallback offline có cấu trúc)."""
    cfg = load_runtime_config()
    root_id = (drive_root_id or cfg["DRIVE_ROOT_FOLDER_ID"] or DEFAULT_DRIVE_ROOT_ID).strip()
    key = (gemini_api_key if gemini_api_key is not None else cfg["GEMINI_API_KEY"]).strip()

    payload = _generate_offline_payload(
        platform=platform,
        video_format=video_format,
        pillar=pillar,
        topic=topic.strip() or "Công thức Prompt R-C-D-S-O cho giáo viên & học sinh",
        affiliate_id=affiliate_id,
        include_disclosure=include_disclosure,
        drive_root_id=root_id,
    )
    status_note = "Đã chạy 5 Agent ở chế độ Offline có cấu trúc (0đ)."

    if key and len(key) > 15:
        prompts_cfg = load_prompts_config()
        system_text = "\n\n".join(
            f"[{a.get('display_name', k)}]: {a.get('system_prompt', '')}"
            for k, a in prompts_cfg.get("agents", {}).items()
        )
        user_prompt = (
            f"Tạo kịch bản & SEO tiếng Việt cho nền tảng '{platform}', định dạng '{video_format}', "
            f"trụ cột '{pillar}', chủ đề: '{topic}'. "
            "Trả về DUY NHẤT JSON với các khóa: primary_keyword, secondary_keywords (4 chuỗi), hook_3s, "
            "sections (3-4 object: name, time_range, voiceover, visual_cue, on_screen_text), "
            "ctr_titles (3 tiêu đề <= 70 ký tự), description, tags (mảng từ khóa tổng <= 480 ký tự), "
            "thumbnail_concept, pinned_comment, scene_prompts (2 prompt tiếng Anh)."
        )
        try:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={key}"
            resp = requests.post(
                url,
                json={
                    "systemInstruction": {"parts": [{"text": system_text}]},
                    "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
                    "generationConfig": {"temperature": 0.7, "responseMimeType": "application/json"},
                },
                timeout=40,
            )
            resp.raise_for_status()
            raw_text = resp.json()["candidates"][0]["content"]["parts"][0]["text"]
            parsed = json.loads(raw_text)

            payload["meta"]["engine_mode"] = "gemini_api"
            if parsed.get("primary_keyword"):
                payload["strategist"]["primary_keyword"] = str(parsed["primary_keyword"])
            if isinstance(parsed.get("secondary_keywords"), list) and len(parsed["secondary_keywords"]) >= 2:
                payload["strategist"]["secondary_keywords"] = [str(x) for x in parsed["secondary_keywords"]]
            if parsed.get("hook_3s"):
                payload["strategist"]["hook_angle"] = str(parsed["hook_3s"])
                payload["scriptwriter"]["hook_3s"] = str(parsed["hook_3s"])
            if isinstance(parsed.get("sections"), list) and len(parsed["sections"]) >= 3:
                payload["scriptwriter"]["sections"] = [
                    {
                        "name": str(s.get("name", "Phân đoạn")),
                        "time_range": str(s.get("time_range", "00:00 - 00:15")),
                        "voiceover": str(s.get("voiceover", "")),
                        "visual_cue": str(s.get("visual_cue", "Minh họa XMasterAI TMĐ")),
                        "on_screen_text": str(s.get("on_screen_text", "")),
                    }
                    for s in parsed["sections"]
                ]
                payload["scriptwriter"]["full_voiceover"] = "\n\n".join(
                    s["voiceover"] for s in payload["scriptwriter"]["sections"]
                )
                payload["production"]["n8n_job_payload"]["voiceover_text"] = payload["scriptwriter"]["full_voiceover"]
            if isinstance(parsed.get("ctr_titles"), list) and parsed["ctr_titles"]:
                payload["scriptwriter"]["seo"]["ctr_titles"] = [str(x) for x in parsed["ctr_titles"]]
                payload["scriptwriter"]["seo"]["selected_title"] = str(parsed["ctr_titles"][0])
            if parsed.get("description"):
                desc = str(parsed["description"])
                aff = payload["compliance"].get("affiliate_product")
                if aff and aff["url"] not in desc:
                    desc += f"\n\nSẢN PHẨM / HỌC LIỆU GỢI Ý ({aff['network']}):\n- {aff['name']}: {aff['url']}\n"
                if include_disclosure and (aff or platform == "Shopee Video"):
                    if not re.search(r"lưu ý minh bạch", desc, flags=re.I):
                        desc += f"\n{DISCLOSURE_TEXT_VI}\n{' '.join(DISCLOSURE_HASHTAGS)}\n"
                payload["scriptwriter"]["seo"]["description"] = desc
            if isinstance(parsed.get("tags"), list) and parsed["tags"]:
                tags, cnt = enforce_tags_limit([str(x) for x in parsed["tags"]], 500)
                payload["scriptwriter"]["seo"]["tags"] = tags
                payload["scriptwriter"]["seo"]["tags_char_count"] = cnt
            if parsed.get("thumbnail_concept"):
                payload["scriptwriter"]["seo"]["thumbnail_concept"] = str(parsed["thumbnail_concept"])
            if parsed.get("pinned_comment"):
                payload["scriptwriter"]["seo"]["pinned_comment"] = str(parsed["pinned_comment"])
            if isinstance(parsed.get("scene_prompts"), list) and parsed["scene_prompts"]:
                payload["production"]["scene_prompts"] = [str(x) for x in parsed["scene_prompts"]]

            run_compliance_check(payload)
            status_note = "Đã chạy 5 Agent thành công qua Gemini API Live (gemini-2.5-flash)."
        except Exception as exc:
            status_note = f"Gemini API lỗi ({exc}); đã tự động fallback về bộ sinh có cấu trúc Offline 0đ."

    ok_schema, schema_msg = validate_against_schema(payload)
    return payload, f"{status_note} | {schema_msg}"


def render_script_markdown(payload: Dict[str, Any]) -> str:
    sw = payload["scriptwriter"]
    st = payload["strategist"]
    cp = payload["compliance"]
    rows = "\n".join(
        f"| `{s['time_range']}` | **{s['name']}** | {s['voiceover'].replace('|', '/')} | "
        f"{s['visual_cue'].replace('|', '/')} | `{s['on_screen_text'].replace('|', '/')}` |"
        for s in sw["sections"]
    )
    return "\n".join([
        f"# {sw['seo']['selected_title']}",
        "",
        f"- **Mã nội dung:** `{payload['meta']['content_id']}`",
        f"- **Nền tảng:** {payload['meta']['platform']} (`{sw['video_format']}` · ~{sw['duration_seconds']}s)",
        f"- **Trụ cột:** {st['pillar']}",
        f"- **Từ khóa chính:** `{st['primary_keyword']}`",
        f"- **Kiểm duyệt Compliance:** `{cp['status']}` (Risk {cp['risk_score']}/100)",
        "- **Hệ sinh thái:** XMasterAI TMĐ — *Con đường làm chủ. Thực học - Thực hành AI mở rộng.*",
        "",
        "## 1. Bảng phân cảnh & Lời bình (Hook 3s → Giá trị → CTA)",
        "",
        "| Thời gian | Phân đoạn | Lời bình (Voiceover) | Hình ảnh (Visual Cue) | Chữ trên màn hình |",
        "| :---: | :--- | :--- | :--- | :--- |",
        rows,
        "",
        "## 2. Toàn văn lời đọc (Edge-TTS)",
        "```text",
        sw["full_voiceover"],
        "```",
        "",
        "## 3. Bộ tối ưu SEO",
        "### Tiêu đề CTR",
        *[f"{i}. {t}" for i, t in enumerate(sw["seo"]["ctr_titles"], 1)],
        "",
        "### Mô tả chuẩn SEO",
        "```text",
        sw["seo"]["description"].strip(),
        "```",
        "",
        f"### Thẻ Tags ({sw['seo']['tags_char_count']}/500 ký tự)",
        "```text",
        ", ".join(sw["seo"]["tags"]),
        "```",
        "",
        f"### Hashtags: {' '.join(sw['seo']['hashtags'])}",
        f"### Thumbnail: {sw['seo']['thumbnail_concept']}",
        f"### Bình luận ghim: {sw['seo']['pinned_comment']}",
        "",
        f"## 4. Ghi chú Pháp lý & Thuế\n{cp['tax_note']}",
        "",
    ])


def render_compliance_csv(payload: Dict[str, Any]) -> str:
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow([
        "Thoi_Gian", "Ma_Noi_Dung", "Nen_Tang", "Tru_Cot", "Chu_De",
        "Trang_Thai_Kiem_Duyet", "Diem_Rui_Ro", "Cong_Khai_Affiliate",
        "Ma_SP_Affiliate", "Link_Affiliate", "Ghi_Chu_Thue",
    ])
    aff = payload["compliance"].get("affiliate_product") or {}
    writer.writerow([
        payload["meta"]["generated_at"],
        payload["meta"]["content_id"],
        payload["meta"]["platform"],
        payload["strategist"]["pillar"],
        payload["meta"]["topic"],
        payload["compliance"]["status"],
        payload["compliance"]["risk_score"],
        "Có" if payload["compliance"]["affiliate_disclosed"] else "Không",
        aff.get("id", ""),
        aff.get("url", ""),
        payload["compliance"]["tax_note"],
    ])
    return "\ufeff" + buf.getvalue()


def export_30_day_calendar_csv(start_day: Optional[date] = None) -> Path:
    """Xuất lịch nội dung 30 ngày (3 trụ cột 50/30/20) ra tệp CSV chuẩn UTF-8 BOM."""
    EXPORTS_DIR.mkdir(parents=True, exist_ok=True)
    out_csv = EXPORTS_DIR / f"lich_dang_30_ngay_xmasterai_{date.today().strftime('%Y%m%d')}.csv"

    # Tận dụng StrategistAgent nếu gói src/xmasterai_agency khả dụng
    try:
        from xmasterai_agency.agents.strategist import StrategistAgent
        from xmasterai_agency.config import load_config

        cfg = load_config()
        agent = StrategistAgent(cfg)
        plan = agent.run(days=30, start_date=start_day or date.today(), output_dir=EXPORTS_DIR)
        src_csv = Path(plan.artifact_paths["calendar_csv"])
        out_csv.write_bytes(src_csv.read_bytes())
        return out_csv
    except Exception:
        pass

    # Fallback độc lập 30 ngày (15 Giá trị · 9 Truyền cảm hứng · 6 Chuyển đổi)
    start = start_day or date.today()
    platforms = ["YouTube", "TikTok", "Facebook Reels", "Shopee Video"]
    with out_csv.open("w", encoding="utf-8-sig", newline="") as fh:
        writer = csv.writer(fh)
        writer.writerow(["Ngày", "Ngày đăng", "Mã nội dung", "Trụ cột", "Nền tảng", "Tỷ lệ", "Chủ đề gợi ý", "Từ khóa SEO"])
        for d in range(1, 31):
            pillar = PILLARS[0] if d % 2 == 1 else (PILLARS[2] if d % 5 == 0 else PILLARS[1])
            plat = "Shopee Video" if pillar == PILLARS[2] else platforms[(d - 1) % 3]
            fmt = "16:9" if (plat == "YouTube" and d % 7 == 0) else "9:16"
            writer.writerow([
                d,
                (start + timedelta(days=d - 1)).isoformat(),
                f"XMA-D{d:02d}-{plat[:3].upper()}",
                pillar,
                plat,
                fmt,
                f"Chủ đề ngày {d} — {pillar.split(' (')[0]} (XMasterAI TMĐ)",
                f"XMasterAI TMD ngay {d}",
            ])
    return out_csv


# ==============================================================================
# 3. ĐỒNG BỘ GOOGLE DRIVE (ƯU TIÊN DRIVE API -> FALLBACK APPS SCRIPT -> DRY-RUN)
# ==============================================================================

def _build_drive_api_service():
    """Khởi tạo Google Drive API v3 qua Colab auth, token.json hoặc credentials.json nếu có."""
    from googleapiclient.discovery import build  # type: ignore

    creds = None
    # 1. Google Colab native auth
    try:
        import google.auth  # type: ignore

        if "COLAB_RELEASE_TAG" in os.environ or "google.colab" in sys.modules:
            creds, _ = google.auth.default(scopes=DRIVE_SCOPES)
            return build("drive", "v3", credentials=creds, cache_discovery=False)
    except Exception:
        pass

    # 2. Local OAuth2 token.json / credentials.json
    from google.auth.transport.requests import Request  # type: ignore
    from google.oauth2.credentials import Credentials  # type: ignore
    from google_auth_oauthlib.flow import InstalledAppFlow  # type: ignore

    token_path = PROJECT_ROOT / "token.json"
    cred_path = PROJECT_ROOT / "credentials.json"

    if token_path.exists():
        creds = Credentials.from_authorized_user_file(str(token_path), DRIVE_SCOPES)
    if creds and creds.expired and creds.refresh_token:
        creds.refresh(Request())
        token_path.write_text(creds.to_json(), encoding="utf-8")
    elif not creds and cred_path.exists():
        flow = InstalledAppFlow.from_client_secrets_file(str(cred_path), DRIVE_SCOPES)
        creds = flow.run_local_server(port=0)
        token_path.write_text(creds.to_json(), encoding="utf-8")

    if not creds:
        return None
    return build("drive", "v3", credentials=creds, cache_discovery=False)


def ensure_six_folders(
    root_folder_id: str = DEFAULT_DRIVE_ROOT_ID,
    dry_run: bool = False,
    apps_script_url: str = "",
    apps_script_token: str = "",
) -> Dict[str, Any]:
    """Đảm bảo đủ 6 thư mục chuẩn trong 1SajCK4H8xuqR4nNwoEdSXtvRzrRDuu0g.
    Ưu tiên: Drive API v3 -> Apps Script Code.gs -> Dry-run/Mock an toàn.
    """
    root_id = (root_folder_id or DEFAULT_DRIVE_ROOT_ID).strip()

    if dry_run:
        return {
            "ok": True,
            "mode": "dry_run_mock",
            "rootFolderId": root_id,
            "folders": {name: f"mock-folder-id-{idx:02d}-{name}" for idx, name in enumerate(STANDARD_FOLDERS)},
            "message": "Dry-run thành công (chưa có credentials.json — mô phỏng đủ 6 thư mục chuẩn).",
        }

    # Priority 1: Google Drive API v3 (Colab hoặc credentials.json/token.json)
    try:
        svc = _build_drive_api_service()
        if svc is not None:
            folder_map: Dict[str, str] = {"root": root_id}
            for fname in STANDARD_FOLDERS:
                q = (
                    f"'{root_id}' in parents and name = '{fname}' "
                    "and mimeType = 'application/vnd.google-apps.folder' and trashed = false"
                )
                found = svc.files().list(q=q, fields="files(id, name)").execute().get("files", [])
                if found:
                    folder_map[fname] = found[0]["id"]
                else:
                    created = svc.files().create(
                        body={
                            "name": fname,
                            "mimeType": "application/vnd.google-apps.folder",
                            "parents": [root_id],
                        },
                        fields="id",
                    ).execute()
                    folder_map[fname] = created["id"]
            return {
                "ok": True,
                "mode": "google_drive_api_v3",
                "rootFolderId": root_id,
                "folders": folder_map,
                "message": "Đã xác minh/khởi tạo 6 thư mục trực tiếp qua Google Drive API v3.",
            }
    except Exception as exc:
        api_err = str(exc)
    else:
        api_err = "Chưa có credentials.json/token.json hoặc Colab Auth."

    # Priority 2: Fallback Google Apps Script Code.gs
    cfg = load_runtime_config()
    url = (apps_script_url or cfg["APPS_SCRIPT_WEBHOOK_URL"]).strip()
    token = (apps_script_token or cfg["APPS_SCRIPT_API_TOKEN"]).strip()
    if url and token:
        resp = requests.post(
            url,
            headers={"Content-Type": "text/plain;charset=utf-8"},
            data=json.dumps({"token": token, "rootFolderId": root_id, "action": "init_folders"}),
            timeout=45,
        )
        data = resp.json()
        data["mode"] = "apps_script_fallback"
        return data

    # Graceful dry-run fallback when neither credentials nor webhook are configured
    return {
        "ok": True,
        "mode": "dry_run_fallback",
        "rootFolderId": root_id,
        "folders": {name: f"mock-folder-id-{idx:02d}-{name}" for idx, name in enumerate(STANDARD_FOLDERS)},
        "message": f"Chuyển về chế độ Dry-run ({api_err} và chưa cấu hình APPS_SCRIPT_WEBHOOK_URL).",
    }


def _upload_via_drive_api(svc, parent_id: str, file_name: str, content_bytes: bytes, mime_type: str) -> Dict[str, Any]:
    from googleapiclient.http import MediaInMemoryUpload  # type: ignore

    media = MediaInMemoryUpload(content_bytes, mimetype=mime_type, resumable=True)
    q = f"'{parent_id}' in parents and name = '{file_name}' and trashed = false"
    found = svc.files().list(q=q, fields="files(id, name, webViewLink)").execute().get("files", [])
    if found:
        updated = svc.files().update(
            fileId=found[0]["id"], media_body=media, fields="id, name, webViewLink"
        ).execute()
        return {"ok": True, "fileId": updated["id"], "url": updated.get("webViewLink", ""), "writeMode": "updated"}
    created = svc.files().create(
        body={"name": file_name, "parents": [parent_id]},
        media_body=media,
        fields="id, name, webViewLink",
    ).execute()
    return {"ok": True, "fileId": created["id"], "url": created.get("webViewLink", ""), "writeMode": "created"}


def sync_to_google_drive(
    payload: Dict[str, Any],
    attached_files: Optional[List[str]] = None,
    dry_run: bool = False,
    root_folder_id: str = "",
    apps_script_url: str = "",
    apps_script_token: str = "",
) -> Dict[str, Any]:
    """Đồng bộ kịch bản (.md), payload (.json), compliance (.csv) và tệp đính kèm (.mp4/.srt/.md) lên Drive."""
    if not payload.get("compliance", {}).get("approved", True):
        return {
            "ok": False,
            "mode": "blocked_by_compliance",
            "error": "Nội dung bị chặn bởi Compliance Agent (Risk >= 50 hoặc lỗi CRITICAL). Hãy sửa trước khi lưu Drive.",
        }

    cfg = load_runtime_config()
    root_id = (root_folder_id or payload["archivist"]["root_folder_id"] or cfg["DRIVE_ROOT_FOLDER_ID"]).strip()
    md_text = render_script_markdown(payload)
    json_text = json.dumps(payload, indent=2, ensure_ascii=False)
    csv_text = render_compliance_csv(payload)

    script_spec, plan_spec, comp_spec = payload["archivist"]["files_to_sync"]
    text_items = [
        (script_spec["folder"], script_spec.get("subfolder", ""), script_spec["fileName"], "text/markdown", md_text),
        (plan_spec["folder"], plan_spec.get("subfolder", ""), plan_spec["fileName"], "application/json", json_text),
        (comp_spec["folder"], comp_spec.get("subfolder", ""), comp_spec["fileName"], "text/csv", csv_text),
    ]

    if dry_run:
        mock_results = [
            {
                "ok": True,
                "folder": f"{f}/{sf}".strip("/"),
                "fileName": name,
                "fileId": f"mock-id-{idx}",
                "url": f"https://drive.google.com/drive/folders/{root_id}",
            }
            for idx, (f, sf, name, _, _) in enumerate(text_items, 1)
        ]
        for p_str in attached_files or []:
            p = Path(p_str)
            if p.exists():
                target_f = "03_Media_Va_Video_Output" if p.suffix.lower() in {".mp4", ".wav", ".mp3", ".srt", ".ass"} else "02_Kich_Ban_Va_Content"
                mock_results.append({
                    "ok": True,
                    "folder": target_f,
                    "fileName": p.name,
                    "fileId": f"mock-attach-{p.name}",
                    "url": f"https://drive.google.com/drive/folders/{root_id}",
                })
        return {"ok": True, "mode": "dry_run_mock", "count": len(mock_results), "results": mock_results}

    # Priority 1: Google Drive API v3 (hỗ trợ cả file binary .mp4/.srt/.ass/.md)
    try:
        svc = _build_drive_api_service()
        if svc is not None:
            folder_info = ensure_six_folders(root_folder_id=root_id, dry_run=False)
            fmap = folder_info["folders"]
            results = []
            for folder_name, sub, fname, mime, text_body in text_items:
                parent_id = fmap[folder_name]
                if sub:
                    q = f"'{parent_id}' in parents and name = '{sub}' and mimeType = 'application/vnd.google-apps.folder' and trashed = false"
                    found = svc.files().list(q=q, fields="files(id)").execute().get("files", [])
                    parent_id = found[0]["id"] if found else svc.files().create(
                        body={"name": sub, "mimeType": "application/vnd.google-apps.folder", "parents": [parent_id]},
                        fields="id",
                    ).execute()["id"]
                up = _upload_via_drive_api(svc, parent_id, fname, text_body.encode("utf-8"), mime)
                up.update({"folder": f"{folder_name}/{sub}".strip("/"), "fileName": fname})
                results.append(up)

            for p_str in attached_files or []:
                p = Path(p_str)
                if not p.exists():
                    continue
                target_folder = "03_Media_Va_Video_Output" if p.suffix.lower() in {".mp4", ".wav", ".mp3", ".srt", ".ass"} else "02_Kich_Ban_Va_Content"
                mime_guess, _ = mimetypes.guess_type(str(p))
                up = _upload_via_drive_api(svc, fmap[target_folder], p.name, p.read_bytes(), mime_guess or "application/octet-stream")
                up.update({"folder": target_folder, "fileName": p.name})
                results.append(up)

            record_history(payload, results[0].get("folder", ""), results[0].get("url", ""), f"Drive API ({len(results)} tệp)")
            return {"ok": True, "mode": "google_drive_api_v3", "count": len(results), "results": results}
    except Exception:
        pass

    # Priority 2: Fallback POST sang drive-bridge/Code.gs
    url = (apps_script_url or cfg["APPS_SCRIPT_WEBHOOK_URL"]).strip()
    token = (apps_script_token or cfg["APPS_SCRIPT_API_TOKEN"]).strip()
    if not url or not token:
        return {
            "ok": False,
            "mode": "missing_credentials",
            "error": "Chưa có credentials.json/token.json (Colab/Drive API) và chưa cấu hình APPS_SCRIPT_WEBHOOK_URL + TOKEN. Bật chế độ Dry-run để test cục bộ.",
        }

    meta = {
        "contentId": payload["meta"]["content_id"],
        "platform": payload["meta"]["platform"],
        "pillar": payload["strategist"]["pillar"],
        "complianceStatus": payload["compliance"]["status"],
        "riskScore": payload["compliance"]["risk_score"],
        "affiliateDisclosed": payload["compliance"]["affiliate_disclosed"],
    }
    files_payload = [
        {
            "folder": f,
            "subfolder": sf,
            "fileName": name,
            "mimeType": mime,
            "content": body,
            "overwrite": True,
            "metadata": meta,
        }
        for (f, sf, name, mime, body) in text_items
    ]
    skipped_binaries: List[str] = []
    for p_str in attached_files or []:
        p = Path(p_str)
        if not p.exists():
            continue
        if p.suffix.lower() in {".md", ".json", ".csv", ".txt", ".srt", ".ass"}:
            target_folder = "03_Media_Va_Video_Output" if p.suffix.lower() in {".srt", ".ass"} else "02_Kich_Ban_Va_Content"
            files_payload.append({
                "folder": target_folder,
                "subfolder": "",
                "fileName": p.name if p.suffix.lower() in {".md", ".json", ".csv", ".txt"} else f"{p.stem}.txt",
                "mimeType": "text/plain",
                "content": p.read_text(encoding="utf-8", errors="replace"),
                "overwrite": True,
                "metadata": meta,
            })
        else:
            skipped_binaries.append(p.name)

    resp = requests.post(
        url,
        headers={"Content-Type": "text/plain;charset=utf-8"},
        data=json.dumps({
            "token": token,
            "rootFolderId": root_id,
            "action": "save_batch",
            "files": files_payload,
        }),
        timeout=60,
    )
    data = resp.json()
    data["mode"] = "apps_script_fallback"
    if skipped_binaries:
        data["warning"] = f"Apps Script chỉ nhận file văn bản; để tải file video nhị phân ({', '.join(skipped_binaries)}) hãy dùng Drive API trên Google Colab."
    if data.get("ok"):
        record_history(payload, data.get("folder", ""), data.get("url", ""), f"Apps Script ({data.get('count', 1)} tệp)")
    return data


# ==============================================================================
# 4. LỊCH SỬ XUẤT BẢN & WEBHOOK N8N (THAYDIEP.APP.N8N.CLOUD)
# ==============================================================================

def load_history() -> List[Dict[str, Any]]:
    if not HISTORY_FILE.exists():
        return []
    try:
        data = json.loads(HISTORY_FILE.read_text(encoding="utf-8"))
        return data if isinstance(data, list) else []
    except Exception:
        return []


def record_history(payload: Dict[str, Any], folder: str, drive_url: str, note: str) -> List[Dict[str, Any]]:
    LOGS_DIR.mkdir(parents=True, exist_ok=True)
    items = load_history()
    items.insert(0, {
        "thoi_gian": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC"),
        "ma_noi_dung": payload["meta"]["content_id"],
        "nen_tang": payload["meta"]["platform"],
        "chu_de": payload["meta"]["topic"],
        "compliance": f"{payload['compliance']['status']} ({payload['compliance']['risk_score']}/100)",
        "thu_muc": folder,
        "link_drive": drive_url or "-",
        "ghi_chu": note,
    })
    items = items[:50]
    HISTORY_FILE.write_text(json.dumps(items, indent=2, ensure_ascii=False), encoding="utf-8")
    return items


def trigger_n8n_webhook(payload: Dict[str, Any], webhook_url: str = "", dry_run: bool = False) -> Dict[str, Any]:
    """Gửi job render (FFmpeg/Faster-Whisper/Edge-TTS) sang n8n (thaydiep.app.n8n.cloud)."""
    cfg = load_runtime_config()
    url = (webhook_url or cfg["N8N_WEBHOOK_URL"]).strip()
    job = payload["production"]["n8n_job_payload"]

    if dry_run or not url:
        return {
            "ok": True,
            "mode": "dry_run_preview",
            "webhook_url": url or DEFAULT_N8N_WEBHOOK,
            "job_payload": job,
            "message": "Chế độ xem trước Dry-run (không gửi HTTP). Sẵn sàng gửi sang n8n / Ubuntu Home Server.",
        }

    try:
        resp = requests.post(url, json=job, timeout=30)
        return {
            "ok": resp.ok,
            "status_code": resp.status_code,
            "webhook_url": url,
            "response_text": resp.text[:500],
        }
    except Exception as exc:
        return {"ok": False, "webhook_url": url, "error": str(exc)}


# ==============================================================================
# 5. GIAO DIỆN ĐỒ HỌA GRADIO (4 TABS ĐẦY ĐỦ)
# ==============================================================================

def _format_compliance_md(payload: Dict[str, Any]) -> str:
    cp = payload["compliance"]
    lines = [
        f"### Trạng thái Kiểm duyệt: `{cp['status']}` · Điểm rủi ro: **{cp['risk_score']}/100**",
        f"- **Phê duyệt lưu Drive:** {'ĐẠT' if cp['approved'] else 'BỊ CHẶN'}",
        f"- **Công khai Affiliate minh bạch:** {'Đã đầy đủ (#QuangCao / #TiepThiLienKet)' if cp['affiliate_disclosed'] else ('THIẾU NHÃN CÔNG KHAI!' if cp['affiliate_required'] else 'Không gắn link Affiliate')}",
        "",
    ]
    if not cp["issues"]:
        lines.append("- Không phát hiện vi phạm bản quyền, Reused Content hay từ khóa MMO lừa đảo.")
    else:
        for iss in cp["issues"]:
            lines.append(f"- **[{iss['severity']}] {iss['category']}:** {iss['message']} *(Gợi ý: {iss['recommendation']})*")
    lines.append(f"\n> {cp['tax_note']}")
    return "\n".join(lines)


def _history_rows() -> List[List[str]]:
    return [
        [
            it.get("thoi_gian", ""),
            it.get("ma_noi_dung", ""),
            it.get("nen_tang", ""),
            it.get("chu_de", ""),
            it.get("compliance", ""),
            it.get("thu_muc", ""),
            it.get("ghi_chu", ""),
            it.get("link_drive", ""),
        ]
        for it in load_history()
    ]


def build_gradio_app():
    """Khởi tạo giao diện Gradio 4 tab hoàn chỉnh cho XMasterAI TMĐ."""
    import gradio as gr  # type: ignore

    init_cfg = load_runtime_config()
    aff_choices = [
        ("Không gắn link Affiliate (thuần giáo dục)", "NONE"),
        ("AFF-MIC-01 — Micro thu âm cài áo lọc ồn (Shopee)", "AFF-MIC-01"),
        ("AFF-STEM-02 — Bộ Kit STEM ESP32/Arduino (YT Shopping)", "AFF-STEM-02"),
        ("AFF-LIGHT-03 — Đèn LED kẹp bàn CRI >90 (Shopee)", "AFF-LIGHT-03"),
        ("AFF-KB-05 — Bàn phím Silent & Chuột công thái học (Shopee)", "AFF-KB-05"),
        ("DIG-COURSE-01 — Kho tài nguyên AI XMasterAI (thaydiep.pro)", "DIG-COURSE-01"),
    ]

    with gr.Blocks(title="XMasterAI TMĐ — Social Media Agency Agent (Gradio Studio)") as demo:
        state_payload = gr.State(value=None)

        gr.Markdown(
            """
            # XMasterAI TMĐ · Social Media Agency Agent (5 Tác tử AI + Google Drive)
            **Chủ sở hữu:** Thầy Trương Minh Điệp (`trungcapphothong@gmail.com`) · *"Con đường làm chủ. Thực học - Thực hành AI mở rộng."*  
            **Google Drive Root ID:** `1SajCK4H8xuqR4nNwoEdSXtvRzrRDuu0g` · **Nguồn tri thức:** *Bí Quyết Xây Kênh và Kiếm Tiền Mạng Xã Hội*
            """
        )

        with gr.Tabs():
            # ------------------------------------------------------------------
            # TAB 1: CẤU HÌNH
            # ------------------------------------------------------------------
            with gr.Tab("1. Cấu hình"):
                gr.Markdown("Lưu/đọc biến môi trường & token an toàn (không bao giờ commit `.env` hay `credentials.json` lên GitHub).")
                with gr.Row():
                    cfg_root = gr.Textbox(label="DRIVE_ROOT_FOLDER_ID", value=init_cfg["DRIVE_ROOT_FOLDER_ID"])
                    cfg_email = gr.Textbox(label="ACCOUNT_EMAIL", value=init_cfg["ACCOUNT_EMAIL"])
                with gr.Row():
                    cfg_gas_url = gr.Textbox(label="APPS_SCRIPT_WEBHOOK_URL (drive-bridge/Code.gs)", value=init_cfg["APPS_SCRIPT_WEBHOOK_URL"], placeholder="https://script.google.com/macros/s/.../exec")
                    cfg_gas_token = gr.Textbox(label="APPS_SCRIPT_API_TOKEN", value=init_cfg["APPS_SCRIPT_API_TOKEN"], type="password")
                with gr.Row():
                    cfg_gemini = gr.Textbox(label="GEMINI_API_KEY (tùy chọn — bỏ trống sẽ chạy Offline 0đ)", value=init_cfg["GEMINI_API_KEY"], type="password")
                    cfg_ollama = gr.Textbox(label="OLLAMA_BASE_URL (Ubuntu Home Server)", value=init_cfg["OLLAMA_BASE_URL"])
                cfg_n8n = gr.Textbox(label="N8N_WEBHOOK_URL (thaydiep.app.n8n.cloud)", value=init_cfg["N8N_WEBHOOK_URL"])
                cfg_persist = gr.Checkbox(label="Lưu thêm ra tệp cục bộ .env (đã nằm trong .gitignore)", value=False)

                with gr.Row():
                    btn_save_cfg = gr.Button("Lưu cấu hình", variant="primary")
                    btn_health = gr.Button("Kiểm tra Healthcheck Apps Script (doGet)")
                cfg_status = gr.Markdown()

                def _on_save_cfg(r, em, gu, gt, n8, gk, ol, per):
                    _, msg = save_runtime_config(r, em, gu, gt, n8, gk, ol, persist_env_file=per)
                    return f"**[OK]** {msg}"

                def _on_health(gu, r):
                    if not (gu or "").strip():
                        return "**[Cảnh báo]** Chưa nhập `APPS_SCRIPT_WEBHOOK_URL`."
                    try:
                        sep = "&" if "?" in gu else "?"
                        res = requests.get(f"{gu.strip()}{sep}folderId={r.strip()}", timeout=20).json()
                        return f"```json\n{json.dumps(res, indent=2, ensure_ascii=False)}\n```"
                    except Exception as exc:
                        return f"**[LỖI]** Không kết nối được Healthcheck: `{exc}`"

                btn_save_cfg.click(
                    _on_save_cfg,
                    [cfg_root, cfg_email, cfg_gas_url, cfg_gas_token, cfg_n8n, cfg_gemini, cfg_ollama, cfg_persist],
                    [cfg_status],
                )
                btn_health.click(_on_health, [cfg_gas_url, cfg_root], [cfg_status])

            # ------------------------------------------------------------------
            # TAB 2: 5 AGENT & LỊCH 30 NGÀY CSV
            # ------------------------------------------------------------------
            with gr.Tab("2. 5 Agent & Lịch 30 Ngày"):
                with gr.Row():
                    in_platform = gr.Dropdown(
                        label="Nền tảng xuất bản",
                        choices=["YouTube", "TikTok", "Facebook Reels", "Shopee Video"],
                        value="YouTube",
                    )
                    in_format = gr.Radio(
                        label="Định dạng video",
                        choices=["9:16", "16:9"],
                        value="9:16",
                    )
                    in_pillar = gr.Dropdown(label="Trụ cột nội dung (50/30/20)", choices=PILLARS, value=PILLARS[0])

                in_topic = gr.Textbox(
                    label="Chủ đề / Ý tưởng video",
                    value="Công thức Prompt R-C-D-S-O giúp giáo viên soạn giáo án CV 5512 nhanh gấp 5 lần",
                    lines=2,
                )
                with gr.Row():
                    in_affiliate = gr.Dropdown(label="Sản phẩm Affiliate / Hệ sinh thái", choices=aff_choices, value="NONE")
                    in_disclosure = gr.Checkbox(label="Tự động công khai nhãn Affiliate (#QuangCao / #TiepThiLienKet)", value=True)

                with gr.Row():
                    btn_run_agents = gr.Button("Chạy 5 Agent ngay", variant="primary")
                    btn_calendar_csv = gr.Button("Xuất Lịch 30 Ngày (.CSV)")

                run_status_md = gr.Markdown()
                compliance_md = gr.Markdown(label="Compliance Check")

                with gr.Row():
                    out_script_md = gr.Textbox(label="Kịch bản & SEO (.MD)", lines=16)
                    out_json = gr.Code(label="JSON 5 Agent (Chuẩn output_schema.json)", language="json", lines=16)

                out_calendar_file = gr.File(label="Tệp Lịch 30 Ngày (.CSV) sẵn sàng tải về")

                def _on_run_agents(plat, fmt, pil, topic, aff_id, disc, gkey, root_id):
                    payload, note = run_five_agents(
                        platform=plat,
                        video_format=fmt,
                        pillar=pil,
                        topic=topic,
                        affiliate_id=aff_id,
                        include_disclosure=disc,
                        gemini_api_key=gkey,
                        drive_root_id=root_id,
                    )
                    record_history(
                        payload,
                        f"{payload['archivist']['files_to_sync'][0]['folder']}/{payload['archivist']['files_to_sync'][0]['subfolder']}",
                        "-",
                        f"Tạo 5 Agent ({payload['meta']['engine_mode']})",
                    )
                    return (
                        payload,
                        f"**[HOÀN TẤT]** {note}",
                        _format_compliance_md(payload),
                        render_script_markdown(payload),
                        json.dumps(payload, indent=2, ensure_ascii=False),
                    )

                def _on_export_calendar():
                    return str(export_30_day_calendar_csv())

                btn_run_agents.click(
                    _on_run_agents,
                    [in_platform, in_format, in_pillar, in_topic, in_affiliate, in_disclosure, cfg_gemini, cfg_root],
                    [state_payload, run_status_md, compliance_md, out_script_md, out_json],
                )
                btn_calendar_csv.click(_on_export_calendar, [], [out_calendar_file])

            # ------------------------------------------------------------------
            # TAB 3: ĐỒNG BỘ GOOGLE DRIVE
            # ------------------------------------------------------------------
            with gr.Tab("3. Đồng bộ Google Drive"):
                gr.Markdown(
                    "Ưu tiên **Google Drive API v3** (`credentials.json`/`token.json` hoặc Colab Auth — hỗ trợ cả `.mp4/.srt/.ass/.md`); "
                    "tự động fallback sang **POST `drive-bridge/Code.gs`** vào thư mục `1SajCK4H8xuqR4nNwoEdSXtvRzrRDuu0g`."
                )
                in_attachments = gr.File(
                    label="Đính kèm thêm tệp (.mp4, .srt, .ass, .md, .csv) nếu có",
                    file_count="multiple",
                )
                chk_dry_run = gr.Checkbox(label="Chạy thử Dry-run / Mock (khi chưa nạp credentials.json hoặc Webhook)", value=True)

                with gr.Row():
                    btn_init_folders = gr.Button("Kiểm tra / Khởi tạo 6 thư mục Drive")
                    btn_sync_drive = gr.Button("Lưu kết quả 5 Agent + Tệp đính kèm lên Drive", variant="primary")
                drive_result_json = gr.Code(label="Kết quả Đồng bộ Google Drive", language="json", lines=14)

                def _on_init_folders(root_id, dry, gas_url, gas_tok):
                    res = ensure_six_folders(
                        root_folder_id=root_id,
                        dry_run=dry,
                        apps_script_url=gas_url,
                        apps_script_token=gas_tok,
                    )
                    return json.dumps(res, indent=2, ensure_ascii=False)

                def _on_sync_drive(payload, files, dry, root_id, gas_url, gas_tok):
                    if not payload:
                        return json.dumps({"ok": False, "error": "Chưa có dữ liệu. Hãy chạy 5 Agent ở Tab 2 trước."}, indent=2, ensure_ascii=False)
                    paths = [f.name if hasattr(f, "name") else str(f) for f in (files or [])]
                    res = sync_to_google_drive(
                        payload=payload,
                        attached_files=paths,
                        dry_run=dry,
                        root_folder_id=root_id,
                        apps_script_url=gas_url,
                        apps_script_token=gas_tok,
                    )
                    return json.dumps(res, indent=2, ensure_ascii=False)

                btn_init_folders.click(
                    _on_init_folders,
                    [cfg_root, chk_dry_run, cfg_gas_url, cfg_gas_token],
                    [drive_result_json],
                )
                btn_sync_drive.click(
                    _on_sync_drive,
                    [state_payload, in_attachments, chk_dry_run, cfg_root, cfg_gas_url, cfg_gas_token],
                    [drive_result_json],
                )

            # ------------------------------------------------------------------
            # TAB 4: LỊCH SỬ & WEBHOOK N8N
            # ------------------------------------------------------------------
            with gr.Tab("4. Lịch sử & Webhook n8n"):
                gr.Markdown("Chuyển tác vụ render video nặng (`FFmpeg`, `Faster-Whisper`, `Edge-TTS`, `Ollama`) sang `thaydiep.app.n8n.cloud` hoặc Ubuntu Home Server.")
                with gr.Row():
                    chk_n8n_dry = gr.Checkbox(label="Dry-run xem trước Job JSON (chưa gửi HTTP thật)", value=True)
                    btn_send_n8n = gr.Button("Gửi Job Render sang n8n", variant="primary")
                    btn_refresh_hist = gr.Button("Làm mới bảng lịch sử")

                n8n_result_json = gr.Code(label="Phản hồi Webhook n8n", language="json", lines=10)
                history_df = gr.Dataframe(
                    headers=["Thời gian", "Mã nội dung", "Nền tảng", "Chủ đề", "Compliance", "Thư mục Drive", "Ghi chú", "Link Drive"],
                    value=_history_rows(),
                    interactive=False,
                    wrap=True,
                )

                def _on_send_n8n(payload, n8n_url, dry):
                    if not payload:
                        return json.dumps({"ok": False, "error": "Chưa có dữ liệu 5 Agent từ Tab 2."}, indent=2, ensure_ascii=False)
                    res = trigger_n8n_webhook(payload, webhook_url=n8n_url, dry_run=dry)
                    return json.dumps(res, indent=2, ensure_ascii=False)

                btn_send_n8n.click(_on_send_n8n, [state_payload, cfg_n8n, chk_n8n_dry], [n8n_result_json])
                btn_refresh_hist.click(_history_rows, [], [history_df])

            # ------------------------------------------------------------------
            # TAB 5: AGENCY 4 GIAI ĐOẠN (Ý TƯỞNG -> VIDEO DÀI)
            # ------------------------------------------------------------------
            with gr.Tab("5. Agency 4 Giai Đoạn (Ý tưởng → Video dài)"):
                from agents.video_agency_engine import (
                    VIDEO_PROVIDERS,
                    VO_PROVIDERS,
                    build_qc_report,
                    calculate_word_budget,
                    dispatch_to_n8n_video_pipeline,
                    generate_4stage_video_plan,
                    render_two_column_script_md,
                    sync_video_agency_artifacts,
                )

                state_video_plan = gr.State(value=None)
                gr.Markdown(
                    """
                    ### AI Video Production Agency Agent (4 Giai Đoạn · Final Frame Method · Human-in-the-loop)
                    **Giai đoạn 1:** Tiền kỳ & Kịch bản 2 cột (`2.5–3.0 từ/giây`, mỗi câu = 1 cảnh) → **Giai đoạn 2:** Âm thanh trước, Hình ảnh sau (nối cảnh `3–8s` bằng Final Frame + `v1..v4`) → **Giai đoạn 3:** Hậu kỳ FFmpeg (LUT, `-15 LUFS`, ducking 10%, `.SRT/.ASS`) → **Giai đoạn 4:** QC & Cổng duyệt **Human-in-the-loop**.
                    """
                )

                with gr.Row():
                    va_idea = gr.Textbox(
                        label="Ý tưởng video (từ ngắn 60s đến video dài 10-15 phút)",
                        value="Quy trình 4 giai đoạn biến 1 ý tưởng thành video AI chuyên nghiệp bằng XMasterAI TMĐ",
                        lines=2,
                        scale=3,
                    )
                    va_ratio = gr.Radio(label="Tỷ lệ khung hình", choices=["9:16", "16:9"], value="9:16", scale=1)

                with gr.Row():
                    va_duration = gr.Dropdown(
                        label="Thời lượng mục tiêu (giây)",
                        choices=[30, 60, 90, 180, 300, 600],
                        value=60,
                    )
                    va_wps = gr.Slider(
                        label="Tốc độ đọc tiếng Việt (từ/giây)",
                        minimum=2.5,
                        maximum=3.0,
                        step=0.05,
                        value=2.75,
                    )
                    va_vo_provider = gr.Dropdown(
                        label="Nhà cung cấp Voice (Audio-First)",
                        choices=VO_PROVIDERS,
                        value="edge-tts",
                    )
                    va_vid_provider = gr.Dropdown(
                        label="Nhà cung cấp Video Shot (3-8s)",
                        choices=VIDEO_PROVIDERS,
                        value="kling",
                    )

                with gr.Row():
                    va_audience = gr.Textbox(
                        label="Khán giả mục tiêu",
                        value="Giáo viên, học sinh THPT/GDTX và người tự học công nghệ tại Việt Nam",
                    )
                    va_cta = gr.Textbox(
                        label="Nền tảng & Call-to-Action (CTA)",
                        value="YouTube / TikTok — Lưu video & tải tài liệu thực hành tại thaydiep.pro",
                    )
                    va_affiliate = gr.Checkbox(label="Kèm công khai Affiliate minh bạch", value=True)

                va_budget_md = gr.Markdown(
                    value="**Ngân sách ước tính:** `150–180 từ` (mục tiêu `165 từ`) · `10 shots` (~`6.0s/shot`, nối Final Frame Method)."
                )

                with gr.Row():
                    btn_va_generate = gr.Button("Sinh Kế hoạch 4 Giai Đoạn", variant="primary")
                    va_dry_run = gr.Checkbox(label="Chạy Dry-run khi lưu Drive / gửi n8n", value=True)
                    btn_va_sync_drive = gr.Button("Lưu Drive (02_ / 03_ / 05_)")
                    btn_va_send_n8n = gr.Button("Gửi Pipeline sang n8n")

                va_status_md = gr.Markdown()
                va_script_table = gr.Dataframe(
                    headers=["Shot", "Thời gian", "Thời lượng (s)", "Hình ảnh (Visual & Final Frame)", "Âm thanh (1 câu = 1 cảnh)", "Số từ"],
                    interactive=False,
                    wrap=True,
                )

                with gr.Row():
                    va_script_md = gr.Textbox(label="Kịch bản 2 cột (.MD -> 02_Kich_Ban_Va_Content)", lines=14)
                    va_shot_list_json = gr.Code(label="shot_list.json (S01..Sn + Final Frame + v1..v4 -> 03_Media_Va_Video_Output)", language="json", lines=14)

                with gr.Row():
                    va_qc_json = gr.Code(label="qc_report.json (LUT, -15 LUFS, Human-in-the-loop -> 05_Thong_Ke_Va_Phan_Tich)", language="json", lines=12)
                    va_action_out = gr.Code(label="Kết quả Lưu Drive / Gửi Webhook n8n", language="json", lines=12)

                def _on_va_budget(dur, wps):
                    b = calculate_word_budget(int(dur), float(wps))
                    return (
                        f"**Ngân sách ước tính ({b['duration_seconds']}s @ {b['words_per_sec']} từ/giây):** "
                        f"`{b['min_words']}–{b['max_words']} từ` (mục tiêu `{b['target_words']} từ`) · "
                        f"`{b['shot_count']} shots` (~`{b['avg_shot_sec']}s/shot`, nối Final Frame Method 3–8s)."
                    )

                def _on_va_generate(idea, ratio, dur, wps, vo_p, vid_p, aud, cta, aff, root_id):
                    plan, meta = generate_4stage_video_plan(
                        idea=idea,
                        aspect_ratio=ratio,
                        duration_seconds=int(dur),
                        words_per_sec=float(wps),
                        audience=aud,
                        platform_cta=cta,
                        vo_provider=vo_p,
                        video_provider=vid_p,
                        include_affiliate=aff,
                        drive_root_folder_id=root_id,
                    )
                    table_rows = [
                        [r["shot_id"], r["time_range"], r["thoi_luong_uoc_tinh_giay"], r["hinh_anh"], r["am_thanh"], r["so_tu"]]
                        for r in plan["script_2_cot"]["rows"]
                    ]
                    status_txt = (
                        f"**[HOÀN TẤT]** Project `{plan['meta']['project_id']}` | `{meta['shot_count']}` shots | "
                        f"`{meta['total_words']}` từ (~`{meta['estimated_duration_sec']}s`) | "
                        f"Human Gate: **`{meta['human_gate']}`** | {meta['schema_message']}"
                    )
                    return (
                        plan,
                        status_txt,
                        table_rows,
                        render_two_column_script_md(plan),
                        json.dumps({"project_id": plan["meta"]["project_id"], "shot_list": plan["shot_list"]}, indent=2, ensure_ascii=False),
                        json.dumps(build_qc_report(plan), indent=2, ensure_ascii=False),
                    )

                def _on_va_sync(plan, dry):
                    if not plan:
                        return json.dumps({"ok": False, "error": "Chưa sinh kế hoạch 4 giai đoạn."}, indent=2, ensure_ascii=False)
                    res = sync_video_agency_artifacts(plan, dry_run=dry)
                    return json.dumps(res, indent=2, ensure_ascii=False)

                def _on_va_n8n(plan, n8n_url, dry):
                    if not plan:
                        return json.dumps({"ok": False, "error": "Chưa sinh kế hoạch 4 giai đoạn."}, indent=2, ensure_ascii=False)
                    res = dispatch_to_n8n_video_pipeline(plan, webhook_url=n8n_url, dry_run=dry)
                    return json.dumps(res, indent=2, ensure_ascii=False)

                va_duration.change(_on_va_budget, [va_duration, va_wps], [va_budget_md])
                va_wps.change(_on_va_budget, [va_duration, va_wps], [va_budget_md])
                btn_va_generate.click(
                    _on_va_generate,
                    [va_idea, va_ratio, va_duration, va_wps, va_vo_provider, va_vid_provider, va_audience, va_cta, va_affiliate, cfg_root],
                    [state_video_plan, va_status_md, va_script_table, va_script_md, va_shot_list_json, va_qc_json],
                )
                btn_va_sync_drive.click(_on_va_sync, [state_video_plan, va_dry_run], [va_action_out])
                btn_va_send_n8n.click(_on_va_n8n, [state_video_plan, cfg_n8n, va_dry_run], [va_action_out])

    return demo


def main() -> int:
    parser = argparse.ArgumentParser(description="XMasterAI TMĐ — Social Media Agency Gradio Studio")
    parser.add_argument("--host", default="0.0.0.0", help="Địa chỉ bind server (mặc định 0.0.0.0)")
    parser.add_argument("--port", type=int, default=7860, help="Cổng chạy Gradio (mặc định 7860)")
    parser.add_argument(
        "--share",
        action="store_true",
        default=os.environ.get("GRADIO_SHARE", "").lower() in ("1", "true", "yes"),
        help="Tạo public URL tạm thời (*.gradio.live) — tiện cho Google Colab",
    )
    args = parser.parse_args()

    app = build_gradio_app()
    app.launch(server_name=args.host, server_port=args.port, share=args.share)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
