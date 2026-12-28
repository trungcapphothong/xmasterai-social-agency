"""Command-line interface for XMasterAI TMĐ Social Media Agency Agent."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import List, Optional

from xmasterai_agency.agents import DriveArchivistAgent
from xmasterai_agency.config import load_config
from xmasterai_agency.orchestrator import AgencyOrchestrator


def _parse_day_list(raw: str) -> List[int]:
    if not raw.strip():
        return []
    return [int(x.strip()) for x in raw.split(",") if x.strip()]


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        prog="xmasterai-agency",
        description="Hệ thống Multi-Agent AI Xây kênh Mạng xã hội Đa nền tảng — XMasterAI TMĐ",
    )
    parser.add_argument("--config", type=Path, default=None, help="Đường dẫn tới agency_config.yaml")
    parser.add_argument(
        "--drive-backend",
        choices=["gdrive_cli", "google_api", "gas_webapp", "local_only"],
        default=None,
        help="Ghi đè backend Google Drive",
    )

    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("init-drive", help="Khởi tạo cây 6 thư mục chuẩn trong Google Drive Root Folder")

    run_p = sub.add_parser("run-pipeline", help="Chạy trọn bộ 5 Agent (Chiến lược -> Kịch bản -> Kiểm duyệt -> Sản xuất -> Drive)")
    run_p.add_argument("--days", type=int, default=30, help="Số ngày lập lịch nội dung (mặc định: 30)")
    run_p.add_argument("--script-days", type=str, default="1,2,3,4,5", help="Danh sách ngày viết kịch bản (vd: 1,2,3,4,5)")
    run_p.add_argument("--produce-days", type=str, default="1", help="Danh sách ngày render video MP4 (vd: 1)")
    run_p.add_argument("--no-drive-sync", action="store_true", help="Chỉ xuất cục bộ, chưa đồng bộ lên Google Drive")
    run_p.add_argument("--max-render-seconds", type=float, default=None, help="Giới hạn độ dài render demo (giây)")

    args = parser.parse_args(argv)
    cfg = load_config(args.config)
    if args.drive_backend:
        cfg.google_drive.backend = args.drive_backend

    if args.command == "init-drive":
        archivist = DriveArchivistAgent(cfg)
        folders = archivist.initialize_folder_tree()
        print(json.dumps({"root_folder_id": cfg.google_drive.root_folder_id, "folders": folders}, indent=2, ensure_ascii=False))
        return 0

    if args.command == "run-pipeline":
        orchestrator = AgencyOrchestrator(cfg)
        report = orchestrator.run_pipeline(
            days=args.days,
            script_days=_parse_day_list(args.script_days),
            produce_days=_parse_day_list(args.produce_days),
            sync_drive=not args.no_drive_sync,
            max_render_seconds=args.max_render_seconds,
        )
        print(f"[OK] Run ID: {report.run_id}")
        print(f"  - Calendar items: {report.content_plan.total_days if report.content_plan else 0}")
        print(f"  - Scripts generated: {len(report.scripts)}")
        print(f"  - Compliance audits: {len(report.compliance_reports)} (Approved: {sum(1 for c in report.compliance_reports if c.approved)})")
        print(f"  - Videos rendered: {len(report.productions)}")
        if report.archivist_output:
            ok = sum(1 for r in report.archivist_output.records if r.action in ("uploaded", "updated"))
            fail = sum(1 for r in report.archivist_output.records if r.action == "failed")
            print(f"  - Drive Sync ({report.archivist_output.backend}): {ok} synced, {fail} failed")
        return 0

    return 1


if __name__ == "__main__":
    sys.exit(main())
