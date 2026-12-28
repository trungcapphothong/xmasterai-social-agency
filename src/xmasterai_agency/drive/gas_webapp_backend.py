"""Google Apps Script Web App HTTPS backend (zero GCP billing, native trungcapphothong@gmail.com auth)."""

from __future__ import annotations

import base64
import json
import mimetypes
import os
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from xmasterai_agency.drive.base import DriveBackend, DriveFileMeta


class GASWebAppDriveBackend(DriveBackend):
    """Sends authenticated JSON payloads to DriveAgencyBridge.gs deployed under trungcapphothong@gmail.com."""

    name = "gas_webapp"

    def __init__(self, webapp_url: Optional[str] = None, shared_secret: Optional[str] = None) -> None:
        self.webapp_url = (webapp_url or os.getenv("GAS_WEBAPP_URL", "")).strip()
        self.shared_secret = (shared_secret or os.getenv("GAS_SHARED_SECRET", "")).strip()

    def _post(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        if not self.webapp_url:
            raise RuntimeError("Thiếu GAS_WEBAPP_URL. Hãy triển khai scripts/google_apps_script/DriveAgencyBridge.gs.")
        body = dict(payload)
        body["secret"] = self.shared_secret
        req = urllib.request.Request(
            self.webapp_url,
            data=json.dumps(body).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=120) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        if not data.get("ok"):
            raise RuntimeError(f"GAS WebApp error: {data.get('error', 'unknown')}")
        return data

    def list_children(self, parent_id: str) -> List[DriveFileMeta]:
        res = self._post({"action": "list_children", "parent_id": parent_id})
        return [
            DriveFileMeta(
                file_id=it["id"],
                name=it["name"],
                mime_type=it.get("mimeType", ""),
                web_url=it.get("url", ""),
            )
            for it in res.get("items", [])
        ]

    def ensure_folder(self, name: str, parent_id: str) -> str:
        res = self._post({"action": "ensure_folder", "parent_id": parent_id, "name": name})
        return res["folder_id"]

    def upload_or_update(self, local_path: Path, parent_id: str) -> Tuple[DriveFileMeta, str]:
        mime_type, _ = mimetypes.guess_type(str(local_path))
        encoded = base64.b64encode(local_path.read_bytes()).decode("ascii")
        res = self._post({
            "action": "upload_or_update",
            "parent_id": parent_id,
            "filename": local_path.name,
            "mime_type": mime_type or "application/octet-stream",
            "content_base64": encoded,
        })
        meta = DriveFileMeta(
            file_id=res["file_id"],
            name=local_path.name,
            mime_type=mime_type or "",
            web_url=res.get("url", f"https://drive.google.com/file/d/{res['file_id']}/view"),
        )
        return meta, res.get("mode", "uploaded")
