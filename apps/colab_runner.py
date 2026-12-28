#!/usr/bin/env python3
"""
XMasterAI TMĐ — Colab Runner & Cell-by-Cell Verification Engine
Hỗ trợ chạy thực từng cell của notebook 1SbhnM6bsdDHT5ehldGnSPMYPy3KlcFoS,
kiểm định AST/Schema, xuất báo cáo PASS/FAIL/SKIPPED và ghi log vào 05_Thong_Ke_Va_Phan_Tich.

Sử dụng:
    python apps/colab_runner.py --verify notebooks/1SbhnM6bsdDHT5ehldGnSPMYPy3KlcFoS_fixed.ipynb
"""

from __future__ import annotations

import argparse
import ast
import contextlib
import io
import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from agents.pipeline import (  # noqa: E402
    DEFAULT_DRIVE_ROOT_ID,
    SocialAgencyPipeline,
    check_ollama_lan,
    ensure_six_drive_folders,
    export_30_day_calendar_csv,
    render_compliance_csv,
    render_script_markdown,
    send_n8n_webhook,
    upload_text_to_drive,
)

TARGET_COLAB_ID = "1SbhnM6bsdDHT5ehldGnSPMYPy3KlcFoS"
DEFAULT_FIXED_NOTEBOOK = PROJECT_ROOT / "notebooks" / f"{TARGET_COLAB_ID}_fixed.ipynb"
ANALYTICS_OUT_DIR = PROJECT_ROOT / "output" / "05_Thong_Ke_Va_Phan_Tich"


def is_running_in_colab() -> bool:
    return "COLAB_RELEASE_TAG" in os.environ or "google.colab" in sys.modules


def get_colab_secret_or_env(key: str, default: str = "") -> str:
    """Đọc khóa an toàn từ Colab Secrets (userdata) hoặc biến môi trường (không hardcode)."""
    if is_running_in_colab():
        try:
            from google.colab import userdata  # type: ignore

            val = userdata.get(key)
            if val:
                return str(val).strip()
        except Exception:
            pass
    return os.environ.get(key, default).strip()


def load_colab_secrets_bundle() -> Dict[str, str]:
    """Nạp an toàn các biến cần thiết cho Google Colab (tuyệt đối không in giá trị secret)."""
    keys_defaults = {
        "GITHUB_TOKEN": "",
        "API_TOKEN": "",
        "APPS_SCRIPT_WEBHOOK_URL": "",
        "DRIVE_ROOT_FOLDER_ID": DEFAULT_DRIVE_ROOT_ID,
        "ACCOUNT_EMAIL": "trungcapphothong@gmail.com",
        "OLLAMA_BASE_URL": "http://192.168.1.168:11434",
        "GEMINI_API_KEY": "",
        "N8N_WEBHOOK_URL": "https://thaydiep.app.n8n.cloud/webhook/xmasterai-social-agency",
    }
    bundle: Dict[str, str] = {}
    for k, default in keys_defaults.items():
        val = get_colab_secret_or_env(k, default)
        bundle[k] = val
        if val:
            os.environ[k] = val
    # Đồng bộ bí danh APPS_SCRIPT_API_TOKEN nếu chỉ đặt API_TOKEN
    if bundle["API_TOKEN"] and not os.environ.get("APPS_SCRIPT_API_TOKEN"):
        os.environ["APPS_SCRIPT_API_TOKEN"] = bundle["API_TOKEN"]
    return bundle


