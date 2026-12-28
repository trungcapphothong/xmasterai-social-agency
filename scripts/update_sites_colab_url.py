#!/usr/bin/env python3
"""
XMasterAI TMĐ — Tự động đồng bộ nút "Mở Colab Gradio" và "Về Home" trên tất cả trang Google Sites
(sites/home_google_sites.html, sites/agents_google_sites.html, sites/benchmark_google_sites.html)
từ tệp `.ipynb` mới nhất trong `00_Quan_Tri_He_Thong` (Drive Root ID: 1SajCK4H8xuqR4nNwoEdSXtvRzrRDuu0g).

Thứ tự ưu tiên nguồn dữ liệu (không tự bịa fileId):
1. Báo cáo đồng bộ cục bộ (`outputs/notebook_sync_report.json` hoặc `output/05_Thong_Ke_Va_Phan_Tich/notebook_sync_report.json`).
2. Truy vấn trực tiếp `gdrive` CLI vào thư mục `00_Quan_Tri_He_Thong`.
3. Gọi `doGet` của `APPS_SCRIPT_WEBHOOK_URL` (`?action=latest_notebook`).
4. Gọi Google Drive API v3 (`supportsAllDrives=True`, `includeItemsFromAllDrives=True`).

Cách dùng:
    python3 scripts/update_sites_colab_url.py
    python3 scripts/update_sites_colab_url.py --refresh-drive
    python3 scripts/update_sites_colab_url.py --home-url "https://sites.google.com/view/<ten-site>/home"
"""

from __future__ import annotations

import argparse
import html.parser
import json
import os
import re
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

import requests

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_REPORT_PATH = PROJECT_ROOT / "outputs" / "notebook_sync_report.json"
ALT_REPORT_PATH = PROJECT_ROOT / "output" / "05_Thong_Ke_Va_Phan_Tich" / "notebook_sync_report.json"
DEFAULT_HTML_FILES = [
    PROJECT_ROOT / "sites" / "home_google_sites.html",
    PROJECT_ROOT / "sites" / "agents_google_sites.html",
    PROJECT_ROOT / "sites" / "benchmark_google_sites.html",
    PROJECT_ROOT / "sites" / "drive_webhook_google_sites.html",
]

DEFAULT_DRIVE_ROOT_ID = "1SajCK4H8xuqR4nNwoEdSXtvRzrRDuu0g"
DEFAULT_ADMIN_FOLDER_NAME = "00_Quan_Tri_He_Thong"
DEFAULT_ADMIN_FOLDER_ID = "1O0hCQXnktR5rIYsfZC7GIsiBQIeggnRk"
LOG_SHEET_TAB = "Notebook_Sync_Log"


def normalize_colab_url(file_id: str) -> str:
    clean_id = file_id.strip()
    if not clean_id or not re.fullmatch(r"[A-Za-z0-9_-]{15,}", clean_id):
        raise ValueError(f"fileId không hợp lệ: {file_id!r}")
    return f"https://colab.research.google.com/drive/{clean_id}?usp=sharing"


def _resolve_from_local_report(report_path: Path) -> Optional[Dict[str, Any]]:
    for path in (report_path, ALT_REPORT_PATH):
        if not path.is_file():
            continue
        data = json.loads(path.read_text(encoding="utf-8"))
        fid = str(data.get("fileId") or "").strip()
        if fid and re.fullmatch(r"[A-Za-z0-9_-]{15,}", fid):
            return {
                "source": f"local_report:{path.relative_to(PROJECT_ROOT)}",
                "fileId": fid,
                "fileName": data.get("fileName", ""),
                "webViewLink": data.get("webViewLink", f"https://colab.research.google.com/drive/{fid}"),
                "colabUrl": normalize_colab_url(fid),
                "modifiedTime": data.get("modifiedTime") or data.get("syncedAt") or datetime.now(timezone.utc).isoformat(),
                "logSheetTab": data.get("logSheetTab", LOG_SHEET_TAB),
            }
    return None


