"""
XMasterAI TMĐ — Unified 5-Agent Social Media Pipeline (Colab + Ubuntu LAN + Cloud)
Chủ sở hữu: Thầy Trương Minh Điệp (trungcapphothong@gmail.com)
Google Drive Root Folder ID: 1SajCK4H8xuqR4nNwoEdSXtvRzrRDuu0g

Hỗ trợ định tuyến LLM theo kiến trúc Hybrid Local-Cloud:
1. Ollama / Gemma qua LAN (http://192.168.1.168:11434) — 0 Credit, timeout an toàn.
2. Gemini API Cloud (nếu cung cấp GEMINI_API_KEY qua biến môi trường / Colab Secrets).
3. Fallback Offline có cấu trúc 0đ — bảo đảm luôn sinh JSON chuẩn Draft 2020-12.

Hỗ trợ đồng bộ Google Drive API v3 (supportsAllDrives=True) vào đúng 6 thư mục con trong
1SajCK4H8xuqR4nNwoEdSXtvRzrRDuu0g, kèm Apps Script fallback và Webhook n8n (thaydiep.app.n8n.cloud).
"""

from __future__ import annotations

import json
import os
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import requests

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from apps.gradio_app import (  # noqa: E402
    AFFILIATE_CATALOG,
    DEFAULT_ACCOUNT_EMAIL,
    DEFAULT_DRIVE_ROOT_ID,
    DEFAULT_N8N_WEBHOOK,
    DEFAULT_OLLAMA_URL,
    DISCLOSURE_HASHTAGS,
    DISCLOSURE_TEXT_VI,
    PILLARS,
    PLATFORM_SUBFOLDERS,
    STANDARD_FOLDERS,
    _generate_offline_payload,
    enforce_tags_limit,
    export_30_day_calendar_csv,
    load_prompts_config,
    render_compliance_csv,
    render_script_markdown,
    run_compliance_check,
    validate_against_schema,
)

DRIVE_SCOPES = ["https://www.googleapis.com/auth/drive"]
DEFAULT_OLLAMA_MODEL = "gemma3:12b"


def check_ollama_lan(
    base_url: Optional[str] = None,
    timeout: float = 3.0,
) -> Dict[str, Any]:
    """Kiểm tra kết nối Ollama/Gemma qua LAN an toàn với timeout ngắn."""
    url = (base_url or os.environ.get("OLLAMA_BASE_URL") or DEFAULT_OLLAMA_URL).rstrip("/")
    t0 = time.perf_counter()
    try:
        resp = requests.get(f"{url}/api/tags", timeout=timeout)
        elapsed_ms = int((time.perf_counter() - t0) * 1000)
        if resp.ok:
            data = resp.json()
            models = [m.get("name", "") for m in data.get("models", []) if isinstance(m, dict)]
            return {
                "reachable": True,
                "base_url": url,
                "models": models,
                "latency_ms": elapsed_ms,
                "message": f"Kết nối Ollama LAN thành công ({len(models)} model).",
            }
        return {
            "reachable": False,
            "base_url": url,
            "models": [],
            "latency_ms": elapsed_ms,
            "message": f"Ollama phản hồi HTTP {resp.status_code}.",
        }
    except Exception as exc:
        elapsed_ms = int((time.perf_counter() - t0) * 1000)
        return {
            "reachable": False,
            "base_url": url,
            "models": [],
            "latency_ms": elapsed_ms,
            "message": f"Không chạm tới Ollama LAN ({exc.__class__.__name__}); dùng fallback tự động.",
        }


def _call_ollama_structured(
    base_url: str,
    model: str,
    system_prompt: str,
    user_prompt: str,
    timeout: float = 45.0,
) -> Optional[Dict[str, Any]]:
    """Gọi Ollama /api/generate yêu cầu JSON chuẩn, trả None nếu lỗi hoặc timeout."""
    try:
        resp = requests.post(
            f"{base_url.rstrip('/')}/api/generate",
            json={
                "model": model,
                "system": system_prompt,
                "prompt": user_prompt,
                "format": "json",
                "stream": False,
            },
            timeout=timeout,
        )
        resp.raise_for_status()
        raw = resp.json().get("response", "").strip()
        if not raw:
            return None
        return json.loads(raw)
    except Exception:
        return None