def sync_github_repo_safe(
    repo_slug: str = "trungcapphothong/xmasterai-social-agency",
    branch: str = "main",
    target_dir: Path = Path("/content/xmasterai-social-agency"),
    github_token: str = "",
) -> Path:
    """Clone hoặc pull repo hỗ trợ cả public lẫn private mà không lưu GITHUB_TOKEN vào .git/config."""
    import base64
    import subprocess

    public_url = f"https://github.com/{repo_slug}.git"
    git_prefix = ["git"]
    if github_token.strip():
        basic = base64.b64encode(f"x-access-token:{github_token.strip()}".encode("utf-8")).decode("ascii")
        git_prefix = ["git", "-c", f"http.extraheader=AUTHORIZATION: basic {basic}"]

    if not target_dir.exists():
        subprocess.run([*git_prefix, "clone", "--branch", branch, public_url, str(target_dir)], check=True)
    else:
        subprocess.run([*git_prefix, "-C", str(target_dir), "fetch", "origin", branch], check=True)
        subprocess.run(["git", "-C", str(target_dir), "checkout", branch], check=True)
        subprocess.run([*git_prefix, "-C", str(target_dir), "pull", "--ff-only", "origin", branch], check=True)
    return target_dir


def run_colab_workflow(
    topic: str = "Công thức Prompt R-C-D-S-O giúp giáo viên soạn giáo án CV 5512 nhanh gấp 5 lần",
    platform: str = "YouTube",
    video_format: str = "9:16",
    affiliate_id: str = "DIG-COURSE-01",
    dry_run_drive: Optional[bool] = None,
    dry_run_n8n: bool = True,
) -> Dict[str, Any]:
    """Chạy toàn bộ luồng 5 Agent + Xuất lịch 30 ngày + Đồng bộ 6 thư mục Drive + n8n."""
    in_colab = is_running_in_colab()
    use_dry_drive = (not in_colab) if dry_run_drive is None else dry_run_drive

    root_id = get_colab_secret_or_env("DRIVE_ROOT_FOLDER_ID", DEFAULT_DRIVE_ROOT_ID)
    pipeline = SocialAgencyPipeline(
        drive_root_folder_id=root_id,
        ollama_base_url=get_colab_secret_or_env("OLLAMA_BASE_URL", "http://192.168.1.168:11434"),
        gemini_api_key=get_colab_secret_or_env("GEMINI_API_KEY", ""),
        n8n_webhook_url=get_colab_secret_or_env(
            "N8N_WEBHOOK_URL", "https://thaydiep.app.n8n.cloud/webhook/xmasterai-social-render"
        ),
    )

    folders_res = ensure_six_drive_folders(root_folder_id=root_id, dry_run=use_dry_drive)
    payload, exec_meta = pipeline.run(
        platform=platform,
        video_format=video_format,
        topic=topic,
        affiliate_id=affiliate_id,
        include_disclosure=True,
    )

    calendar_csv_path = export_30_day_calendar_csv()
    md_text = render_script_markdown(payload)
    json_text = json.dumps(payload, indent=2, ensure_ascii=False)
    csv_text = render_compliance_csv(payload)

    script_spec, plan_spec, comp_spec = payload["archivist"]["files_to_sync"]
    uploads = [
        upload_text_to_drive(
            folder_name=script_spec["folder"],
            subfolder=script_spec.get("subfolder", ""),
            file_name=script_spec["fileName"],
            content=md_text,
            mime_type="text/markdown",
            root_folder_id=root_id,
            dry_run=use_dry_drive,
        ),
        upload_text_to_drive(
            folder_name=plan_spec["folder"],
            subfolder=plan_spec.get("subfolder", ""),
            file_name=plan_spec["fileName"],
            content=json_text,
            mime_type="application/json",
            root_folder_id=root_id,
            dry_run=use_dry_drive,
        ),
        upload_text_to_drive(
            folder_name=comp_spec["folder"],
            subfolder=comp_spec.get("subfolder", ""),
            file_name=comp_spec["fileName"],
            content=csv_text,
            mime_type="text/csv",
            root_folder_id=root_id,
            dry_run=use_dry_drive,
        ),
        upload_text_to_drive(
            folder_name="01_Ke_Hoach_Va_SEO",
            file_name=calendar_csv_path.name,
            content=calendar_csv_path.read_text(encoding="utf-8-sig"),
            mime_type="text/csv",
            root_folder_id=root_id,
            dry_run=use_dry_drive,
        ),
    ]
    n8n_res = send_n8n_webhook(payload["production"]["n8n_job_payload"], dry_run=dry_run_n8n)

    return {
        "ok": True,
        "in_colab": in_colab,
        "dry_run_drive": use_dry_drive,
        "folders": folders_res,
        "content_id": payload["meta"]["content_id"],
        "execution_meta": exec_meta,
        "calendar_csv": str(calendar_csv_path),
        "uploads": uploads,
        "n8n": n8n_res,
    }


