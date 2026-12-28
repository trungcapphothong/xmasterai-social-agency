"""Google Drive backend factory."""

from __future__ import annotations

from xmasterai_agency.drive.base import DriveBackend, LocalOnlyBackend
from xmasterai_agency.drive.gas_webapp_backend import GASWebAppDriveBackend
from xmasterai_agency.drive.gdrive_cli_backend import GDriveCLIBackend
from xmasterai_agency.drive.google_api_backend import GoogleAPIDriveBackend


def create_drive_backend(backend_name: str) -> DriveBackend:
    name = backend_name.lower().strip()
    if name == "gdrive_cli":
        return GDriveCLIBackend()
    if name == "google_api":
        return GoogleAPIDriveBackend()
    if name == "gas_webapp":
        return GASWebAppDriveBackend()
    if name == "local_only":
        return LocalOnlyBackend()
    raise ValueError(f"Unknown Drive backend: {backend_name!r}. Choose gdrive_cli | google_api | gas_webapp | local_only.")


__all__ = [
    "DriveBackend",
    "LocalOnlyBackend",
    "GDriveCLIBackend",
    "GoogleAPIDriveBackend",
    "GASWebAppDriveBackend",
    "create_drive_backend",
]