def _resolve_from_gdrive_cli(admin_folder_id: str) -> Optional[Dict[str, Any]]:
    if not shutil.which("gdrive"):
        return None
    try:
        proc = subprocess.run(
            ["gdrive", "readonly", "ls", admin_folder_id, "--json"],
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )
        if proc.returncode != 0 or not proc.stdout.strip():
            return None
        items = json.loads(proc.stdout)
        notebooks = [
            it for it in items
            if str(it.get("name", "")).lower().endswith(".ipynb")
            or "colaboratory" in str(it.get("mimeType", "")).lower()
        ]
        if not notebooks:
            return None
        notebooks.sort(key=lambda x: str(x.get("modifiedTime", "")), reverse=True)
        latest = notebooks[0]
        fid = latest["id"]
        return {
            "source": "gdrive_cli:00_Quan_Tri_He_Thong",
            "fileId": fid,
            "fileName": latest.get("name", ""),
            "webViewLink": f"https://colab.research.google.com/drive/{fid}",
            "colabUrl": normalize_colab_url(fid),
            "modifiedTime": latest.get("modifiedTime", datetime.now(timezone.utc).isoformat()),
            "logSheetTab": LOG_SHEET_TAB,
        }
    except Exception:
        return None


def _resolve_from_apps_script(webhook_url: str, root_folder_id: str) -> Optional[Dict[str, Any]]:
    if not webhook_url:
        return None
    try:
        sep = "&" if "?" in webhook_url else "?"
        url = f"{webhook_url}{sep}action=latest_notebook&folder={DEFAULT_ADMIN_FOLDER_NAME}&folderId={root_folder_id}"
        resp = requests.get(url, timeout=25)
        resp.raise_for_status()
        data = resp.json()
        nb = data.get("latest") or data.get("latestNotebook") or data
        if not isinstance(nb, dict):
            return None
        fid = str(nb.get("fileId") or nb.get("id") or "").strip()
        if not fid:
            return None
        return {
            "source": "apps_script_doGet",
            "fileId": fid,
            "fileName": nb.get("fileName") or nb.get("name") or "",
            "webViewLink": nb.get("webViewLink") or nb.get("url") or f"https://colab.research.google.com/drive/{fid}",
            "colabUrl": normalize_colab_url(fid),
            "modifiedTime": nb.get("modifiedTime") or nb.get("timestamp") or datetime.now(timezone.utc).isoformat(),
            "logSheetTab": LOG_SHEET_TAB,
        }
    except Exception:
        return None


def _resolve_from_drive_api_v3(root_folder_id: str) -> Optional[Dict[str, Any]]:
    try:
        sys.path.insert(0, str(PROJECT_ROOT))
        from agents.pipeline import build_drive_v3_service

        svc = build_drive_v3_service()
        if svc is None:
            return None
        q_folder = (
            f"'{root_folder_id}' in parents and name = '{DEFAULT_ADMIN_FOLDER_NAME}' "
            "and mimeType = 'application/vnd.google-apps.folder' and trashed = false"
        )
        folders = svc.files().list(
            q=q_folder,
            fields="files(id, name)",
            supportsAllDrives=True,
            includeItemsFromAllDrives=True,
        ).execute().get("files", [])
        if not folders:
            return None
        admin_id = folders[0]["id"]
        q_nb = f"'{admin_id}' in parents and name contains '.ipynb' and trashed = false"
        files = svc.files().list(
            q=q_nb,
            orderBy="modifiedTime desc",
            pageSize=5,
            fields="files(id, name, webViewLink, modifiedTime, mimeType)",
            supportsAllDrives=True,
            includeItemsFromAllDrives=True,
        ).execute().get("files", [])
        if not files:
            return None
        latest = files[0]
        fid = latest["id"]
        return {
            "source": "drive_api_v3",
            "fileId": fid,
            "fileName": latest.get("name", ""),
            "webViewLink": latest.get("webViewLink", f"https://colab.research.google.com/drive/{fid}"),
            "colabUrl": normalize_colab_url(fid),
            "modifiedTime": latest.get("modifiedTime", datetime.now(timezone.utc).isoformat()),
            "logSheetTab": LOG_SHEET_TAB,
        }
    except Exception:
        return None


