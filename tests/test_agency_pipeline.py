"""Comprehensive test suite for all 5 Agency Agents & Sequential Orchestrator."""

from __future__ import annotations

from pathlib import Path

from xmasterai_agency.agents import (
    ComplianceMonetizationAgent,
    DriveArchivistAgent,
    ProductionAgent,
    ScriptwriterAgent,
    StrategistAgent,
)
from xmasterai_agency.agents.scriptwriter import enforce_tags_limit
from xmasterai_agency.config import load_config
from xmasterai_agency.drive.base import LocalOnlyBackend
from xmasterai_agency.models import (
    CalendarItem,
    ContentPillar,
    Platform,
    VideoFormat,
)
from xmasterai_agency.orchestrator import AgencyOrchestrator


def test_strategist_30_day_calendar_and_pillar_matrix(tmp_path: Path) -> None:
    cfg = load_config()
    cfg.output_dir = tmp_path
    agent = StrategistAgent(cfg)
    plan = agent.run(days=30, output_dir=tmp_path)

    assert plan.total_days == 30
    assert len(plan.calendar) == 30
    assert plan.pillar_distribution[ContentPillar.GIA_TRI_GIAO_DUC.value] == 15
    assert plan.pillar_distribution[ContentPillar.TRUYEN_CAM_HUNG.value] == 9
    assert plan.pillar_distribution[ContentPillar.CHUYEN_DOI.value] == 6
    assert Path(plan.artifact_paths["calendar_csv"]).exists()
    assert Path(plan.artifact_paths["calendar_json"]).exists()
    assert Path(plan.artifact_paths["keyword_report_md"]).exists()


def test_scriptwriter_short_and_long_formats_with_500_char_tag_cap(tmp_path: Path) -> None:
    cfg = load_config()
    cfg.output_dir = tmp_path
    sw = ScriptwriterAgent(cfg)

    # Verify strict 500-char tag limit
    long_tags = [f"tu khoa seo sieu dai so {i:03d} xmasterai" for i in range(40)]
    trimmed, count = enforce_tags_limit(long_tags, max_chars=500)
    assert count <= 500
    assert len(", ".join(trimmed)) == count

    short_item = CalendarItem(
        day=1,
        publish_date="2026-12-28",
        content_id="TEST-SHORT-01",
        pillar=ContentPillar.GIA_TRI_GIAO_DUC,
        platform=Platform.TIKTOK,
        video_format=VideoFormat.SHORT_9_16,
        target_duration_label="60s",
        topic="Công thức Prompt R-C-D-S-O",
        primary_keyword="cách viết prompt AI chuẩn",
        secondary_keywords=["prompt R-C-D-S-O", "XMasterAI TMD"],
        hook_angle="Đừng gõ 1 dòng lệnh cụt lủn nữa!",
        cta_goal="Follow XMasterAI TMĐ",
        monetization_type="Authority",
    )
    short_script = sw.run(short_item, output_dir=tmp_path)
    assert short_script.video_format == VideoFormat.SHORT_9_16
    assert short_script.seo.tags_char_count <= 500
    assert Path(short_script.artifact_paths["script_md"]).exists()
    assert Path(short_script.artifact_paths["script_docx"]).exists()

    long_item = short_item.model_copy(
        update={
            "day": 5,
            "content_id": "TEST-LONG-05",
            "platform": Platform.YOUTUBE_LONG,
            "video_format": VideoFormat.LONG_16_9,
            "target_duration_label": "12 phút",
        }
    )
    long_script = sw.run(long_item, output_dir=tmp_path)
    assert long_script.video_format == VideoFormat.LONG_16_9
    assert long_script.target_duration_seconds >= 480


