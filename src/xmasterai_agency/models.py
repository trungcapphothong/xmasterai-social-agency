"""Typed Pydantic data contracts shared across the 5 Agency Agents."""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field


class ContentPillar(str, Enum):
    GIA_TRI_GIAO_DUC = "Giá trị / Giáo dục (AI, Tin học, STEM, Đời sống)"
    TRUYEN_CAM_HUNG = "Truyền cảm hứng (Thực học - Thực hành)"
    CHUYEN_DOI = "Chuyển đổi (Affiliate / Sản phẩm số)"


class Platform(str, Enum):
    YOUTUBE_SHORTS = "YouTube Shorts"
    YOUTUBE_LONG = "YouTube Long"
    TIKTOK = "TikTok"
    FACEBOOK_REELS = "Facebook Reels"
    SHOPEE_VIDEO = "Shopee Video"


class VideoFormat(str, Enum):
    SHORT_9_16 = "9:16"
    LONG_16_9 = "16:9"


class KeywordCluster(BaseModel):
    primary_keyword: str
    secondary_keywords: List[str] = Field(default_factory=list)
    search_intent: Literal["Informational", "Inspirational", "Commercial", "Transactional"]
    estimated_competition: Literal["Low", "Medium", "High"] = "Medium"
    target_platforms: List[Platform] = Field(default_factory=list)
    pillar: ContentPillar


class CalendarItem(BaseModel):
    day: int = Field(..., ge=1, le=31)
    publish_date: str
    content_id: str
    pillar: ContentPillar
    platform: Platform
    video_format: VideoFormat
    target_duration_label: str
    topic: str
    primary_keyword: str
    secondary_keywords: List[str] = Field(default_factory=list)
    hook_angle: str
    cta_goal: str
    monetization_type: str
    affiliate_product_id: Optional[str] = None
    status: str = "Planned"


class ContentPlanOutput(BaseModel):
    generated_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    niche: str
    total_days: int
    pillar_distribution: Dict[str, int]
    keyword_clusters: List[KeywordCluster]
    calendar: List[CalendarItem]
    artifact_paths: Dict[str, str] = Field(default_factory=dict)


class ScriptSection(BaseModel):
    section_name: str
    time_range: str
    voiceover: str
    visual_cue: str
    on_screen_text: str


class SEOPack(BaseModel):
    ctr_titles: List[str]
    selected_title: str
    description: str
    tags: List[str]
    tags_char_count: int = Field(..., le=500)
    hashtags: List[str]
    thumbnail_concept: str
    pinned_comment: str


class ScriptOutput(BaseModel):
    content_id: str
    platform: Platform
    video_format: VideoFormat
    pillar: ContentPillar
    target_duration_seconds: int
    hook_3s: str
    sections: List[ScriptSection]
    full_voiceover_text: str
    cta_text: str
    seo: SEOPack
    affiliate_product_id: Optional[str] = None
    artifact_paths: Dict[str, str] = Field(default_factory=dict)


class ProductionOutput(BaseModel):
    content_id: str
    video_format: VideoFormat
    tts_engine: str
    tts_voice: str
    subtitle_engine: str
    ffmpeg_encoder: str
    bgm_volume: float
    duration_seconds: float
    audio_path: str
    srt_path: str
    ass_path: str
    video_path: str
    comfyui_workflow_path: Optional[str] = None
    notes: List[str] = Field(default_factory=list)


class ComplianceIssue(BaseModel):
    severity: Literal["LOW", "MEDIUM", "HIGH", "CRITICAL"]
    category: str
    message: str
    matched_term: Optional[str] = None
    recommendation: str


class AffiliateProduct(BaseModel):
    product_id: str
    name: str
    network: Literal["Shopee Affiliate", "YouTube Shopping", "CPA/CPS", "XMasterAI Digital"]
    url: str
    commission_rate_pct: float
    category: str
    notes: str = ""


class ComplianceOutput(BaseModel):
    content_id: str
    approved: bool
    status: Literal["PASS", "PASS_WITH_WARNINGS", "BLOCKED"]
    risk_score: int = Field(..., ge=0, le=100)
    issues: List[ComplianceIssue] = Field(default_factory=list)
    attached_affiliate: Optional[AffiliateProduct] = None
    updated_description: str
    updated_hashtags: List[str]
    disclosure_applied: bool
    tax_compliance_note: str
    artifact_paths: Dict[str, str] = Field(default_factory=dict)


class DriveSyncRecord(BaseModel):
    local_path: str
    drive_folder_key: str
    drive_folder_path: str
    drive_file_id: Optional[str] = None
    drive_web_url: Optional[str] = None
    action: Literal["uploaded", "updated", "skipped_local_only", "failed"]
    error: Optional[str] = None


class ArchivistOutput(BaseModel):
    root_folder_id: str
    backend: str
    folder_ids: Dict[str, str] = Field(default_factory=dict)
    records: List[DriveSyncRecord] = Field(default_factory=list)
    manifest_path: Optional[str] = None


class AgentExecutionLog(BaseModel):
    agent_name: str
    started_at: str
    completed_at: str
    duration_ms: int
    status: Literal["success", "failed"]
    summary: str
    metadata: Dict[str, Any] = Field(default_factory=dict)


class PipelineRunReport(BaseModel):
    run_id: str
    started_at: str
    completed_at: str
    brand_name: str
    drive_root_folder_id: str
    content_plan: Optional[ContentPlanOutput] = None
    scripts: List[ScriptOutput] = Field(default_factory=list)
    compliance_reports: List[ComplianceOutput] = Field(default_factory=list)
    productions: List[ProductionOutput] = Field(default_factory=list)
    archivist_output: Optional[ArchivistOutput] = None
    execution_logs: List[AgentExecutionLog] = Field(default_factory=list)
