"""Google Drive backend abstractions and factory."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional


@dataclass
class DriveFileMeta:
    file_id: str
    name: str
    mime_type: str = ""
    web_url: str = ""


class DriveBackend(ABC):
    """Unified interface for Google Drive operations across CLI, Official API, and GAS Web App."""

    name: str = "base"

    @abstractmethod
    def list_children(self, parent_id: str) -> List[DriveFileMeta]:
        """List files and folders directly inside parent_id."""

    @abstractmethod
    def ensure_folder(self, name: str, parent_id: str) -> str:
        """Return existing folder ID by exact name inside parent_id, or create it."""

    @abstractmethod
    def upload_or_update(self, local_path: Path, parent_id: str) -> tuple[DriveFileMeta, str]:
        """Upload file to parent_id, or update in-place if a file with same name exists.

        Returns (DriveFileMeta, action) where action is 'uploaded' or 'updated'.
        """


class LocalOnlyBackend(DriveBackend):
    """Dry-run / offline local backend for testing without touching Google Drive."""

    name = "local_only"

    def __init__(self) -> None:
        self._folders: Dict[tuple[str, str], str] = {}

    def list_children(self, parent_id: str) -> List[DriveFileMeta]:
        return []

    def ensure_folder(self, name: str, parent_id: str) -> str:
        key = (parent_id, name)
        if key not in self._folders:
            self._folders[key] = f"local-folder-{len(self._folders) + 1:02d}-{name}"
        return self._folders[key]

    def upload_or_update(self, local_path: Path, parent_id: str) -> tuple[DriveFileMeta, str]:
        meta = DriveFileMeta(
            file_id=f"local-file-{local_path.name}",
            name=local_path.name,
            web_url=f"file://{local_path.resolve()}",
        )
        return meta, "skipped_local_only"