def test_compliance_blocks_mmo_scam_and_applies_affiliate_disclosure(tmp_path: Path) -> None:
    cfg = load_config()
    cfg.output_dir = tmp_path
    sw = ScriptwriterAgent(cfg)
    comp = ComplianceMonetizationAgent(cfg)

    # Case 1: Clean affiliate conversion script -> PASS + disclosure applied
    aff_item = CalendarItem(
        day=4,
        publish_date="2026-12-31",
        content_id="TEST-AFF-04",
        pillar=ContentPillar.CHUYEN_DOI,
        platform=Platform.SHOPEE_VIDEO,
        video_format=VideoFormat.SHORT_9_16,
        target_duration_label="70s",
        topic="Review micro cài áo học trực tuyến",
        primary_keyword="micro thu âm cài áo",
        secondary_keywords=["mic dạy học"],
        hook_angle="Tiếng rè làm người xem lướt ngay!",
        cta_goal="Xem link micro tại mô tả",
        monetization_type="Shopee Affiliate",
        affiliate_product_id="AFF-MIC-01",
    )
    aff_script = sw.run(aff_item, output_dir=tmp_path)
    res_clean = comp.run(aff_script, output_dir=tmp_path)
    assert res_clean.approved is True
    assert res_clean.disclosure_applied is True
    assert "#QuangCao" in res_clean.updated_hashtags
    assert "Lưu ý minh bạch" in res_clean.updated_description
    assert Path(res_clean.artifact_paths["affiliate_registry_csv"]).exists()
    assert Path(res_clean.artifact_paths["revenue_tax_ledger_csv"]).exists()

    # Case 2: Scammy MMO promise -> BLOCKED
    scam_script = aff_script.model_copy(
        update={
            "content_id": "TEST-SCAM-99",
            "full_voiceover_text": "Tham gia ngay để kiếm tiền thụ động 100% không cần làm gì vẫn có tiền và làm giàu sau 1 đêm!",
        }
    )
    res_scam = comp.run(scam_script, output_dir=tmp_path)
    assert res_scam.approved is False
    assert res_scam.status == "BLOCKED"
    assert res_scam.risk_score >= 50


def test_production_renders_real_mp4_with_srt_and_ass(tmp_path: Path) -> None:
    cfg = load_config()
    cfg.output_dir = tmp_path
    sw = ScriptwriterAgent(cfg)
    prod = ProductionAgent(cfg)

    item = CalendarItem(
        day=1,
        publish_date="2026-12-28",
        content_id="TEST-VID-01",
        pillar=ContentPillar.GIA_TRI_GIAO_DUC,
        platform=Platform.YOUTUBE_SHORTS,
        video_format=VideoFormat.SHORT_9_16,
        target_duration_label="60s",
        topic="Prompt R-C-D-S-O XMasterAI TMĐ",
        primary_keyword="prompt R-C-D-S-O",
        secondary_keywords=["XMasterAI TMD"],
        hook_angle="Đừng gõ lệnh cụt lủn nữa!",
        cta_goal="Truy cập thaydiep.pro",
        monetization_type="YPP Shorts",
    )
    script = sw.run(item, output_dir=tmp_path)
    out = prod.run(script, output_dir=tmp_path, max_render_seconds=6.0)

    assert Path(out.video_path).exists()
    assert Path(out.video_path).stat().st_size > 10_000
    assert Path(out.srt_path).exists()
    assert Path(out.ass_path).exists()
    assert out.bgm_volume == 0.10


def test_orchestrator_end_to_end_local_backend(tmp_path: Path) -> None:
    cfg = load_config()
    cfg.output_dir = tmp_path
    orch = AgencyOrchestrator(cfg, drive_backend=LocalOnlyBackend())

    report = orch.run_pipeline(
        days=30,
        script_days=[1, 4, 5],
        produce_days=[1],
        sync_drive=True,
        max_render_seconds=5.0,
    )
    assert report.content_plan is not None
    assert len(report.scripts) == 3
    assert len(report.compliance_reports) == 3
    assert len(report.productions) == 1
    assert report.archivist_output is not None
    assert len(report.archivist_output.folder_ids) >= 11  # root + 6 top + 4 platforms