def _call_gemini_structured(
    api_key: str,
    system_prompt: str,
    user_prompt: str,
    model: str = "gemini-2.5-flash",
    timeout: float = 35.0,
) -> Optional[Dict[str, Any]]:
    """Gọi Gemini API yêu cầu JSON chuẩn, trả None nếu lỗi."""
    try:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
        resp = requests.post(
            url,
            json={
                "systemInstruction": {"parts": [{"text": system_prompt}]},
                "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
                "generationConfig": {"temperature": 0.7, "responseMimeType": "application/json"},
            },
            timeout=timeout,
        )
        resp.raise_for_status()
        raw = resp.json()["candidates"][0]["content"]["parts"][0]["text"]
        return json.loads(raw)
    except Exception:
        return None


def _merge_llm_fields(
    base: Dict[str, Any],
    parsed: Dict[str, Any],
    include_disclosure: bool,
    platform: str,
) -> Dict[str, Any]:
    """Hợp nhất kết quả từ Ollama/Gemini vào payload chuẩn output_schema.json."""
    if parsed.get("primary_keyword"):
        base["strategist"]["primary_keyword"] = str(parsed["primary_keyword"])
    if isinstance(parsed.get("secondary_keywords"), list) and len(parsed["secondary_keywords"]) >= 2:
        base["strategist"]["secondary_keywords"] = [str(x) for x in parsed["secondary_keywords"]]
    if parsed.get("hook_3s"):
        base["strategist"]["hook_angle"] = str(parsed["hook_3s"])
        base["scriptwriter"]["hook_3s"] = str(parsed["hook_3s"])
    if isinstance(parsed.get("sections"), list) and len(parsed["sections"]) >= 3:
        base["scriptwriter"]["sections"] = [
            {
                "name": str(s.get("name", "Phân đoạn")),
                "time_range": str(s.get("time_range", "00:00 - 00:15")),
                "voiceover": str(s.get("voiceover", "")),
                "visual_cue": str(s.get("visual_cue", "Minh họa XMasterAI TMĐ")),
                "on_screen_text": str(s.get("on_screen_text", "")),
            }
            for s in parsed["sections"]
        ]
        base["scriptwriter"]["full_voiceover"] = "\n\n".join(
            s["voiceover"] for s in base["scriptwriter"]["sections"]
        )
        base["production"]["n8n_job_payload"]["voiceover_text"] = base["scriptwriter"]["full_voiceover"]
    if isinstance(parsed.get("ctr_titles"), list) and parsed["ctr_titles"]:
        base["scriptwriter"]["seo"]["ctr_titles"] = [str(x) for x in parsed["ctr_titles"]]
        base["scriptwriter"]["seo"]["selected_title"] = str(parsed["ctr_titles"][0])
    if parsed.get("description"):
        desc = str(parsed["description"])
        aff = base["compliance"].get("affiliate_product")
        if aff and aff["url"] not in desc:
            desc += f"\n\nSẢN PHẨM / HỌC LIỆU GỢI Ý ({aff['network']}):\n- {aff['name']}: {aff['url']}\n"
        if include_disclosure and (aff or platform == "Shopee Video"):
            if not re.search(r"lưu ý minh bạch", desc, flags=re.I):
                desc += f"\n{DISCLOSURE_TEXT_VI}\n{' '.join(DISCLOSURE_HASHTAGS)}\n"
        base["scriptwriter"]["seo"]["description"] = desc
    if isinstance(parsed.get("tags"), list) and parsed["tags"]:
        tags, count = enforce_tags_limit([str(x) for x in parsed["tags"]], 500)
        base["scriptwriter"]["seo"]["tags"] = tags
        base["scriptwriter"]["seo"]["tags_char_count"] = count
    if parsed.get("thumbnail_concept"):
        base["scriptwriter"]["seo"]["thumbnail_concept"] = str(parsed["thumbnail_concept"])
    if parsed.get("pinned_comment"):
        base["scriptwriter"]["seo"]["pinned_comment"] = str(parsed["pinned_comment"])
    if isinstance(parsed.get("scene_prompts"), list) and parsed["scene_prompts"]:
        base["production"]["scene_prompts"] = [str(x) for x in parsed["scene_prompts"]]
    return base


