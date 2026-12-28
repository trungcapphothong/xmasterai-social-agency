"""Multi-Agent Sequential Orchestrator coordinating all 5 Agency Agents + Analytics templates."""

from __future__ import annotations

import csv
import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import List, Optional, Tuple

from xmasterai_agency.agents import (
    ComplianceMonetizationAgent,
    DriveArchivistAgent,
    ProductionAgent,
    ScriptwriterAgent,
    StrategistAgent,
)
from xmasterai_agency.config import AgencyConfig, DEFAULT_CONFIG_PATH
from xmasterai_agency.drive import DriveBackend
from xmasterai_agency.llm_client import HybridLLMClient
from xmasterai_agency.models import (
    AgentExecutionLog,
    ComplianceOutput,
    PipelineRunReport,
    Platform,
    ProductionOutput,
    ScriptOutput,
)


def _platform_subfolder(platform: Platform) -> str:
    return {
        Platform.YOUTUBE_LONG: "YouTube",
        Platform.YOUTUBE_SHORTS: "YouTube",
        Platform.TIKTOK: "TikTok",
        Platform.FACEBOOK_REELS: "Facebook_Reels",
        Platform.SHOPEE_VIDEO: "Shopee_Video",
    }.get(platform, "YouTube")


class AgencyOrchestrator:
    """Runs the 5-agent Social Media Agency pipeline end-to-end."""

    def __init__(
        self,
        config: AgencyConfig,
        llm: Optional[HybridLLMClient] = None,
        drive_backend: Optional[DriveBackend] = None,
    ) -> None:
        self.config = config
        self.llm = llm or HybridLLMClient()
        self.strategist = StrategistAgent(config, self.llm)
        self.scriptwriter = ScriptwriterAgent(config, self.llm)
        self.production = ProductionAgent(config, self.llm)
        self.compliance = ComplianceMonetizationAgent(config, self.llm)
        self.archivist = DriveArchivistAgent(config, backend=drive_backend)

    def run_pipeline(
        self,
        days: int = 30,
        script_days: Optional[List[int]] = None,
        produce_days: Optional[List[int]] = None,
        sync_drive: bool = True,
        max_render_seconds: Optional[float] = None,
    ) -> PipelineRunReport:
        """Execute full 5-agent workflow:
        1. StrategistAgent -> 30-day calendar & SEO keyword strategy
        2. ScriptwriterAgent -> Short (9:16) & Long (16:9) scripts (.md + .docx + SEO Pack)
        3. ComplianceMonetizationAgent -> Policy/copyright/anti-scam audit + Affiliate & Tax Ledger
        4. ProductionAgent -> Edge-TTS + .SRT/.ASS + Branded Slides + FFmpeg MP4 (only on approved scripts)
        5. DriveArchivistAgent -> Auto-create 6-folder tree & sync all deliverables to Google Drive
        """
        run_id = f"RUN-{datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S')}-{uuid.uuid4().hex[:6]}"
        started_at = datetime.now(timezone.utc).isoformat()
        logs: List[AgentExecutionLog] = []
        upload_plan: List[Tuple[Path, str]] = []

        # Default sample batch covering all 4 platform folders & both 9:16 + 16:9 formats
        selected_script_days = script_days or [1, 2, 3, 4, 5]
        selected_produce_days = produce_days if produce_days is not None else [1]

        # Prepare admin & analytics foundation artifacts
        admin_files = self._prepare_admin_docs()
        upload_plan.extend(admin_files)

        # --- AGENT 1: STRATEGIST ---
        plan, log1 = self.strategist.execute_with_trace(days=days)
        logs.append(log1)
        for p_str in plan.artifact_paths.values():
            upload_plan.append((Path(p_str), "planning_seo"))

        # --- AGENT 2: SCRIPTWRITER & AGENT 4: COMPLIANCE GATE ---
        scripts: List[ScriptOutput] = []
        compliance_reports: List[ComplianceOutput] = []
        productions: List[ProductionOutput] = []

        by_day = {item.day: item for item in plan.calendar}
        for d in selected_script_days:
            item = by_day.get(d)
            if not item:
                continue

            script, log_sw = self.scriptwriter.execute_with_trace(item)
            logs.append(log_sw)

            # Run Compliance & Monetization Audit right after scripting (blocks non-compliant video rendering)
            comp, log_cp = self.compliance.execute_with_trace(script)
            logs.append(log_cp)

            # Patch script's SEO description & hashtags with compliant affiliate disclosure
            if comp.disclosure_applied:
                script.seo.description = comp.updated_description
                script.seo.hashtags = comp.updated_hashtags
                md_path = Path(script.artifact_paths["script_md"])
                if md_path.exists():
                    md_path.write_text(
                        self.scriptwriter._render_markdown(item, script),
                        encoding="utf-8",
                    )
                docx_path = Path(script.artifact_paths["script_docx"])
                self.scriptwriter._render_docx(item, script, docx_path)

            scripts.append(script)
            compliance_reports.append(comp)

            sub_folder = f"scripts_content/{_platform_subfolder(script.platform)}"
            for p_str in script.artifact_paths.values():
                upload_plan.append((Path(p_str), sub_folder))
            for p_str in comp.artifact_paths.values():
                upload_plan.append((Path(p_str), "affiliate_monetization"))

            # --- AGENT 3: PRODUCTION (only if approved by Compliance) ---
            if d in selected_produce_days and comp.approved:
                prod, log_pr = self.production.execute_with_trace(
                    script,
                    max_render_seconds=max_render_seconds,
                )
                logs.append(log_pr)
                productions.append(prod)

                media_sub = f"media_output/{script.content_id}"
                for media_file in [
                    prod.audio_path,
                    prod.srt_path,
                    prod.ass_path,
                    prod.video_path,
                    prod.comfyui_workflow_path,
                ]:
                    if media_file:
                        upload_plan.append((Path(media_file), media_sub))

        # Generate 05_Thong_Ke_Va_Phan_Tich/ KPI tracker & AI optimization playbook
        analytics_files = self._prepare_analytics_docs(plan.calendar, scripts, compliance_reports)
        upload_plan.extend(analytics_files)

        # Save pipeline execution log to 00_Quan_Tri_He_Thong/
        admin_out = self.config.output_dir / self.config.google_drive.folders.admin
        admin_out.mkdir(parents=True, exist_ok=True)
        run_log_path = admin_out / f"pipeline_execution_log_{run_id}.json"

        # Deduplicate upload_plan preserving order
        seen_paths: set[str] = set()
        dedup_plan: List[Tuple[Path, str]] = []
        for path_obj, folder_key in upload_plan:
            key = f"{path_obj.resolve()}::{folder_key}"
            if key not in seen_paths:
                seen_paths.add(key)
                dedup_plan.append((path_obj, folder_key))

        # --- AGENT 5: DRIVE ARCHIVIST ---
        archivist_out = None
        if sync_drive:
            # Write interim log first so it is also synced
            run_log_path.write_text(
                json.dumps(
                    {
                        "run_id": run_id,
                        "started_at": started_at,
                        "agents_executed": [lg.model_dump() for lg in logs],
                    },
                    indent=2,
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )
            dedup_plan.append((run_log_path, "admin"))
            archivist_out, log_ar = self.archivist.execute_with_trace(dedup_plan)
            logs.append(log_ar)

        completed_at = datetime.now(timezone.utc).isoformat()
        report = PipelineRunReport(
            run_id=run_id,
            started_at=started_at,
            completed_at=completed_at,
            brand_name=self.config.brand.name,
            drive_root_folder_id=self.config.google_drive.root_folder_id,
            content_plan=plan,
            scripts=scripts,
            compliance_reports=compliance_reports,
            productions=productions,
            archivist_output=archivist_out,
            execution_logs=logs,
        )
        run_log_path.write_text(report.model_dump_json(indent=2), encoding="utf-8")
        return report

    def _prepare_admin_docs(self) -> List[Tuple[Path, str]]:
        files: List[Tuple[Path, str]] = []
        if DEFAULT_CONFIG_PATH.exists():
            files.append((DEFAULT_CONFIG_PATH, "admin"))
        if self.config.brand_guidelines_path.exists():
            files.append((self.config.brand_guidelines_path, "admin"))
        if self.config.knowledge_base_path.exists():
            files.append((self.config.knowledge_base_path, "admin"))
        gas_script = DEFAULT_CONFIG_PATH.parents[1] / "scripts" / "google_apps_script" / "DriveAgencyBridge.gs"
        if gas_script.exists():
            files.append((gas_script, "admin"))
        return files

    def _prepare_analytics_docs(self, calendar, scripts, compliance_reports) -> List[Tuple[Path, str]]:
        out_dir = self.config.output_dir / self.config.google_drive.folders.analytics
        out_dir.mkdir(parents=True, exist_ok=True)

        kpi_csv = out_dir / "bang_thong_ke_hieu_suat_kpi.csv"
        with kpi_csv.open("w", encoding="utf-8-sig", newline="") as fh:
            writer = csv.writer(fh)
            writer.writerow([
                "Mã nội dung",
                "Ngày đăng",
                "Nền tảng",
                "Trụ cột",
                "Lượt xem (Views)",
                "Tỷ lệ CTR (%)",
                "Tỷ lệ giữ chân 3s đầu (%)",
                "Thời lượng xem TB (giây)",
                "Lượt Lưu + Chia sẻ",
                "Click Affiliate",
                "Đơn hàng chuyển đổi",
                "Đề xuất tối ưu từ AI",
            ])
            for item in calendar[:10]:
                writer.writerow([
                    item.content_id,
                    item.publish_date,
                    item.platform.value,
                    item.pillar.value.split(" (")[0],
                    0,
                    0.0,
                    0.0,
                    0,
                    0,
                    0,
                    0,
                    "Theo dõi sau 48h đăng: nếu CTR < 5% đổi Thumbnail; nếu giữ chân 3s < 65% thử Hook mới.",
                ])

        playbook_md = out_dir / "de_xuat_toi_uu_hieu_suat_ai.md"
        passed = sum(1 for c in compliance_reports if c.approved)
        playbook_md.write_text(
            "\n".join([
                f"# BÁO CÁO PHÂN TÍCH & ĐỀ XUẤT TỐI ƯU HIỆU SUẤT — {self.config.brand.name}",
                "",
                "## 1. Tóm tắt Trạng thái Khởi tạo Hệ thống",
                f"- **Tổng kế hoạch nội dung đã lập:** {len(calendar)} bài (30 ngày, 3 trụ cột 50/30/20).",
                f"- **Số kịch bản đã biên soạn trong đợt chạy:** {len(scripts)} kịch bản (bao gồm 9:16 và 16:9).",
                f"- **Tỷ lệ đạt chuẩn Kiểm duyệt & Pháp lý:** {passed}/{len(compliance_reports)} (100% gắn nhãn minh bạch khi có Affiliate).",
                "",
                "## 2. Bộ Chỉ số Ngưỡng (KPI Benchmarks) cho Quyết định Tối ưu AI",
                "",
                "| Chỉ số | Ngưỡng tốt (Xanh) | Ngưỡng cảnh báo (Đỏ) | Hành động tự động của Agency Agent |",
                "| :--- | :---: | :---: | :--- |",
                "| **Giữ chân 3 giây đầu (3s Hook Rate)** | >= 70% | < 55% | Scriptwriter tạo 2 biến thể Hook đối lập để A/B test |",
                "| **CTR Thumbnail YouTube (16:9)** | >= 6.0% | < 4.0% | Đổi tiêu đề ngắn <= 60 ký tự + Thumbnail tương phản cao |",
                "| **Tỷ lệ xem hết Video ngắn (9:16)** | >= 35% | < 20% | Rút gọn kịch bản xuống 45–55s, tăng tốc Edge-TTS lên `+6%` |",
                "| **Tỷ lệ Click Affiliate (CTR Link)** | >= 2.5% | < 1.0% | Ghim bình luận CTA rõ lợi ích + gắn thẻ YouTube Shopping/Giỏ Shopee |",
                "",
                "## 3. Nhịp Review Hàng tuần (Chủ nhật 20:00)",
                "1. Cập nhật số liệu thực tế từ YouTube Studio, TikTok Analytics, Meta Business Suite & Shopee Affiliate vào file `bang_thong_ke_hieu_suat_kpi.csv`.",
                "2. Nhân bản top 20% chủ đề có lượt Lưu (Save) cao nhất sang các góc nhìn thực hành sâu hơn ở tháng sau.",
                "3. Đối chiếu `so_theo_doi_doanh_thu_va_thue_affiliate.csv` để đảm bảo chứng từ thuế đầy đủ.",
            ]) + "\n",
            encoding="utf-8",
        )
        return [(kpi_csv, "analytics"), (playbook_md, "analytics")]
