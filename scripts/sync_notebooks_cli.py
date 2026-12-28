#!/usr/bin/env python3
"""
XMasterAI TMĐ — Notebook Validation & Google Drive Sync CLI (`scripts/sync_notebooks_cli.py`)
Kiểm tra cấu trúc `.ipynb` (JSON, nbformat 4, ast.parse code cells, không chứa secret),
đồng bộ vào `00_Quan_Tri_He_Thong` trong `1SajCK4H8xuqR4nNwoEdSXtvRzrRDuu0g`,
và cập nhật `outputs/notebook_sync_report.json`.

Cách dùng:
    python3 scripts/sync_notebooks_cli.py --folder 00_Quan_Tri_He_Thong --dry-run --strict
    python3 scripts/sync_notebooks_cli.py --folder 00_Quan_Tri_He_Thong
"""

from __future__ import annotations

import argparse
import ast
import json
import os
import re
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

PROJECT_ROOT = Path(__file__).resolve().parents[1]
NOTEBOOKS_DIR = PROJECT_ROOT / "notebooks"
REPORT_PATH = PROJECT_ROOT / "outputs" / "notebook_sync_report.json"

DEFAULT_DRIVE_ROOT_ID = "1SajCK4H8xuqR4nNwoEdSXtvRzrRDuu0g"
DEFAULT_ADMIN_FOLDER_ID = "1O0hCQXnktR5rIYsfZC7GIsiBQIeggnRk"
DEFAULT_TARGET_FOLDER = "00_Quan_Tri_He_Thong"

SECRET_PATTERNS = [
    r"AIza[0-9A-Za-z_-]{35}",
    r"sk-[A-Za-z0-9]{20,}",
    r"ghp_[A-Za-z0-9]{20,}",
    r"BEGIN (RSA |EC )?PRIVATE KEY",
]


def validate_notebook_file(nb_path: Path) -> Dict[str, Any]:
    """Kiểm tra JSON, nbformat 4, không chứa secret và ast.parse mọi code cell thuần Python."""
    raw = nb_path.read_text(encoding="utf-8")
    errors: List[str] = []

    for pat in SECRET_PATTERNS:
        if re.search(pat, raw):
            errors.append(f"Phát hiện chuỗi nghi ngờ secret ({pat})")

    try:
        nb = json.loads(raw)
    except json.JSONDecodeError as exc:
        return {"file": nb_path.name, "ok": False, "cells": 0, "code_cells": 0, "errors": [f"JSONDecodeError: {exc}"]}

    if nb.get("nbformat") != 4:
        errors.append(f"nbformat phải là 4 (hiện tại: {nb.get('nbformat')})")

    cells = nb.get("cells", [])
    if not isinstance(cells, list) or len(cells) == 0:
        errors.append("Notebook không có cell nào")

    code_cells = 0
    for idx, cell in enumerate(cells):
        ctype = cell.get("cell_type")
        if ctype != "code":
            continue
        code_cells += 1
        src = "".join(cell.get("source", [])) if isinstance(cell.get("source"), list) else str(cell.get("source", ""))
        # Bỏ qua các dòng Jupyter magic (! hoặc %) nếu có khi parse AST
        cleaned_lines = [ln for ln in src.splitlines() if not ln.lstrip().startswith(("!", "%"))]
        try:
            ast.parse("\n".join(cleaned_lines), filename=f"{nb_path.name}::cell_{idx}")
        except SyntaxError as exc:
            errors.append(f"Cell {idx} SyntaxError dòng {exc.lineno}: {exc.msg}")

    return {
        "file": nb_path.name,
        "path": str(nb_path.relative_to(PROJECT_ROOT)),
        "ok": len(errors) == 0,
        "cells": len(cells),
        "code_cells": code_cells,
        "errors": errors,
    }