def resolve_latest_notebook(
    report_path: Path = DEFAULT_REPORT_PATH,
    refresh_drive: bool = False,
) -> Optional[Dict[str, Any]]:
    root_id = os.environ.get("DRIVE_ROOT_FOLDER_ID", DEFAULT_DRIVE_ROOT_ID).strip()
    admin_id = os.environ.get("DRIVE_ADMIN_FOLDER_ID", DEFAULT_ADMIN_FOLDER_ID).strip()
    gas_url = os.environ.get("APPS_SCRIPT_WEBHOOK_URL", "").strip()

    if not refresh_drive:
        local = _resolve_from_local_report(report_path)
        if local:
            return local

    for resolver in (
        lambda: _resolve_from_gdrive_cli(admin_id),
        lambda: _resolve_from_apps_script(gas_url, root_id),
        lambda: _resolve_from_drive_api_v3(root_id),
    ):
        found = resolver()
        if found:
            return found

    return _resolve_from_local_report(report_path)


class _StrictHTMLValidator(html.parser.HTMLParser):
    VOID_TAGS = {"meta", "link", "br", "hr", "img", "input", "source", "area", "base", "col", "embed", "param", "track", "wbr"}

    def __init__(self) -> None:
        super().__init__()
        self.stack: List[str] = []
        self.errors: List[str] = []
        self.colab_href: Optional[str] = None
        self.colab_target: Optional[str] = None
        self.colab_rel: Optional[str] = None
        self.blank_links_missing_noopener: List[str] = []

    def handle_starttag(self, tag: str, attrs: List[tuple[str, Optional[str]]]) -> None:
        if tag not in self.VOID_TAGS:
            self.stack.append(tag)
        attr_map = dict(attrs)
        if tag == "a":
            if attr_map.get("target") == "_blank" and "noopener" not in (attr_map.get("rel") or ""):
                self.blank_links_missing_noopener.append(attr_map.get("href") or "(no href)")
            if attr_map.get("id") == "btn-open-colab-gradio":
                self.colab_href = attr_map.get("href")
                self.colab_target = attr_map.get("target")
                self.colab_rel = attr_map.get("rel")

    def handle_endtag(self, tag: str) -> None:
        if tag in self.VOID_TAGS:
            return
        if not self.stack or self.stack[-1] != tag:
            self.errors.append(
                f"Thẻ đóng </{tag}> không khớp với thẻ mở hiện tại ({self.stack[-1] if self.stack else 'empty'})."
            )
        else:
            self.stack.pop()


def validate_html_file(html_path: Path, expected_colab_url: str) -> None:
    content = html_path.read_text(encoding="utf-8")
    for pattern in (r"AIza[0-9A-Za-z_-]{35}", r"sk-[A-Za-z0-9]{20,}", r"credentials\.json", r"AGENCY_API_TOKEN"):
        if re.search(pattern, content):
            raise RuntimeError(f"Phát hiện chuỗi nhạy cảm ({pattern}) trong {html_path}!")

    parser = _StrictHTMLValidator()
    parser.feed(content)
    parser.close()
    if parser.errors or parser.stack:
        raise RuntimeError(f"HTML không hợp lệ tại {html_path.name}: errors={parser.errors}, unclosed={parser.stack}")
    if parser.blank_links_missing_noopener:
        raise RuntimeError(f"{html_path.name} có thẻ <a target='_blank'> thiếu rel='noopener': {parser.blank_links_missing_noopener}")
    if parser.colab_href != expected_colab_url:
        raise RuntimeError(f"href nút Mở Colab Gradio trong {html_path.name} ({parser.colab_href}) không khớp {expected_colab_url}")
    if parser.colab_target != "_blank" or "noopener" not in (parser.colab_rel or ""):
        raise RuntimeError(f"Nút Mở Colab Gradio trong {html_path.name} phải giữ target='_blank' và rel='noopener'")


