"""Google Drive backend using the pre-authenticated Antigravity `gdrive` CLI."""

from __future__ import annotations

import json
import re
import subprocess
import time
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from xmasterai_agency.drive.base import DriveBackend, DriveFileMeta


class GDriveCLIBackend(DriveBackend):
    """Uses `gdrive readonly` and `gdrive mutate` commands with caching & exponential backoff retry."""

    name = "gdrive_cli"

    def __init__(self, max_retries: int = 5, base_backoff_seconds: float = 3.0) -> None:
        self.max_retries = max_retries
        self.base_backoff_seconds = base_backoff_seconds
        self._children_cache: Dict[str, List[DriveFileMeta]] = {}

    def _run(self, args: List[str], timeout: int = 120) -> str:
        cmd = ["gdrive", *args]
        last_err = ""
        for attempt in range(self.max_retries + 1):
            proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, check=False)
            if proc.returncode == 0:
                return proc.stdout.strip()
            last_err = proc.stderr.strip() or proc.stdout.strip()
            retryable = any(
                token in last_err
                for token in ("rateLimitExceeded", "RATE_LIMIT_EXCEEDED", "userRateLimitExceeded", "Error 429", "Error 503")
            )
            if retryable and attempt < self.max_retries:
                sleep_s = self.base_backoff_seconds * (2 ** attempt)
                time.sleep(min(sleep_s, 30.0))
                continue
            break
        raise RuntimeError(f"gdrive command failed ({' '.join(cmd)}): {last_err}")

    def _extract_id(self, raw: str) -> Optional[str]:
        try:
            data = json.loads(raw)
            if isinstance(data, dict):
                return data.get("id") or data.get("fileId") or data.get("file_id")
            if isinstance(data, list) and data and isinstance(data[0], dict):
                return data[0].get("id")
        except Exception:
            pass
        m = re.search(r"(?:ID:\s*|id[\"']?\s*[:=]\s*[\"']?|\()([a-zA-Z0-9_-]{15,})", raw)
        return m.group(1) if m else None

    def list_children(self, parent_id: str, force_refresh: bool = False) -> List[DriveFileMeta]:
        if not force_refresh and parent_id in self._children_cache:
            return self._children_cache[parent_id]

        out = self._run(["readonly", "ls", parent_id, "--json"])
        if not out:
            self._children_cache[parent_id] = []
            return []
        data = json.loads(out)
        items = data if isinstance(data, list) else data.get("files", data.get("items", []))
        result: List[DriveFileMeta] = []
        for it in items:
            fid = it.get("id", "")
            if not fid:
                continue
            result.append(
                DriveFileMeta(
                    file_id=fid,
                    name=it.get("name", ""),
                    mime_type=it.get("mimeType", it.get("mime_type", it.get("type", ""))),
                    web_url=it.get("webViewLink", f"https://drive.google.com/file/d/{fid}/view"),
                )
            )
        self._children_cache[parent_id] = result
        return result

    def ensure_folder(self, name: str, parent_id: str) -> str:
        children = self.list_children(parent_id)
        for child in children:
            if child.name == name and "folder" in child.mime_type.lower():
                return child.file_id

        out = self._run(["mutate", "mkdir", name, "--parent", parent_id])
        fid = self._extract_id(out)
        if not fid:
            for child in self.list_children(parent_id, force_refresh=True):
                if child.name == name and "folder" in child.mime_type.lower():
                    return child.file_id
            raise RuntimeError(f"Unable to confirm folder ID after mkdir '{name}' under '{parent_id}'. Output: {out}")

        self._children_cache.setdefault(parent_id, []).append(
            DriveFileMeta(
                file_id=fid,
                name=name,
                mime_type="application/vnd.google-apps.folder",
                web_url=f"https://drive.google.com/drive/folders/{fid}",
            )
        )
        # Newly created folder starts empty
        self._children_cache[fid] = []
        return fid

    def upload_or_update(self, local_path: Path, parent_id: str) -> Tuple[DriveFileMeta, str]:
        existing: Optional[DriveFileMeta] = None
        for child in self.list_children(parent_id):
            if child.name == local_path.name and "folder" not in child.mime_type.lower():
                existing = child
                break

        if existing:
            self._run(["mutate", "update", existing.file_id, str(local_path)])
            meta = DriveFileMeta(
                file_id=existing.file_id,
                name=local_path.name,
                mime_type=existing.mime_type,
                web_url=f"https://drive.google.com/file/d/{existing.file_id}/view",
            )
            return meta, "updated"

        out = self._run(["mutate", "upload", str(local_path), "--parent", parent_id])
        fid = self._extract_id(out)
        if not fid:
            for child in self.list_children(parent_id, force_refresh=True):
                if child.name == local_path.name:
                    fid = child.file_id
                    break
        if not fid:
            raise RuntimeError(f"Upload succeeded but could not resolve file ID for {local_path.name}: {out}")
        meta = DriveFileMeta(
            file_id=fid,
            name=local_path.name,
            web_url=f"https://drive.google.com/file/d/{fid}/view",
        )
        self._children_cache.setdefault(parent_id, []).append(meta)
        return meta, "uploaded"