class SocialAgencyPipeline:
    """Bộ điều phối 5 Agent hỗ trợ Ollama LAN -> Gemini Cloud -> Offline Fallback."""

    def __init__(
        self,
        drive_root_folder_id: Optional[str] = None,
        ollama_base_url: Optional[str] = None,
        ollama_model: Optional[str] = None,
        gemini_api_key: Optional[str] = None,
        n8n_webhook_url: Optional[str] = None,
    ) -> None:
        self.drive_root_folder_id = (
            drive_root_folder_id
            or os.environ.get("DRIVE_ROOT_FOLDER_ID")
            or DEFAULT_DRIVE_ROOT_ID
        ).strip()
        self.ollama_base_url = (
            ollama_base_url
            or os.environ.get("OLLAMA_BASE_URL")
            or DEFAULT_OLLAMA_URL
        ).strip()
        self.ollama_model = (
            ollama_model
            or os.environ.get("OLLAMA_MODEL")
            or DEFAULT_OLLAMA_MODEL
        ).strip()
        self.gemini_api_key = (
            gemini_api_key
            if gemini_api_key is not None
            else os.environ.get("GEMINI_API_KEY", "")
        ).strip()
        self.n8n_webhook_url = (
            n8n_webhook_url
            or os.environ.get("N8N_WEBHOOK_URL")
            or DEFAULT_N8N_WEBHOOK
        ).strip()

    def run(
        self,
        platform: str = "YouTube",
        video_format: str = "9:16",
        pillar: str = PILLARS[0],
        topic: str = "Công thức Prompt R-C-D-S-O giúp giáo viên soạn giáo án CV 5512 nhanh gấp 5 lần",
        affiliate_id: str = "NONE",
        include_disclosure: bool = True,
        prefer_ollama: bool = True,
    ) -> Tuple[Dict[str, Any], Dict[str, Any]]:
        """Chạy trọn bộ 5 Agent và trả về (payload_chuẩn_schema, execution_meta)."""
        t0 = time.perf_counter()
        payload = _generate_offline_payload(
            platform=platform,
            video_format=video_format,
            pillar=pillar,
            topic=topic,
            affiliate_id=affiliate_id,
            include_disclosure=include_disclosure,
            drive_root_id=self.drive_root_folder_id,
        )

        prompts_cfg = load_prompts_config()
        system_prompt = "\n\n".join(
            f"[{a.get('display_name', k)}]: {a.get('system_prompt', '')}"
            for k, a in prompts_cfg.get("agents", {}).items()
        )
        user_prompt = (
            f"Tạo kịch bản & SEO tiếng Việt cho nền tảng '{platform}', định dạng '{video_format}', "
            f"trụ cột '{pillar}', chủ đề: '{topic}'. "
            "Trả về DUY NHẤT JSON với các khóa: primary_keyword, secondary_keywords (4 chuỗi), hook_3s, "
            "sections (3-4 object: name, time_range, voiceover, visual_cue, on_screen_text), "
            "ctr_titles (3 tiêu đề <= 70 ký tự), description, tags (mảng từ khóa tổng <= 480 ký tự), "
            "thumbnail_concept, pinned_comment, scene_prompts (2 prompt tiếng Anh)."
        )

        llm_route = "offline_template"
        ollama_status = check_ollama_lan(self.ollama_base_url, timeout=2.5) if prefer_ollama else {"reachable": False}

        if prefer_ollama and ollama_status.get("reachable"):
            model_to_use = self.ollama_model
            avail_models = ollama_status.get("models", [])
            if avail_models and model_to_use not in avail_models:
                gemma_match = next((m for m in avail_models if "gemma" in m.lower()), avail_models[0])
                model_to_use = gemma_match
            parsed = _call_ollama_structured(self.ollama_base_url, model_to_use, system_prompt, user_prompt)
            if parsed:
                _merge_llm_fields(payload, parsed, include_disclosure, platform)
                # Giữ engine_mode đúng enum schema ('offline_template' cho local/offline hoặc 'gemini_api' cho Gemini)
                payload["meta"]["engine_mode"] = "offline_template"
                llm_route = f"ollama_lan:{model_to_use}"

        if llm_route == "offline_template" and len(self.gemini_api_key) > 15:
            parsed = _call_gemini_structured(self.gemini_api_key, system_prompt, user_prompt)
            if parsed:
                _merge_llm_fields(payload, parsed, include_disclosure, platform)
                payload["meta"]["engine_mode"] = "gemini_api"
                llm_route = "gemini_api:gemini-2.5-flash"

        run_compliance_check(payload)
        schema_ok, schema_msg = validate_against_schema(payload)
        elapsed_ms = int((time.perf_counter() - t0) * 1000)

        meta = {
            "llm_route": llm_route,
            "ollama_lan_reachable": bool(ollama_status.get("reachable")),
            "schema_valid": schema_ok,
            "schema_message": schema_msg,
            "compliance_status": payload["compliance"]["status"],
            "risk_score": payload["compliance"]["risk_score"],
            "duration_ms": elapsed_ms,
        }
        return payload, meta


# ==============================================================================
# GOOGLE DRIVE API v3 (supportsAllDrives=True) & WEBHOOK N8N
# ==============================================================================

