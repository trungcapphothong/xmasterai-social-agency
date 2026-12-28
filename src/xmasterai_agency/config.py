"""Configuration loader combining YAML config and environment overrides."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Dict, List, Tuple
import yaml
from pydantic import BaseModel, Field


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CONFIG_PATH = PROJECT_ROOT / "config" / "agency_config.yaml"
DEFAULT_KB_PATH = PROJECT_ROOT / "knowledge_base" / "bi_quyet_xay_kenh_va_kiem_tien.md"
DEFAULT_BRAND_GUIDE_PATH = PROJECT_ROOT / "config" / "brand_guidelines_xmasterai.md"


class BrandConfig(BaseModel):
    name: str = "XMasterAI TMĐ"
    owner: str = "Thầy Trương Minh Điệp"
    slogan: str = "Con đường làm chủ. Thực học - Thực hành AI mở rộng."
    email: str = "trungcapphothong@gmail.com"
    ecosystem_urls: List[str] = Field(default_factory=list)
    tone_of_voice: List[str] = Field(default_factory=list)
    prompt_standard: str = "R-C-D-S-O"


class DriveFoldersConfig(BaseModel):
    admin: str = "00_Quan_Tri_He_Thong"
    planning_seo: str = "01_Ke_Hoach_Va_SEO"
    scripts_content: str = "02_Kich_Ban_Va_Content"
    media_output: str = "03_Media_Va_Video_Output"
    affiliate_monetization: str = "04_Affiliate_Va_Kiem_Tien"
    analytics: str = "05_Thong_Ke_Va_Phan_Tich"


class GoogleDriveConfig(BaseModel):
    account: str = "trungcapphothong@gmail.com"
    root_folder_id: str = "1SajCK4H8xuqR4nNwoEdSXtvRzrRDuu0g"
    root_folder_url: str = "https://drive.google.com/drive/folders/1SajCK4H8xuqR4nNwoEdSXtvRzrRDuu0g"
    backend: str = "gdrive_cli"
    folders: DriveFoldersConfig = Field(default_factory=DriveFoldersConfig)
    platform_subfolders: List[str] = Field(
        default_factory=lambda: ["YouTube", "TikTok", "Facebook_Reels", "Shopee_Video"]
    )


class VideoConfig(BaseModel):
    short_resolution: Tuple[int, int] = (1080, 1920)
    long_resolution: Tuple[int, int] = (1920, 1080)
    fps: int = 30
    encoder_priority: List[str] = Field(
        default_factory=lambda: ["h264_nvenc", "h264_vaapi", "libx264"]
    )
    crf: int = 23
    preset: str = "medium"
    audio_bitrate: str = "192k"
    bgm_volume: float = 0.10
    loudnorm_target_i: int = -16


class ProductionConfig(BaseModel):
    tts_voice_male: str = "vi-VN-NamMinhNeural"
    tts_voice_female: str = "vi-VN-HoaiMyNeural"
    tts_rate: str = "+4%"
    subtitle_engine: str = "auto"
    video: VideoConfig = Field(default_factory=VideoConfig)


class ComplianceConfig(BaseModel):
    require_affiliate_disclosure: bool = True
    disclosure_text_vi: str = (
        "Lưu ý minh bạch: Một số đường link bên dưới là liên kết tiếp thị (Affiliate). "
        "Khi bạn mua hàng qua link, kênh có thể nhận hoa hồng nhỏ để duy trì sản xuất nội dung miễn phí "
        "mà bạn không tốn thêm bất kỳ chi phí nào."
    )
    disclosure_hashtags: List[str] = Field(
        default_factory=lambda: ["#QuangCao", "#TiepThiLienKet", "#XMasterAITMD"]
    )
    mmo_scam_red_flags: List[str] = Field(default_factory=list)
    tax_withholding_rate_personal: float = 0.10


class SEOConfig(BaseModel):
    max_tags_chars: int = 500
    hook_duration_seconds: int = 3
    short_min_seconds: int = 30
    short_max_seconds: int = 90
    long_min_minutes: int = 8
    long_max_minutes: int = 15


class AgencyConfig(BaseModel):
    brand: BrandConfig = Field(default_factory=BrandConfig)
    google_drive: GoogleDriveConfig = Field(default_factory=GoogleDriveConfig)
    content_strategy: Dict[str, Any] = Field(default_factory=dict)
    seo: SEOConfig = Field(default_factory=SEOConfig)
    production: ProductionConfig = Field(default_factory=ProductionConfig)
    compliance: ComplianceConfig = Field(default_factory=ComplianceConfig)
    output_dir: Path = Field(default_factory=lambda: PROJECT_ROOT / "output")
    knowledge_base_path: Path = Field(default_factory=lambda: DEFAULT_KB_PATH)
    brand_guidelines_path: Path = Field(default_factory=lambda: DEFAULT_BRAND_GUIDE_PATH)


def load_config(config_path: Path | str | None = None) -> AgencyConfig:
    """Load YAML config and apply environment variable overrides."""
    path = Path(config_path) if config_path else DEFAULT_CONFIG_PATH
    raw: Dict[str, Any] = {}
    if path.exists():
        with path.open("r", encoding="utf-8") as fh:
            raw = yaml.safe_load(fh) or {}

    cfg = AgencyConfig.model_validate(raw)

    # Apply environment overrides cleanly
    if env_backend := os.getenv("DRIVE_BACKEND"):
        cfg.google_drive.backend = env_backend
    if env_root := os.getenv("GOOGLE_DRIVE_ROOT_FOLDER_ID"):
        cfg.google_drive.root_folder_id = env_root
    if env_email := os.getenv("GOOGLE_ACCOUNT_EMAIL"):
        cfg.google_drive.account = env_email
    if env_voice := os.getenv("TTS_VOICE_SHORT"):
        cfg.production.tts_voice_male = env_voice
    if env_out := os.getenv("AGENCY_OUTPUT_DIR"):
        cfg.output_dir = Path(env_out)

    return cfg