def update_site_html(html_path: Path, info: Dict[str, Any], home_url: Optional[str] = None) -> str:
    content = html_path.read_text(encoding="utf-8")
    colab_url = info["colabUrl"]
    file_id = info["fileId"]
    mod_time = info["modifiedTime"]
    log_tab = info.get("logSheetTab", LOG_SHEET_TAB)

    # 1. Cập nhật href nút Mở Colab Gradio
    def _replace_colab_block(match: re.Match[str]) -> str:
        return re.sub(r'href="[^"]*"', f'href="{colab_url}"', match.group(0), count=1)

    updated, count_btn = re.subn(
        r"<!-- COLAB_GRADIO_BTN_START -->.*?<!-- COLAB_GRADIO_BTN_END -->",
        _replace_colab_block,
        content,
        flags=re.DOTALL,
    )
    if count_btn == 0:
        raise RuntimeError(f"Không tìm thấy dấu mốc COLAB_GRADIO_BTN_START trong {html_path}")

    # 2. Tùy chọn cập nhật HOME_SITE_URL trên trang Agents & Benchmark
    if home_url:
        clean_home = home_url.strip()
        updated = re.sub(
            r"(<!-- HOME_SITE_URL_START.*?-->.*?href=\")[^\"]*(\"[^>]*>.*?<!-- HOME_SITE_URL_END -->)",
            rf"\g<1>{clean_home}\g<2>",
            updated,
            flags=re.DOTALL,
        )
        updated = re.sub(
            r"(const HOME_SITE_URL = ')[^']*(';)",
            rf"\g<1>{clean_home}\g<2>",
            updated,
        )

    # 3. Cập nhật fileId, trạng thái đối chiếu Notebook_Sync_Log & thời gian cập nhật
    updated = re.sub(r'(<code id="colab-file-id">)[^<]*(</code>)', rf"\g<1>{file_id}\g<2>", updated, count=1)
    updated = re.sub(r'(<code id="colab-sync-time">)[^<]*(</code>)', rf"\g<1>{mod_time}\g<2>", updated, count=1)
    updated = re.sub(
        r'(<span id="colab-sync-status"[^>]*>)[^<]*(</span>)',
        rf"\g<1>{log_tab}: SYNCED\g<2>",
        updated,
        count=1,
    )

    html_path.write_text(updated, encoding="utf-8")
    validate_html_file(html_path, colab_url)
    return updated


def main() -> int:
    parser = argparse.ArgumentParser(description="Đồng bộ nút Mở Colab Gradio & Về Home trên các trang Google Sites")
    parser.add_argument("--report", type=Path, default=DEFAULT_REPORT_PATH, help="Đường dẫn notebook_sync_report.json")
    parser.add_argument(
        "--html",
        type=Path,
        nargs="+",
        default=DEFAULT_HTML_FILES,
        help="Danh sách tệp HTML Google Sites cần cập nhật & kiểm chứng",
    )
    parser.add_argument("--home-url", type=str, default=None, help="URL trang Home Google Sites chính thức để gắn vào nút Về Home")
    parser.add_argument("--refresh-drive", action="store_true", help="Ưu tiên truy vấn trực tiếp Google Drive / Apps Script")
    args = parser.parse_args()

    info = resolve_latest_notebook(report_path=args.report, refresh_drive=args.refresh_drive)
    if not info:
        print("[BLOCKED/SKIPPED] Không truy xuất được fileId .ipynb từ báo cáo cục bộ, Drive API hay Apps Script. Giữ nguyên HTML dự phòng.")
        return 2

    updated_files: List[str] = []
    for html_path in args.html:
        if not html_path.is_file():
            raise FileNotFoundError(f"Không tìm thấy tệp HTML: {html_path}")
        update_site_html(html_path, info, home_url=args.home_url)
        updated_files.append(str(html_path.relative_to(PROJECT_ROOT)))

    if not info["source"].startswith("local_report:"):
        args.report.parent.mkdir(parents=True, exist_ok=True)
        existing = json.loads(args.report.read_text(encoding="utf-8")) if args.report.exists() else {}
        existing.update({
            "status": "SYNCED",
            "account": "trungcapphothong@gmail.com",
            "driveRootFolderId": os.environ.get("DRIVE_ROOT_FOLDER_ID", DEFAULT_DRIVE_ROOT_ID),
            "sourceFolder": DEFAULT_ADMIN_FOLDER_NAME,
            "logSheetTab": LOG_SHEET_TAB,
            "fileId": info["fileId"],
            "fileName": info["fileName"],
            "webViewLink": info["webViewLink"],
            "colabUrl": info["colabUrl"],
            "modifiedTime": info["modifiedTime"],
            "syncedAt": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        })
        args.report.write_text(json.dumps(existing, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    print(f"[PASS] Đã đồng bộ & kiểm định {len(updated_files)} trang Google Sites từ nguồn {info['source']}:")
    for rel in updated_files:
        print(f"  - {rel}")
    print(f"  - fileId     : {info['fileId']}")
    print(f"  - colabUrl   : {info['colabUrl']}")
    if args.home_url:
        print(f"  - HOME_URL   : {args.home_url}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