def build_drive_v3_service():
    """Khởi tạo Google Drive API v3 (Colab auth -> local token.json -> credentials.json)."""
    from googleapiclient.discovery import build  # type: ignore

    # 1. Google Colab native OAuth
    try:
        import google.auth  # type: ignore

        if "COLAB_RELEASE_TAG" in os.environ or "google.colab" in sys.modules:
            creds, _ = google.auth.default(scopes=DRIVE_SCOPES)
            return build("drive", "v3", credentials=creds, cache_discovery=False)
    except Exception:
        pass

    # 2. Local OAuth2 token.json / credentials.json (không bao giờ commit vào Git)
    from google.auth.transport.requests import Request  # type: ignore
    from google.oauth2.credentials import Credentials  # type: ignore
    from google_auth_oauthlib.flow import InstalledAppFlow  # type: ignore

    token_path = PROJECT_ROOT / "token.json"
    cred_path = PROJECT_ROOT / "credentials.json"
    creds = None
    if token_path.exists():
        creds = Credentials.from_authorized_user_file(str(token_path), DRIVE_SCOPES)
    if creds and creds.expired and creds.refresh_token:
        creds.refresh(Request())
        token_path.write_text(creds.to_json(), encoding="utf-8")
    elif not creds and cred_path.exists():
        flow = InstalledAppFlow.from_client_secrets_file(str(cred_path), DRIVE_SCOPES)
        creds = flow.run_local_server(port=0)
        token_path.write_text(creds.to_json(), encoding="utf-8")
    if not creds:
        return None
    return build("drive", "v3", credentials=creds, cache_discovery=False)


def ensure_six_drive_folders(
    root_folder_id: str = DEFAULT_DRIVE_ROOT_ID,
    dry_run: bool = False,
) -> Dict[str, Any]:
    """Kiểm tra / tự tạo đủ 6 thư mục con + 4 thư mục nền tảng (supportsAllDrives=True)."""
    root_id = (root_folder_id or DEFAULT_DRIVE_ROOT_ID).strip()
    if dry_run:
        folders = {name: f"dryrun-{idx:02d}-{name}" for idx, name in enumerate(STANDARD_FOLDERS)}
        for sub in PLATFORM_SUBFOLDERS.values():
            folders[f"02_Kich_Ban_Va_Content/{sub}"] = f"dryrun-sub-{sub}"
        return {
            "ok": True,
            "mode": "dry_run",
            "rootFolderId": root_id,
            "folders": folders,
        }

    svc = build_drive_v3_service()
    if svc is None:
        return ensure_six_drive_folders(root_folder_id=root_id, dry_run=True)

    def _ensure(parent_id: str, name: str) -> str:
        q = (
            f"'{parent_id}' in parents and name = '{name}' "
            "and mimeType = 'application/vnd.google-apps.folder' and trashed = false"
        )
        res = svc.files().list(
            q=q,
            fields="files(id, name)",
            supportsAllDrives=True,
            includeItemsFromAllDrives=True,
        ).execute()
        found = res.get("files", [])
        if found:
            return found[0]["id"]
        created = svc.files().create(
            body={
                "name": name,
                "mimeType": "application/vnd.google-apps.folder",
                "parents": [parent_id],
            },
            fields="id",
            supportsAllDrives=True,
        ).execute()
        return created["id"]

    folders: Dict[str, str] = {}
    for fname in STANDARD_FOLDERS:
        folders[fname] = _ensure(root_id, fname)
    for sub in PLATFORM_SUBFOLDERS.values():
        folders[f"02_Kich_Ban_Va_Content/{sub}"] = _ensure(folders["02_Kich_Ban_Va_Content"], sub)

    return {
        "ok": True,
        "mode": "google_drive_api_v3",
        "rootFolderId": root_id,
        "folders": folders,
    }