def verify_notebook_cells(
    notebook_path: Path = DEFAULT_FIXED_NOTEBOOK,
    execute_cells: bool = True,
) -> Dict[str, Any]:
    """Kiểm tra nbformat, ast.parse cho mọi code cell, thực thi smoke-test từng cell và xuất báo cáo."""
    nb = json.loads(notebook_path.read_text(encoding="utf-8"))
    assert nb.get("nbformat") == 4, f"nbformat không hợp lệ: {nb.get('nbformat')}"

    cells_report: List[Dict[str, Any]] = []
    shared_globals: Dict[str, Any] = {
        "__name__": "__colab_verify__",
        "COLAB_VERIFY_MODE": True,
    }
    os.environ["COLAB_VERIFY_MODE"] = "1"
    os.environ["LAUNCH_GRADIO"] = "false"

    for idx, cell in enumerate(nb.get("cells", [])):
        cell_id = cell.get("id") or cell.get("metadata", {}).get("id") or f"cell_{idx:02d}"
        cell_type = cell.get("cell_type", "unknown")
        source = "".join(cell.get("source", [])) if isinstance(cell.get("source"), list) else str(cell.get("source", ""))
        first_line = next((ln.strip() for ln in source.splitlines() if ln.strip()), "(empty)")[:80]

        if cell_type != "code":
            cells_report.append({
                "index": idx,
                "cell_id": cell_id,
                "cell_type": cell_type,
                "title": first_line,
                "ast_status": "SKIPPED",
                "exec_status": "SKIPPED",
                "duration_ms": 0,
                "output_summary": "Markdown documentation cell",
                "artifacts": [],
            })
            continue

        # 1. AST syntax check
        try:
            ast.parse(source, filename=f"{notebook_path.name}::{cell_id}")
            ast_status = "PASS"
        except SyntaxError as exc:
            cells_report.append({
                "index": idx,
                "cell_id": cell_id,
                "cell_type": cell_type,
                "title": first_line,
                "ast_status": "FAIL",
                "exec_status": "FAIL",
                "duration_ms": 0,
                "output_summary": f"SyntaxError line {exc.lineno}: {exc.msg}",
                "artifacts": [],
            })
            continue

        if not execute_cells:
            cells_report.append({
                "index": idx,
                "cell_id": cell_id,
                "cell_type": cell_type,
                "title": first_line,
                "ast_status": ast_status,
                "exec_status": "SKIPPED",
                "duration_ms": 0,
                "output_summary": "Execution skipped by flag",
                "artifacts": [],
            })
            continue

        # 2. Controlled cell smoke-test execution
        buf = io.StringIO()
        t0 = time.perf_counter()
        exec_status = "PASS"
        error_msg = ""
        try:
            with contextlib.redirect_stdout(buf):
                exec(compile(source, f"{notebook_path.name}::{cell_id}", "exec"), shared_globals)
        except Exception as exc:
            exec_status = "FAIL"
            error_msg = f"{type(exc).__name__}: {exc}"
        elapsed_ms = int((time.perf_counter() - t0) * 1000)

        stdout_text = buf.getvalue().strip()
        if "[SKIPPED]" in stdout_text and exec_status == "PASS":
            exec_status = "SKIPPED"

        summary_line = error_msg or (stdout_text.splitlines()[-1][:140] if stdout_text else "OK")
        artifacts: List[str] = []
        for ln in stdout_text.splitlines():
            if "ARTIFACT:" in ln:
                artifacts.append(ln.split("ARTIFACT:", 1)[1].strip())

        cells_report.append({
            "index": idx,
            "cell_id": cell_id,
            "cell_type": cell_type,
            "title": first_line,
            "ast_status": ast_status,
            "exec_status": exec_status,
            "duration_ms": elapsed_ms,
            "output_summary": summary_line,
            "artifacts": artifacts,
        })

    passed = sum(1 for c in cells_report if c["exec_status"] == "PASS")
    failed = sum(1 for c in cells_report if c["exec_status"] == "FAIL")
    skipped = sum(1 for c in cells_report if c["exec_status"] == "SKIPPED")

    report = {
        "target_colab_id": TARGET_COLAB_ID,
        "notebook_path": str(notebook_path),
        "verified_at": datetime.now(timezone.utc).isoformat(),
        "drive_root_folder_id": DEFAULT_DRIVE_ROOT_ID,
        "summary": {
            "total_cells": len(cells_report),
            "passed": passed,
            "failed": failed,
            "skipped": skipped,
            "overall_status": "PASS" if failed == 0 else "FAIL",
        },
        "cells": cells_report,
    }
    return report


