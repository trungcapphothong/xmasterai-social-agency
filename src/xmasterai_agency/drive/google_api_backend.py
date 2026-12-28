"""Google Drive API v3 backend (OAuth2 Desktop Flow & Service Account) for local/server deployments."""

from __future__ import annotations

import mimetypes
import os
from pathlib import Path
from typing import List, Optional, Tuple

from xmasterai_agency.drive.base import DriveBackend, DriveFileMeta

SCOPES = ["https://www.googleapis.com/auth/drive"]


class GoogleAPIDriveBackend(DriveBackend):
    """Connects directly to Google Drive API v3 for trungcapphothong@gmail.com.

    Supports:
    - OAuth2 Desktop flow (GOOGLE_OAUTH_CLIENT_SECRETS + GOOGLE_OAUTH_TOKEN_FILE)
    - Service Account JSON (GOOGLE_SERVICE_ACCOUNT_FILE; share root folder with service account email)
    """

    name = "google_api"

    def __init__(
        self,
        client_secrets_file: Optional[str] = None,
        token_file: Optional[str] = None,
        service_account_file: Optional[str] = None,
    ) -> None:
        self.client_secrets_file = client_secrets_file or os.getenv("GOOGLE_OAUTH_CLIENT_SECRETS", "./secrets/client_secret.json")
        self.token_file = token_file or os.getenv("GOOGLE_OAUTH_TOKEN_FILE", "./secrets/token.json")
        self.service_account_file = service_account_file or os.getenv("GOOGLE_SERVICE_ACCOUNT_FILE", "")
        self._service = None

    def _get_service(self):
        if self._service is not None:
            return self._service

        try:
            from google.auth.transport.requests import Request  # type: ignore
            from google.oauth2 import service_account  # type: ignore
            from google.oauth2.credentials import Credentials  # type: ignore
            from google_auth_oauthlib.flow import InstalledAppFlow  # type: ignore
            from googleapiclient.discovery import build  # type: ignore
        except ImportError as exc:
            raise RuntimeError(
                "Chưa cài thư viện Google API. Hãy chạy: pip install google-api-python-client google-auth google-auth-oauthlib"
            ) from exc

        creds = None
        if self.service_account_file and Path(self.service_account_file).exists():
            creds = service_account.Credentials.from_service_account_file(self.service_account_file, scopes=SCOPES)
        else:
            token_path = Path(self.token_file)
            if token_path.exists():
                creds = Credentials.from_authorized_user_file(str(token_path), SCOPES)
            if not creds or not creds.valid:
                if creds and creds.expired and creds.refresh_token:
                    creds.refresh(Request())
                else:
                    if not Path(self.client_secrets_file).exists():
                        raise FileNotFoundError(
                            f"Không tìm thấy {self.client_secrets_file}. Tải OAuth Desktop JSON từ Google Cloud Console."
                        )
                    flow = InstalledAppFlow.from_client_secrets_file(self.client_secrets_file, SCOPES)
                    creds = flow.run_local_server(port=0)
                token_path.parent.mkdir(parents=True, exist_ok=True)
                token_path.write_text(creds.to_json(), encoding="utf-8")

        self._service = build("drive", "v3", credentials=creds, cache_discovery=False)
        return self._service

    def list_children(self, parent_id: str) -> List[DriveFileMeta]:
        svc = self._get_service()
        query = f"'{parent_id}' in parents and trashed = false"
        resp = svc.files().list(
            q=query,
            fields="files(id, name, mimeType, webViewLink)",
            pageSize=200,
        ).execute()
        return [
            DriveFileMeta(
                file_id=f["id"],
                name=f["name"],
                mime_type=f.get("mimeType", ""),
                web_url=f.get("webViewLink", f"https://drive.google.com/file/d/{f['id']}/view"),
            )
            for f in resp.get("files", [])
        ]

    def ensure_folder(self, name: str, parent_id: str) -> str:
        for child in self.list_children(parent_id):
            if child.name == name and child.mime_type == "application/vnd.google-apps.folder":
                return child.file_id
        svc = self._get_service()
        body = {
            "name": name,
            "mimeType": "application/vnd.google-apps.folder",
            "parents": [parent_id],
        }
        created = svc.files().create(body=body, fields="id").execute()
        return created["id"]

    def upload_or_update(self, local_path: Path, parent_id: str) -> Tuple[DriveFileMeta, str]:
        from googleapiclient.http import MediaFileUpload  # type: ignore

        svc = self._get_service()
        mime_type, _ = mimetypes.guess_type(str(local_path))
        media = MediaFileUpload(str(local_path), mimetype=mime_type or "application/octet-stream", resumable=True)

        existing = next(
            (c for c in self.list_children(parent_id) if c.name == local_path.name and "folder" not in c.mime_type),
            None,
        )
        if existing:
            updated = svc.files().update(
                fileId=existing.file_id,
                media_body=media,
                fields="id, name, mimeType, webViewLink",
            ).execute()
            return (
                DriveFileMeta(
                    file_id=updated["id"],
                    name=updated["name"],
                    mime_type=updated.get("mimeType", ""),
                    web_url=updated.get("webViewLink", f"https://drive.google.com/file/d/{updated['id']}/view"),
                ),
                "updated",
            )

        body = {"name": local_path.name, "parents": [parent_id]}
        created = svc.files().create(
            body=body,
            media_body=media,
            fields="id, name, mimeType, webViewLink",
        ).execute()
        return (
            DriveFileMeta(
                file_id=created["id"],
                name=created["name"],
                mime_type=created.get("mimeType", ""),
                web_url=created.get("webViewLink", f"https://drive.google.com/file/d/{created['id']}/view"),
            ),
            "uploaded",
        )
