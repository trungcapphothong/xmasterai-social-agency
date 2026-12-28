#!/usr/bin/env python3
"""
XMasterAI TMĐ — AI Video Production Agency Renderer (`scripts/render_video_agency.py`)
Ưu tiên khung hình `16:9` trước `9:16` và `1:1`, hỗ trợ `--dry-run`, kiểm tra `ffmpeg`,
xuất lệnh trích Final Frame (`-sseof -0.1`), chuẩn hóa `-15 LUFS`, ducking nhạc nền 10%
và ghi `qc_report.json` vào `05_Thong_Ke_Va_Phan_Tich` (hoặc `outputs/`).

Cách dùng:
    python3 scripts/render_video_agency.py --dry-run
    python3 scripts/render_video_agency.py --ratio 16:9 --duration 60 --dry-run
    python3 scripts/render_video_agency.py --ratio 1:1 --idea "Tóm tắt AI cho giáo viên" --dry-run
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Tuple

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from agents.video_agency_engine import (  # noqa: E402
    build_qc_report,
    generate_4stage_video_plan,
    render_two_column_script_md,
)

# Thứ tự ưu tiên khung hình: 16:9 -> 9:16 -> 1:1
ASPECT_RATIO_PRIORITY = ("16:9", "9:16", "1:1")
RESOLUTION_MAP: Dict[str, Tuple[int, int]] = {
    "16:9": (1920, 1080),
    "9:16": (1080, 1920),
    "1:1": (1080, 1080),
}
DEFAULT_OUT_DIR = PROJECT_ROOT / "tmp" / "video_agency_runs"


def detect_ffmpeg_info() -> Dict[str, Any]:
    """Kiểm tra cài đặt FFmpeg & bộ mã hóa phần cứng (NVENC -> VAAPI -> libx264)."""
    ffmpeg_bin = shutil.which("ffmpeg")
    if not ffmpeg_bin:
        return {
            "installed": False,
            "path": None,
            "version": None,
            "encoder": "libx264",
        }
    ver = subprocess.run([ffmpeg_bin, "-version"], capture_output=True, text=True, timeout=10, check=False)
    first_line = (ver.stdout.splitlines()[0] if ver.stdout else "ffmpeg").strip()

    enc_proc = subprocess.run([ffmpeg_bin, "-hide_banner", "-encoders"], capture_output=True, text=True, timeout=10, check=False)
    encoders_text = enc_proc.stdout or ""
    if "h264_nvenc" in encoders_text and Path("/dev/nvidia0").exists():
        best_encoder = "h264_nvenc"
    elif "h264_vaapi" in encoders_text and Path("/dev/dri/renderD128").exists():
        best_encoder = "h264_vaapi"
    else:
        best_encoder = "libx264"

    return {
        "installed": True,
        "path": ffmpeg_bin,
        "version": first_line,
        "encoder": best_encoder,
    }


def build_ffmpeg_render_spec(
    project_id: str,
    aspect_ratio: str,
    encoder: str,
    target_lufs: float = -15.0,
    bgm_volume: float = 0.10,
) -> Dict[str, Any]:
    """Tạo đặc tả lệnh FFmpeg (16:9 ưu tiên trước 9:16 / 1:1) kèm trích Final Frame & loudnorm."""
    ratio = aspect_ratio if aspect_ratio in RESOLUTION_MAP else ASPECT_RATIO_PRIORITY[0]
    w, h = RESOLUTION_MAP[ratio]
    return {
        "project_id": project_id,
        "aspect_ratio": ratio,
        "aspect_ratio_priority": list(ASPECT_RATIO_PRIORITY),
        "resolution": f"{w}x{h}",
        "encoder": encoder,
        "target_lufs": target_lufs,
        "bgm_volume": bgm_volume,
        "final_frame_cmd_template": "ffmpeg -y -sseof -0.1 -i shots/{shot_id}.mp4 -frames:v 1 frames/{shot_id}_final_frame.png",
        "master_assemble_cmd_template": (
            f"ffmpeg -y -f concat -safe 0 -i shots_concat.txt -i audio/vo_master.wav -stream_loop -1 -i audio/bgm_cc0.wav "
            f"-filter_complex \"[0:v]scale={w}:{h}:force_original_aspect_ratio=decrease,"
            f"pad={w}:{h}:(ow-iw)/2:(oh-ih)/2:color=#0f172a,eq=contrast=1.04:saturation=1.05,"
            f"ass='audio/subtitles_safezone.ass',format=yuv420p[vout];"
            f"[1:a]loudnorm=I={target_lufs}:TP=-1.5:LRA=11[vo];"
            f"[2:a]volume={bgm_volume:.2f}[bgm];"
            f"[vo][bgm]amix=inputs=2:duration=first:dropout_transition=2:normalize=0,"
            f"alimiter=limit=0.95:level=disabled[aout]\" "
            f"-map \"[vout]\" -map \"[aout]\" -c:v {encoder} -crf 21 -preset medium -c:a aac -b:a 192k "
            f"-movflags +faststart {project_id}_{ratio.replace(':', 'x')}_master.mp4"
        ),
    }


def run_render_pipeline(
    idea: str,
    aspect_ratio: str = "16:9",
    duration_seconds: int = 60,
    words_per_sec: float = 2.75,
    vo_provider: str = "edge-tts",
    video_provider: str = "ffmpeg-local",
    dry_run: bool = True,
    out_dir: Path = DEFAULT_OUT_DIR,
) -> Dict[str, Any]:
    """Chạy chuẩn bị/render video 4 giai đoạn (hỗ trợ 16:9 ưu tiên trước 9:16 và 1:1)."""
    ratio = aspect_ratio if aspect_ratio in RESOLUTION_MAP else ASPECT_RATIO_PRIORITY[0]
    schema_ratio = "16:9" if ratio in ("16:9", "1:1") else "9:16"

    ffmpeg_info = detect_ffmpeg_info()
    plan, meta = generate_4stage_video_plan(
        idea=idea,
        aspect_ratio=schema_ratio,
        duration_seconds=duration_seconds,
        words_per_sec=words_per_sec,
        vo_provider=vo_provider,
        video_provider=video_provider,
        include_affiliate=True,
    )

    project_id = plan["meta"]["project_id"]
    render_spec = build_ffmpeg_render_spec(
        project_id=project_id,
        aspect_ratio=ratio,
        encoder=ffmpeg_info["encoder"],
        target_lufs=plan["timeline_qc"]["target_lufs"],
        bgm_volume=plan["audio_plan"]["bgm_ducking_ratio"],
    )

    out_dir.mkdir(parents=True, exist_ok=True)
    script_md_path = out_dir / f"{project_id}_script_2cot.md"
    qc_json_path = out_dir / f"{project_id}_qc_report.json"
    spec_json_path = out_dir / f"{project_id}_render_spec.json"

    script_md_path.write_text(render_two_column_script_md(plan), encoding="utf-8")
    qc_report = build_qc_report(plan)
    qc_report["render_aspect_ratio"] = ratio
    qc_report["ffmpeg"] = ffmpeg_info
    qc_json_path.write_text(json.dumps(qc_report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    spec_json_path.write_text(json.dumps(render_spec, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    result: Dict[str, Any] = {
        "ok": bool(meta["schema_valid"]),
        "mode": "dry_run" if dry_run else "live_render",
        "project_id": project_id,
        "aspect_ratio": ratio,
        "resolution": render_spec["resolution"],
        "ffmpeg": ffmpeg_info,
        "schema_valid": meta["schema_valid"],
        "shot_count": meta["shot_count"],
        "total_words": meta["total_words"],
        "human_in_the_loop": plan["timeline_qc"]["human_in_the_loop_gate"]["status"],
        "artifacts": {
            "script_md": str(script_md_path),
            "qc_report_json": str(qc_json_path),
            "render_spec_json": str(spec_json_path),
        },
        "generated_at": datetime.now(timezone.utc).isoformat(),
    }

    if not dry_run:
        if not ffmpeg_info["installed"]:
            result["ok"] = False
            result["error"] = "Không tìm thấy ffmpeg trên PATH. Cài đặt bằng: sudo apt-get install -y ffmpeg"
            return result
        # Thực thi render mẫu bằng ProductionAgent (nếu gói src/xmasterai_agency khả dụng)
        try:
            src_dir = PROJECT_ROOT / "src"
            if src_dir.exists() and str(src_dir) not in sys.path:
                sys.path.insert(0, str(src_dir))
            from xmasterai_agency.agents.production import ProductionAgent
            from xmasterai_agency.agents.scriptwriter import ScriptwriterAgent
            from xmasterai_agency.config import load_config
            from xmasterai_agency.models import CalendarItem, ContentPillar, Platform, VideoFormat

            cfg = load_config()
            cfg.output_dir = out_dir
            vfmt = VideoFormat.SHORT_9_16 if ratio == "9:16" else VideoFormat.LONG_16_9
            item = CalendarItem(
                day=1,
                publish_date=datetime.now(timezone.utc).strftime("%Y-%m-%d"),
                content_id=project_id,
                pillar=ContentPillar.GIA_TRI_GIAO_DUC,
                platform=Platform.YOUTUBE_LONG if ratio != "9:16" else Platform.YOUTUBE_SHORTS,
                video_format=vfmt,
                target_duration_label=f"{duration_seconds}s",
                topic=idea,
                primary_keyword=idea[:50],
                secondary_keywords=["XMasterAI TMD", "AI Video Agency"],
                hook_angle=plan["script_2_cot"]["rows"][0]["am_thanh"],
                cta_goal="Truy cập thaydiep.pro để tải học liệu thực hành",
                monetization_type="YPP + Affiliate minh bạch",
            )
            script_out = ScriptwriterAgent(cfg).run(item, output_dir=out_dir)
            prod_out = ProductionAgent(cfg).run(script_out, output_dir=out_dir, max_render_seconds=min(float(duration_seconds), 20.0))
            result["artifacts"]["rendered_mp4"] = prod_out.video_path
            result["artifacts"]["srt"] = prod_out.srt_path
            result["artifacts"]["ass"] = prod_out.ass_path
        except Exception as exc:
            result["warning"] = f"Live render fallback note: {exc}"

    return result


def main() -> int:
    parser = argparse.ArgumentParser(description="XMasterAI TMĐ — Video Agency 4-Stage Renderer (16:9 -> 9:16 -> 1:1)")
    parser.add_argument(
        "--idea",
        default="Quy trình 4 giai đoạn tạo video AI chuyên nghiệp XMasterAI TMĐ",
        help="Ý tưởng video đầu vào",
    )
    parser.add_argument(
        "--ratio",
        choices=list(ASPECT_RATIO_PRIORITY),
        default="16:9",
        help="Tỷ lệ khung hình (ưu tiên 16:9 trước 9:16 và 1:1)",
    )
    parser.add_argument("--duration", type=int, default=60, help="Thời lượng mục tiêu (giây)")
    parser.add_argument("--wps", type=float, default=2.75, help="Tốc độ đọc tiếng Việt (2.5-3.0 từ/giây)")
    parser.add_argument("--vo-provider", default="edge-tts", help="Nhà cung cấp giọng đọc")
    parser.add_argument("--video-provider", default="ffmpeg-local", help="Nhà cung cấp video shot")
    parser.add_argument("--dry-run", action="store_true", help="Chạy mô phỏng tạo đặc tả & QC, không render MP4 nặng")
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR, help="Thư mục xuất tạm cục bộ")
    args = parser.parse_args()

    res = run_render_pipeline(
        idea=args.idea,
        aspect_ratio=args.ratio,
        duration_seconds=args.duration,
        words_per_sec=args.wps,
        vo_provider=args.vo_provider,
        video_provider=args.video_provider,
        dry_run=args.dry_run,
        out_dir=args.out_dir,
    )
    print(json.dumps(res, indent=2, ensure_ascii=False))
    return 0 if res.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