def write_verification_reports(report: Dict[str, Any], out_dir: Path = ANALYTICS_OUT_DIR) -> Dict[str, Path]:
    """Lưu báo cáo kiểm chứng (.json & .md) vào 05_Thong_Ke_Va_Phan_Tich."""
    out_dir.mkdir(parents=True, exist_ok=True)
    json_path = out_dir / f"colab_verification_report_{TARGET_COLAB_ID}.json"
    md_path = out_dir / f"colab_verification_report_{TARGET_COLAB_ID}.md"

    json_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")

    s = report["summary"]
    lines = [
        f"# BÁO CÁO KIỂM CHỨNG COLAB NOTEBOOK `{TARGET_COLAB_ID}` — XMASTERAI TMĐ",
        "",
        f"- **Thời điểm kiểm chứng:** `{report['verified_at']}`",
        f"- **Google Drive Root ID:** `{report['drive_root_folder_id']}`",
        f"- **Kết quả tổng thể:** **`{s['overall_status']}`** (PASS: {s['passed']} · FAIL: {s['failed']} · SKIPPED: {s['skipped']})",
        "",
        "| # | Cell ID | Loại | AST | Thực thi | Thời gian (ms) | Tóm tắt đầu ra |",
        "| :-: | :--- | :---: | :---: | :---: | :-: | :--- |",
    ]
    for c in report["cells"]:
        lines.append(
            f"| {c['index']} | `{c['cell_id']}` | {c['cell_type']} | {c['ast_status']} | "
            f"**{c['exec_status']}** | {c['duration_ms']} | {c['output_summary'].replace('|', '/')} |"
        )
    md_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return {"json": json_path, "md": md_path}


def main() -> int:
    parser = argparse.ArgumentParser(description="XMasterAI TMĐ Colab Runner & Verifier")
    parser.add_argument(
        "--verify",
        type=Path,
        default=DEFAULT_FIXED_NOTEBOOK,
        help="Đường dẫn tệp .ipynb cần kiểm tra AST & chạy smoke-test từng cell",
    )
    parser.add_argument("--no-exec", action="store_true", help="Chỉ kiểm tra AST, không thực thi cell")
    args = parser.parse_args()

    report = verify_notebook_cells(notebook_path=args.verify, execute_cells=not args.no_exec)
    saved = write_verification_reports(report)

    print(f"=== KẾT QUẢ KIỂM CHỨNG {TARGET_COLAB_ID}: {report['summary']['overall_status']} ===")
    for c in report["cells"]:
        print(
            f"  [{c['exec_status']:7s}] Cell {c['index']} ({c['cell_id']:30s}) | "
            f"AST={c['ast_status']:7s} | {c['duration_ms']:4d}ms | {c['output_summary']}"
        )
    print(f"Saved JSON: {saved['json']}")
    print(f"Saved MD  : {saved['md']}")
    return 0 if report["summary"]["failed"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