def upload_text_to_drive(
    folder_name: str,
    file_name: str,
    content: str,
    mime_type: str = "text/markdown",
    subfolder: str = "",
    root_folder_id: str = DEFAULT_DRIVE_ROOT_ID,
    dry_run: bool = False,
) -> Dict[str, Any]:
    """Ghi tệp văn bản (.md/.json/.csv) vào đúng thư mục con trong 1SajCK4H8xuqR4nNwoEdSXtvRzrRDuu0g."""
    if folder_name not in STANDARD_FOLDERS:
        raise ValueError(f"Thư mục không hợp lệ: {folder_name}")

    full_path = f"{folder_name}/{subfolder}".strip("/")
    if dry_run:
        return {
            "ok": True,
            "mode": "dry_run",
            "folder": full_path,
            "fileName": file_name,
            "fileId": f"dryrun-{file_name}",
            "url": f"https://drive.google.com/drive/folders/{root_folder_id}",
        }

    svc = build_drive_v3_service()
    if svc is None:
        # Fallback Google Apps Script nếu đã cấu hình APPS_SCRIPT_WEBHOOK_URL + TOKEN
        gas_url = os.environ.get("APPS_SCRIPT_WEBHOOK_URL", "").strip()
        gas_token = os.environ.get("APPS_SCRIPT_API_TOKEN", "").strip()
        if gas_url and gas_token:
            resp = requests.post(
                gas_url,
                headers={"Content-Type": "text/plain;charset=utf-8"},
                data=json.dumps({
                    "token": gas_token,
                    "rootFolderId": root_folder_id,
                    "folder": folder_name,
                    "subfolder": subfolder,
                    "fileName": file_name,
                    "mimeType": mime_type,
                    "content": content,
                    "overwrite": True,
                }),
                timeout=45,
            )
            data = resp.json()
            data["mode"] = "apps_script_fallback"
            return data
        return upload_text_to_drive(
            folder_name=folder_name,
            file_name=file_name,
            content=content,
            mime_type=mime_type,
            subfolder=subfolder,
            root_folder_id=root_folder_id,
            dry_run=True,
        )

    from googleapiclient.http import MediaInMemoryUpload  # type: ignore

    folder_info = ensure_six_drive_folders(root_folder_id=root_folder_id, dry_run=False)
    fmap = folder_info["folders"]
    parent_id = fmap.get(full_path) or fmap[folder_name]

    media = MediaInMemoryUpload(content.encode("utf-8"), mimetype=mime_type, resumable=True)
    q = f"'{parent_id}' in parents and name = '{file_name}' and trashed = false"
    found = svc.files().list(
        q=q,
        fields="files(id, name, webViewLink)",
        supportsAllDrives=True,
        includeItemsFromAllDrives=True,
    ).execute().get("files", [])

    if found:
        updated = svc.files().update(
            fileId=found[0]["id"],
            media_body=media,
            fields="id, name, webViewLink",
            supportsAllDrives=True,
        ).execute()
        return {
            "ok": True,
            "mode": "google_drive_api_v3",
            "writeMode": "updated",
            "folder": full_path,
            "fileName": updated["name"],
            "fileId": updated["id"],
            "url": updated.get("webViewLink", f"https://drive.google.com/file/d/{updated['id']}/view"),
        }

    created = svc.files().create(
        body={"name": file_name, "parents": [parent_id]},
        media_body=media,
        fields="id, name, webViewLink",
        supportsAllDrives=True,
    ).execute()
    return {
        "ok": True,
        "mode": "google_drive_api_v3",
        "writeMode": "created",
        "folder": full_path,
        "fileName": created["name"],
        "fileId": created["id"],
        "url": created.get("webViewLink", f"https://drive.google.com/file/d/{created['id']}/view"),
    }


def send_n8n_webhook(
    job_payload: Dict[str, Any],
    webhook_url: Optional[str] = None,
    dry_run: bool = False,
    timeout: float = 20.0,
) -> Dict[str, Any]:
    """Gửi tác vụ render FFmpeg/Faster-Whisper/Edge-TTS sang n8n (thaydiep.app.n8n.cloud)."""
    url = (webhook_url or os.environ.get("N8N_WEBHOOK_URL") or DEFAULT_N8N_WEBHOOK).strip()
    if dry_run or not url:
        return {
            "ok": True,
            "mode": "dry_run",
            "webhook_url": url,
            "job_id": job_payload.get("job_id", ""),
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
    try:
        resp = requests.post(url, json=job_payload, timeout=timeout)
        return {
            "ok": resp.ok,
            "mode": "http_post",
            "status_code": resp.status_code,
            "webhook_url": url,
            "response_excerpt": resp.text[:300],
        }
    except Exception as exc:
        return {
            "ok": False,
            "mode": "http_error",
            "webhook_url": url,
            "error": str(exc),
        }


__all__ = [
    "AFFILIATE_CATALOG",
    "DEFAULT_ACCOUNT_EMAIL",
    "DEFAULT_DRIVE_ROOT_ID",
    "DEFAULT_N8N_WEBHOOK",
    "DEFAULT_OLLAMA_MODEL",
    "DEFAULT_OLLAMA_URL",
    "PILLARS",
    "STANDARD_FOLDERS",
    "SocialAgencyPipeline",
    "build_drive_v3_service",
    "check_ollama_lan",
    "ensure_six_drive_folders",
    "export_30_day_calendar_csv",
    "render_compliance_csv",
    "render_script_markdown",
    "send_n8n_webhook",
    "upload_text_to_drive",
    "validate_against_schema",
]