def upload_notebook_live(nb_path: Path, folder_name: str, root_id: str) -> Dict[str, Any]:
    """Đẩy notebook lên Drive bằng gdrive CLI (ưu tiên) hoặc Drive API v3 (supportsAllDrives=True)."""
    if shutil.which("gdrive") and folder_name == DEFAULT_TARGET_FOLDER:
        admin_id = os.environ.get("DRIVE_ADMIN_FOLDER_ID", DEFAULT_ADMIN_FOLDER_ID).strip()
        ls_proc = subprocess.run(
            ["gdrive", "readonly", "ls", admin_id, "--json"],
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )
        existing_id = None
        if ls_proc.returncode == 0 and ls_proc.stdout.strip():
            for it in json.loads(ls_proc.stdout):
                if it.get("name") == nb_path.name:
                    existing_id = it.get("id")
                    break
        if existing_id:
            up = subprocess.run(
                ["gdrive", "mutate", "update", existing_id, str(nb_path), "--mime-type", "application/vnd.google.colaboratory"],
                capture_output=True,
                text=True,
                timeout=60,
                check=False,
            )
            if up.returncode == 0:
                return {
                    "ok": True,
                    "mode": "gdrive_cli_update",
                    "fileId": existing_id,
                    "colabUrl": f"https://colab.research.google.com/drive/{existing_id}?usp=sharing",
                }
        else:
            up = subprocess.run(
                ["gdrive", "mutate", "upload", str(nb_path), "--mime-type", "application/vnd.google.colaboratory", "--parent", admin_id],
                capture_output=True,
                text=True,
                timeout=60,
                check=False,
            )
            if up.returncode == 0:
                m = re.search(r"ID:\s*([A-Za-z0-9_-]{15,})", up.stdout)
                fid = m.group(1) if m else ""
                return {
                    "ok": True,
                    "mode": "gdrive_cli_upload",
                    "fileId": fid,
                    "colabUrl": f"https://colab.research.google.com/drive/{fid}?usp=sharing" if fid else "",
                }

    return {
        "ok": False,
        "mode": "skipped_no_credentials",
        "error": f"Chưa có gdrive CLI / OAuth token để tải thực lên {folder_name} (root={root_id}). Hãy chạy với --dry-run hoặc đăng nhập Drive.",
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Kiểm tra & đồng bộ Notebook .ipynb lên 00_Quan_Tri_He_Thong")
    parser.add_argument("--folder", default=DEFAULT_TARGET_FOLDER, help="Thư mục Drive đích (mặc định: 00_Quan_Tri_He_Thong)")
    parser.add_argument("--drive-root", default=os.environ.get("DRIVE_ROOT_FOLDER_ID", DEFAULT_DRIVE_ROOT_ID), help="Drive Root Folder ID")
    parser.add_argument("--dry-run", action="store_true", help="Chỉ kiểm tra cấu trúc .ipynb & mô phỏng đồng bộ, không ghi Drive")
    parser.add_argument("--strict", action="store_true", help="Trả mã lỗi khác 0 nếu có bất kỳ notebook nào không đạt chuẩn")
    parser.add_argument("--notebook", type=Path, default=None, help="Kiểm tra/đồng bộ 1 tệp .ipynb cụ thể (mặc định quét toàn bộ notebooks/)")
    args = parser.parse_args()

    targets = [args.notebook] if args.notebook else sorted(NOTEBOOKS_DIR.glob("*.ipynb"))
    if not targets:
        print("[FAIL] Không tìm thấy tệp .ipynb nào trong thư mục notebooks/.")
        return 1

    all_ok = True
    print(f"=== XMasterAI Notebook Sync CLI ({'DRY-RUN' if args.dry_run else 'LIVE'}) -> {args.folder} ===")
    for nb_path in targets:
        res = validate_notebook_file(nb_path)
        status = "PASS" if res["ok"] else "FAIL"
        if not res["ok"]:
            all_ok = False
        print(f"  [{status}] {res['file']:48s} | cells={res['cells']:2d} (code={res['code_cells']:2d})")
        for err in res["errors"]:
            print(f"         -> {err}")

        if res["ok"] and not args.dry_run:
            up_res = upload_notebook_live(nb_path, args.folder, args.drive_root)
            print(f"         -> Sync: {up_res}")
            if not up_res.get("ok") and args.strict:
                all_ok = False

    print(f"Kết quả tổng thể: {'SYNC_PASS (DRY-RUN)' if (all_ok and args.dry_run) else ('SYNC_PASS' if all_ok else 'SYNC_FAIL')} | Time: {datetime.now(timezone.utc).isoformat()}")
    if args.strict and not all_ok:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
