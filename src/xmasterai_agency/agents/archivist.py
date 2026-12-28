"""Agent 5: Drive Archivist Agent — Initializes the 6-folder tree & syncs all outputs idempotently."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from xmasterai_agency.agents.base import BaseAgent
from xmasterai_agency.config import AgencyConfig
from xmasterai_agency.drive import DriveBackend, create_drive_backend
from xmasterai_agency.models import ArchivistOutput, DriveSyncRecord


class DriveArchivistAgent(BaseAgent):
    name = "DriveArchivistAgent"
    role_description = (
        "Khởi tạo cây 6 thư mục chuẩn trong Google Drive ID 1SajCK4H8xuqR4nNwoEdSXtvRzrRDuu0g "
        "và đồng bộ tự động toàn bộ kịch bản, phụ đề, video, bảng theo dõi & log."
    )

    def __init__(self, config: AgencyConfig, backend: Optional[DriveBackend] = None) -> None:
        super().__init__(config)
        self.backend = backend or create_drive_backend(config.google_drive.backend)

    def initialize_folder_tree(self) -> Dict[str, str]:
        """Ensure the exact 6-folder structure (and platform subfolders) exists under Root Folder ID."""
        root_id = self.config.google_drive.root_folder_id
        fcfg = self.config.google_drive.folders
        folder_map: Dict[str, str] = {"root": root_id}

        top_folders = {
            "admin": fcfg.admin,
            "planning_seo": fcfg.planning_seo,
            "scripts_content": fcfg.scripts_content,
            "media_output": fcfg.media_output,
            "affiliate_monetization": fcfg.affiliate_monetization,
            "analytics": fcfg.analytics,
        }
        for key, folder_name in top_folders.items():
            folder_map[key] = self.backend.ensure_folder(folder_name, root_id)

        # Create platform subfolders inside 02_Kich_Ban_Va_Content/
        scripts_parent = folder_map["scripts_content"]
        for platform_name in self.config.google_drive.platform_subfolders:
            folder_map[f"scripts_content/{platform_name}"] = self.backend.ensure_folder(platform_name, scripts_parent)

        return folder_map

    def run(
        self,
        upload_plan: List[Tuple[Path, str]],
        output_dir: Optional[Path] = None,
    ) -> ArchivistOutput:
        """Initialize folders and upload/update every (local_path, folder_key) pair.

        folder_key supports top-level keys (e.g. 'planning_seo') or nested paths
        (e.g. 'scripts_content/YouTube' or 'media_output/XMA-D01-YOU').
        """
        folder_ids = self.initialize_folder_tree()
        records: List[DriveSyncRecord] = []

        for local_path, folder_key in upload_plan:
            p = Path(local_path)
            if not p.exists() or not p.is_file():
                continue

            target_folder_id = self._resolve_folder_id(folder_key, folder_ids)
            try:
                meta, action = self.backend.upload_or_update(p, target_folder_id)
                records.append(
                    DriveSyncRecord(
                        local_path=str(p),
                        drive_folder_key=folder_key,
                        drive_folder_path=self._human_folder_path(folder_key),
                        drive_file_id=meta.file_id,
                        drive_web_url=meta.web_url,
                        action=action,  # type: ignore[arg-type]
                    )
                )
            except Exception as exc:
                records.append(
                    DriveSyncRecord(
                        local_path=str(p),
                        drive_folder_key=folder_key,
                        drive_folder_path=self._human_folder_path(folder_key),
                        action="failed",
                        error=str(exc),
                    )
                )

        # Write sync manifest locally & upload it to 00_Quan_Tri_He_Thong/
        admin_dir = (output_dir or self.config.output_dir) / self.config.google_drive.folders.admin
        admin_dir.mkdir(parents=True, exist_ok=True)
        manifest_path = admin_dir / "drive_sync_manifest.json"
        manifest_payload = {
            "synced_at": datetime.now(timezone.utc).isoformat(),
            "account": self.config.google_drive.account,
            "root_folder_id": self.config.google_drive.root_folder_id,
            "backend": self.backend.name,
            "folder_ids": folder_ids,
            "synced_files": [r.model_dump() for r in records],
        }
        manifest_path.write_text(json.dumps(manifest_payload, indent=2, ensure_ascii=False), encoding="utf-8")

        try:
            meta, action = self.backend.upload_or_update(manifest_path, folder_ids["admin"])
            records.append(
                DriveSyncRecord(
                    local_path=str(manifest_path),
                    drive_folder_key="admin",
                    drive_folder_path=self.config.google_drive.folders.admin,
                    drive_file_id=meta.file_id,
                    drive_web_url=meta.web_url,
                    action=action,  # type: ignore[arg-type]
                )
            )
        except Exception as exc:
            records.append(
                DriveSyncRecord(
                    local_path=str(manifest_path),
                    drive_folder_key="admin",
                    drive_folder_path=self.config.google_drive.folders.admin,
                    action="failed",
                    error=str(exc),
                )
            )

        return ArchivistOutput(
            root_folder_id=self.config.google_drive.root_folder_id,
            backend=self.backend.name,
            folder_ids=folder_ids,
            records=records,
            manifest_path=str(manifest_path),
        )

    def _resolve_folder_id(self, folder_key: str, folder_ids: Dict[str, str]) -> str:
        if folder_key in folder_ids:
            return folder_ids[folder_key]
        parts = folder_key.split("/")
        if parts[0] not in folder_ids:
            raise KeyError(f"Unknown root folder key: {parts[0]}")
        curr_id = folder_ids[parts[0]]
        curr_key = parts[0]
        for sub in parts[1:]:
            curr_key = f"{curr_key}/{sub}"
            if curr_key not in folder_ids:
                folder_ids[curr_key] = self.backend.ensure_folder(sub, curr_id)
            curr_id = folder_ids[curr_key]
        return curr_id

    def _human_folder_path(self, folder_key: str) -> str:
        fcfg = self.config.google_drive.folders
        mapping = {
            "admin": fcfg.admin,
            "planning_seo": fcfg.planning_seo,
            "scripts_content": fcfg.scripts_content,
            "media_output": fcfg.media_output,
            "affiliate_monetization": fcfg.affiliate_monetization,
            "analytics": fcfg.analytics,
        }
        parts = folder_key.split("/")
        parts[0] = mapping.get(parts[0], parts[0])
        return "/".join(parts)

    def summarize_result(self, result: ArchivistOutput) -> str:
        ok = sum(1 for r in result.records if r.action in ("uploaded", "updated", "skipped_local_only"))
        fail = sum(1 for r in result.records if r.action == "failed")
        return f"Drive sync via {result.backend}: {ok} succeeded, {fail} failed across {len(result.folder_ids)} folders."
