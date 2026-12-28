"""Agent 3: Production Agent — Automated Faceless Video Pipeline.

Pipeline:
1. Voiceover: Edge-TTS (vi-VN-NamMinhNeural / vi-VN-HoaiMyNeural) with offline synthesis fallback.
2. Subtitles: Faster-Whisper (when installed) -> Edge-TTS WordBoundary -> Proportional timing -> .SRT & styled .ASS.
3. Visuals: Pexels API fetcher (optional) + ComfyUI workflow JSON + Branded Pillow Kinetic Slide-Cards (XMasterAI TMĐ).
4. Rendering: FFmpeg with hardware-acceleration auto-detect (h264_nvenc -> h264_vaapi -> libx264),
   ambient background music mixed at ~10% volume with loudnorm + alimiter to guarantee zero audio clipping.
"""

from __future__ import annotations

import asyncio
import json
import math
import os
import shutil
import struct
import subprocess
import urllib.request
import wave
from pathlib import Path
from typing import List, Optional, Tuple
from PIL import Image, ImageDraw, ImageFont

from xmasterai_agency.agents.base import BaseAgent
from xmasterai_agency.models import ProductionOutput, ScriptOutput, VideoFormat


def _format_srt_time(seconds: float) -> str:
    ms = max(0, int(round(seconds * 1000)))
    h = ms // 3_600_000
    ms %= 3_600_000
    m = ms // 60_000
    ms %= 60_000
    s = ms // 1000
    ms %= 1000
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def _format_ass_time(seconds: float) -> str:
    cs = max(0, int(round(seconds * 100)))
    h = cs // 360_000
    cs %= 360_000
    m = cs // 6_000
    cs %= 6_000
    s = cs // 100
    cs %= 100
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"


def _find_vietnamese_font(bold: bool = False) -> Optional[str]:
    candidates = (
        [
            "/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        ]
        if bold
        else [
            "/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        ]
    )
    for path in candidates:
        if Path(path).exists():
            return path
    return None


def _wrap_text(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.ImageFont, max_width: int) -> List[str]:
    words = text.split()
    lines: List[str] = []
    current = ""
    for w in words:
        trial = f"{current} {w}".strip()
        bbox = draw.textbbox((0, 0), trial, font=font)
        if bbox[2] - bbox[0] <= max_width or not current:
            current = trial
        else:
            lines.append(current)
            current = w
    if current:
        lines.append(current)
    return lines


class ProductionAgent(BaseAgent):
    name = "ProductionAgent"
    role_description = (
        "Sản xuất video tự động (Faceless): Edge-TTS -> Faster-Whisper/.SRT/.ASS -> "
        "Pexels/ComfyUI/Slide -> FFmpeg (NVENC/VAAPI/libx264, nhạc nền ~10% chống vỡ tiếng)."
    )

    def run(
        self,
        script: ScriptOutput,
        output_dir: Optional[Path] = None,
        bgm_path: Optional[Path] = None,
        voice: Optional[str] = None,
        max_render_seconds: Optional[float] = None,
    ) -> ProductionOutput:
        out_dir = (output_dir or self.config.output_dir) / self.config.google_drive.folders.media_output / script.content_id
        out_dir.mkdir(parents=True, exist_ok=True)
        notes: List[str] = []

        selected_voice = voice or (
            self.config.production.tts_voice_female
            if script.video_format == VideoFormat.LONG_16_9
            else self.config.production.tts_voice_male
        )

        # 1. Generate Voiceover Audio via Edge-TTS (with graceful offline fallback)
        audio_path, word_timings, tts_engine = self._synthesize_voice(
            script.full_voiceover_text,
            out_dir / f"{script.content_id}_voice.mp3",
            selected_voice,
            notes,
            max_render_seconds=max_render_seconds,
        )

        duration = self._probe_duration(audio_path)
        if max_render_seconds and duration > max_render_seconds:
            duration = max_render_seconds

        # 2. Generate .SRT and styled .ASS subtitles (Faster-Whisper -> Edge-TTS WordBoundary -> Proportional)
        srt_path = out_dir / f"{script.content_id}.srt"
        ass_path = out_dir / f"{script.content_id}.ass"
        sub_cues, sub_engine = self._generate_subtitles(
            audio_path=audio_path,
            script=script,
            word_timings=word_timings,
            total_duration=duration,
            srt_path=srt_path,
            ass_path=ass_path,
            notes=notes,
        )
        _ = sub_cues  # cues already written to srt_path & ass_path

        # 3. Export ComfyUI workflow JSON & build visual slides (or fetch Pexels if API key configured)
        comfy_path = self._export_comfyui_workflow(script, out_dir / f"{script.content_id}_comfyui_workflow.json")
        res = (
            self.config.production.video.long_resolution
            if script.video_format == VideoFormat.LONG_16_9
            else self.config.production.video.short_resolution
        )
        slide_paths = self._generate_branded_slides(script, out_dir / "scenes", res)

        # Optional Pexels stock fetch hook
        if os.getenv("PEXELS_API_KEY"):
            pexels_img = self._try_fetch_pexels_image(script.seo.tags[0] if script.seo.tags else "technology", out_dir / "scenes")
            if pexels_img:
                notes.append(f"Fetched Pexels visual asset: {pexels_img.name}")

        # 4. Prepare royalty-free ambient BGM (use provided file or synthesize gentle ambient pad)
        resolved_bgm = bgm_path if (bgm_path and bgm_path.exists()) else self._synthesize_ambient_bgm(
            out_dir / f"{script.content_id}_bgm_cc0.wav",
            duration=max(duration + 1.0, 5.0),
        )

        # 5. Render final MP4 using FFmpeg (auto encoder: NVENC -> VAAPI -> libx264, BGM ~10% + loudnorm + alimiter)
        video_path = out_dir / f"{script.content_id}_final.mp4"
        encoder = self.detect_best_encoder()
        self._render_ffmpeg_video(
            slide_paths=slide_paths,
            audio_path=audio_path,
            bgm_path=resolved_bgm,
            ass_path=ass_path,
            output_mp4=video_path,
            duration=duration,
            resolution=res,
            encoder=encoder,
            bgm_volume=self.config.production.video.bgm_volume,
            notes=notes,
        )

        return ProductionOutput(
            content_id=script.content_id,
            video_format=script.video_format,
            tts_engine=tts_engine,
            tts_voice=selected_voice,
            subtitle_engine=sub_engine,
            ffmpeg_encoder=encoder,
            bgm_volume=self.config.production.video.bgm_volume,
            duration_seconds=round(duration, 2),
            audio_path=str(audio_path),
            srt_path=str(srt_path),
            ass_path=str(ass_path),
            video_path=str(video_path),
            comfyui_workflow_path=str(comfy_path),
            notes=notes,
        )

    def detect_best_encoder(self) -> str:
        """Detect available hardware encoder according to priority: NVENC -> VAAPI -> libx264."""
        env_override = os.getenv("FFMPEG_ENCODER", "auto").strip()
        if env_override and env_override != "auto":
            return env_override

        try:
            proc = subprocess.run(
                ["ffmpeg", "-hide_banner", "-encoders"],
                capture_output=True,
                text=True,
                timeout=10,
                check=False,
            )
            encoders_out = proc.stdout
        except Exception:
            return "libx264"

        for enc in self.config.production.video.encoder_priority:
            if enc == "h264_nvenc" and "h264_nvenc" in encoders_out and Path("/dev/nvidia0").exists():
                return "h264_nvenc"
            if enc == "h264_vaapi" and "h264_vaapi" in encoders_out and Path("/dev/dri/renderD128").exists():
                return "h264_vaapi"
            if enc == "libx264":
                return "libx264"
        return "libx264"

    def _synthesize_voice(
        self,
        text: str,
        target_mp3: Path,
        voice: str,
        notes: List[str],
        max_render_seconds: Optional[float] = None,
    ) -> Tuple[Path, List[Tuple[float, float, str]], str]:
        """Try Edge-TTS first; fall back cleanly to offline synthesized narration track if offline."""
        try:
            import edge_tts  # type: ignore

            word_timings: List[Tuple[float, float, str]] = []

            async def _run_tts() -> None:
                communicate = edge_tts.Communicate(
                    text=text,
                    voice=voice,
                    rate=self.config.production.tts_rate,
                )
                with target_mp3.open("wb") as audio_file:
                    async for chunk in communicate.stream():
                        if chunk["type"] == "audio":
                            audio_file.write(chunk["data"])
                        elif chunk["type"] == "WordBoundary":
                            start_s = chunk["offset"] / 10_000_000.0
                            dur_s = chunk["duration"] / 10_000_000.0
                            word_timings.append((start_s, start_s + dur_s, chunk["text"]))

            asyncio.run(_run_tts())
            if target_mp3.exists() and target_mp3.stat().st_size > 1024:
                notes.append(f"Edge-TTS succeeded with voice '{voice}' ({len(word_timings)} word boundaries).")
                return target_mp3, word_timings, "edge-tts"
        except Exception as exc:
            notes.append(f"Edge-TTS unavailable ({exc.__class__.__name__}); using offline voice-timing fallback.")

        # Offline fallback: synthesize clean soft voice-cadence WAV so FFmpeg pipeline still renders end-to-end
        fallback_wav = target_mp3.with_suffix(".wav")
        est_duration = max(8.0, min(max_render_seconds or 18.0, len(text.split()) / 2.6))
        self._synthesize_voice_placeholder_wav(fallback_wav, duration=est_duration)
        return fallback_wav, [], "offline-timing-fallback"

    def _synthesize_voice_placeholder_wav(self, out_wav: Path, duration: float = 12.0, sample_rate: int = 44100) -> Path:
        n_samples = int(duration * sample_rate)
        with wave.open(str(out_wav), "w") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(sample_rate)
            frames = bytearray()
            for i in range(n_samples):
                t = i / sample_rate
                # Gentle spoken-cadence envelope (soft warm tone so audio track is valid & non-clipping)
                env = 0.5 * (1.0 + math.sin(2 * math.pi * 1.8 * t)) * 0.18
                val = env * (0.6 * math.sin(2 * math.pi * 220 * t) + 0.4 * math.sin(2 * math.pi * 330 * t))
                frames += struct.pack("<h", int(max(-1.0, min(1.0, val)) * 32767))
            wf.writeframes(bytes(frames))
        return out_wav

    def _synthesize_ambient_bgm(self, out_wav: Path, duration: float = 15.0, sample_rate: int = 44100) -> Path:
        """Generate a clean CC0-safe ambient chord pad WAV for ~10% background music mixing."""
        n_samples = int(duration * sample_rate)
        chords = [
            (261.63, 329.63, 392.00),  # C major
            (220.00, 261.63, 329.63),  # A minor
            (174.61, 220.00, 261.63),  # F major
            (196.00, 246.94, 293.66),  # G major
        ]
        with wave.open(str(out_wav), "w") as wf:
            wf.setnchannels(2)
            wf.setsampwidth(2)
            wf.setframerate(sample_rate)
            frames = bytearray()
            for i in range(n_samples):
                t = i / sample_rate
                chord = chords[int(t // 4.0) % len(chords)]
                fade = min(1.0, t / 0.8, max(0.0, (duration - t) / 0.8))
                sample = sum(math.sin(2 * math.pi * f * t) for f in chord) / len(chord)
                s_int = int(max(-1.0, min(1.0, sample * 0.35 * fade)) * 32767)
                frames += struct.pack("<hh", s_int, s_int)
            wf.writeframes(bytes(frames))
        return out_wav

    def _probe_duration(self, media_path: Path) -> float:
        try:
            proc = subprocess.run(
                [
                    "ffprobe",
                    "-v",
                    "error",
                    "-show_entries",
                    "format=duration",
                    "-of",
                    "default=noprint_wrappers=1:nokey=1",
                    str(media_path),
                ],
                capture_output=True,
                text=True,
                timeout=10,
                check=False,
            )
            return max(3.0, float(proc.stdout.strip()))
        except Exception:
            return 12.0

    def _generate_subtitles(
        self,
        audio_path: Path,
        script: ScriptOutput,
        word_timings: List[Tuple[float, float, str]],
        total_duration: float,
        srt_path: Path,
        ass_path: Path,
        notes: List[str],
    ) -> Tuple[List[Tuple[float, float, str]], str]:
        cues: List[Tuple[float, float, str]] = []
        engine_used = "proportional-script-timing"

        # Option A: Faster-Whisper when explicitly available and audio is real speech
        if self.config.production.subtitle_engine in ("auto", "faster-whisper") and audio_path.suffix == ".mp3":
            try:
                from faster_whisper import WhisperModel  # type: ignore

                model = WhisperModel("small", device="cpu", compute_type="int8")
                segments, _ = model.transcribe(str(audio_path), language="vi", vad_filter=True)
                for seg in segments:
                    cues.append((seg.start, seg.end, seg.text.strip()))
                if cues:
                    engine_used = "faster-whisper"
                    notes.append(f"Generated {len(cues)} subtitle cues via Faster-Whisper.")
            except Exception:
                pass

        # Option B: Edge-TTS WordBoundary grouping (5-7 words per caption line for TikTok/Shorts readability)
        if not cues and word_timings:
            chunk_size = 6
            for i in range(0, len(word_timings), chunk_size):
                grp = word_timings[i : i + chunk_size]
                start_t = grp[0][0]
                end_t = max(grp[-1][1], start_t + 0.4)
                txt = " ".join(w[2] for w in grp).strip()
                if txt:
                    cues.append((start_t, end_t, txt))
            engine_used = "edge-tts-wordboundary"
            notes.append(f"Generated {len(cues)} millisecond-accurate subtitle cues via Edge-TTS WordBoundary.")

        # Option C: Proportional sentence chunking based on actual script sections
        if not cues:
            sentences = [
                s.strip()
                for sec in script.sections
                for s in sec.voiceover.replace("!", "!|").replace("?", "?|").replace(".", ".|").split("|")
                if s.strip()
            ]
            total_chars = max(1, sum(len(s) for s in sentences))
            cursor = 0.0
            for sent in sentences:
                seg_dur = total_duration * (len(sent) / total_chars)
                end_t = min(total_duration, cursor + max(seg_dur, 0.8))
                cues.append((cursor, end_t, sent))
                cursor = end_t
            notes.append(f"Generated {len(cues)} proportional subtitle cues from script sections.")

        # Write .SRT
        srt_lines: List[str] = []
        for idx, (st, en, txt) in enumerate(cues, 1):
            srt_lines.append(f"{idx}\n{_format_srt_time(st)} --> {_format_srt_time(en)}\n{txt}\n")
        srt_path.write_text("\n".join(srt_lines), encoding="utf-8")

        # Write styled .ASS (Safe-Zone positioned for 9:16 or 16:9 with Noto Sans Vietnamese)
        res_x, res_y = (
            self.config.production.video.long_resolution
            if script.video_format == VideoFormat.LONG_16_9
            else self.config.production.video.short_resolution
        )
        font_size = 54 if script.video_format == VideoFormat.SHORT_9_16 else 44
        margin_v = 340 if script.video_format == VideoFormat.SHORT_9_16 else 85

        ass_header = (
            "[Script Info]\n"
            f"Title: {script.content_id} - XMasterAI TMD\n"
            "ScriptType: v4.00+\n"
            f"PlayResX: {res_x}\n"
            f"PlayResY: {res_y}\n"
            "WrapStyle: 0\n\n"
            "[V4+ Styles]\n"
            "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, "
            "Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, "
            "Alignment, MarginL, MarginR, MarginV, Encoding\n"
            f"Style: Default,Noto Sans,{font_size},&H0003B7FF,&H00FFFFFF,&H001B130B,&H80000000,"
            f"-1,0,0,0,100,100,0,0,1,3,1,2,70,70,{margin_v},1\n\n"
            "[Events]\n"
            "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n"
        )
        ass_events = [
            f"Dialogue: 0,{_format_ass_time(st)},{_format_ass_time(en)},Default,,0,0,0,,{txt.replace(chr(10), ' ')}"
            for st, en, txt in cues
        ]
        ass_path.write_text(ass_header + "\n".join(ass_events) + "\n", encoding="utf-8")
        return cues, engine_used

    def _generate_branded_slides(
        self,
        script: ScriptOutput,
        scenes_dir: Path,
        resolution: Tuple[int, int],
    ) -> List[Path]:
        scenes_dir.mkdir(parents=True, exist_ok=True)
        w, h = resolution
        bold_font_path = _find_vietnamese_font(bold=True)
        reg_font_path = _find_vietnamese_font(bold=False)

        title_font = ImageFont.truetype(bold_font_path, 58 if w < h else 52) if bold_font_path else ImageFont.load_default()
        body_font = ImageFont.truetype(reg_font_path, 40 if w < h else 36) if reg_font_path else ImageFont.load_default()
        badge_font = ImageFont.truetype(bold_font_path, 30) if bold_font_path else ImageFont.load_default()

        slide_paths: List[Path] = []
        for idx, sec in enumerate(script.sections, 1):
            img = Image.new("RGB", (w, h), color=(11, 19, 43))  # Deep Navy #0B132B
            draw = ImageDraw.Draw(img)

            # Accent top bar & modern card frame
            draw.rectangle([(0, 0), (w, 16)], fill=(0, 212, 255))  # Cyan #00D4FF
            pad_x = 70
            card_top = 140 if w < h else 110
            card_bottom = h - (480 if w < h else 200)
            draw.rounded_rectangle(
                [(pad_x, card_top), (w - pad_x, card_bottom)],
                radius=28,
                fill=(28, 37, 65),  # Slate Blue #1C2541
                outline=(0, 212, 255),
                width=3,
            )

            # Brand header badge
            draw.text((pad_x, 60), f"XMASTERAI TMĐ  ·  {script.platform.value.upper()}", fill=(0, 212, 255), font=badge_font)
            draw.text((w - pad_x - 160, 60), f"{idx}/{len(script.sections)}", fill=(255, 183, 3), font=badge_font)

            # Section label
            y = card_top + 45
            draw.text((pad_x + 40, y), sec.section_name.upper(), fill=(255, 183, 3), font=badge_font)
            y += 65

            # Main headline (on-screen text)
            headline_lines = _wrap_text(draw, sec.on_screen_text, title_font, w - 2 * pad_x - 80)
            for ln in headline_lines[:4]:
                draw.text((pad_x + 40, y), ln, fill=(248, 250, 252), font=title_font)
                y += 74

            y += 28
            draw.line([(pad_x + 40, y), (w - pad_x - 40, y)], fill=(0, 212, 255), width=2)
            y += 35

            # Summary excerpt of voiceover
            body_lines = _wrap_text(draw, sec.voiceover, body_font, w - 2 * pad_x - 80)
            for ln in body_lines[:6]:
                if y > card_bottom - 90:
                    break
                draw.text((pad_x + 40, y), ln, fill=(203, 213, 225), font=body_font)
                y += 54

            # Footer slogan
            draw.text(
                (pad_x, h - 85),
                "Con đường làm chủ · Thực học - Thực hành AI mở rộng · thaydiep.pro",
                fill=(148, 163, 184),
                font=badge_font,
            )

            out_img = scenes_dir / f"scene_{idx:02d}.png"
            img.save(out_img)
            slide_paths.append(out_img)
        return slide_paths

    def _try_fetch_pexels_image(self, query: str, dest_dir: Path) -> Optional[Path]:
        api_key = os.getenv("PEXELS_API_KEY", "").strip()
        if not api_key:
            return None
        try:
            url = f"https://api.pexels.com/v1/search?query={urllib.request.quote(query)}&per_page=1"
            req = urllib.request.Request(url, headers={"Authorization": api_key})
            with urllib.request.urlopen(req, timeout=15) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                photos = data.get("photos", [])
                if photos:
                    img_url = photos[0]["src"]["large"]
                    out = dest_dir / "pexels_broll.jpg"
                    urllib.request.urlretrieve(img_url, out)
                    return out
        except Exception:
            return None
        return None

    def _export_comfyui_workflow(self, script: ScriptOutput, out_path: Path) -> Path:
        workflow = {
            "meta": {
                "project": "XMasterAI TMĐ Social Media Agency",
                "content_id": script.content_id,
                "format": script.video_format.value,
                "positive_prompt": (
                    f"Clean futuristic Vietnamese tech education illustration for '{script.seo.selected_title}', "
                    "deep navy background #0B132B, glowing cyan #00D4FF and warm amber #FFB703 accents, "
                    "minimalist modern studio lighting, crisp 4k editorial style, no watermark, no garbled text"
                ),
                "negative_prompt": "blurry, watermark, logo, distorted text, lowres, oversaturated",
            },
            "nodes": [
                {"id": 1, "type": "CheckpointLoaderSimple", "widgets_values": ["flux1-schnell-fp8.safetensors"]},
                {"id": 2, "type": "EmptyLatentImage", "widgets_values": [1080, 1920, 1] if script.video_format == VideoFormat.SHORT_9_16 else [1920, 1080, 1]},
                {"id": 3, "type": "KSampler", "widgets_values": [42, "fixed", 4, 1.0, "euler", "simple", 1.0]},
                {"id": 4, "type": "SaveImage", "widgets_values": [f"XMasterAI_{script.content_id}"]},
            ],
        }
        out_path.write_text(json.dumps(workflow, indent=2, ensure_ascii=False), encoding="utf-8")
        return out_path

    def _render_ffmpeg_video(
        self,
        slide_paths: List[Path],
        audio_path: Path,
        bgm_path: Path,
        ass_path: Path,
        output_mp4: Path,
        duration: float,
        resolution: Tuple[int, int],
        encoder: str,
        bgm_volume: float,
        notes: List[str],
    ) -> None:
        if not shutil.which("ffmpeg"):
            raise RuntimeError("FFmpeg is not installed on PATH.")

        # Build concat demuxer file so slides span full audio duration cleanly
        concat_file = output_mp4.parent / "slides_concat.txt"
        per_slide = max(1.2, duration / max(len(slide_paths), 1))
        lines: List[str] = []
        for sp in slide_paths:
            lines.append(f"file '{sp.resolve()}'")
            lines.append(f"duration {per_slide:.3f}")
        lines.append(f"file '{slide_paths[-1].resolve()}'")
        concat_file.write_text("\n".join(lines) + "\n", encoding="utf-8")

        w, h = resolution
        # Escape path for FFmpeg ass filter
        ass_escaped = str(ass_path.resolve()).replace("\\", "/").replace(":", "\\:")

        video_filter = (
            f"scale={w}:{h}:force_original_aspect_ratio=decrease,"
            f"pad={w}:{h}:(ow-iw)/2:(oh-ih)/2:color=#0B132B,"
            f"fps={self.config.production.video.fps},"
            f"ass='{ass_escaped}',format=yuv420p"
        )
        # Audio mastering:
        # [1:a] voice -> loudnorm (-16 LUFS)
        # [2:a] bgm -> volume=0.10 (~10%) -> mixed with voice -> alimiter (zero clipping / không vỡ tiếng)
        audio_filter = (
            f"[1:a]loudnorm=I={self.config.production.video.loudnorm_target_i}:TP=-1.5:LRA=11[vo];"
            f"[2:a]volume={bgm_volume:.2f}[bgm];"
            "[vo][bgm]amix=inputs=2:duration=first:dropout_transition=2:normalize=0,"
            "alimiter=limit=0.95:level=disabled[aout]"
        )

        def _build_cmd(use_encoder: str) -> List[str]:
            enc_args: List[str]
            if use_encoder == "h264_nvenc":
                enc_args = ["-c:v", "h264_nvenc", "-preset", "p4", "-cq", str(self.config.production.video.crf)]
            elif use_encoder == "h264_vaapi":
                enc_args = ["-vaapi_device", "/dev/dri/renderD128", "-c:v", "h264_vaapi", "-qp", str(self.config.production.video.crf)]
            else:
                enc_args = [
                    "-c:v",
                    "libx264",
                    "-preset",
                    self.config.production.video.preset,
                    "-crf",
                    str(self.config.production.video.crf),
                ]

            return [
                "ffmpeg",
                "-y",
                "-f",
                "concat",
                "-safe",
                "0",
                "-i",
                str(concat_file),
                "-i",
                str(audio_path),
                "-stream_loop",
                "-1",
                "-i",
                str(bgm_path),
                "-t",
                f"{duration:.2f}",
                "-filter_complex",
                f"[0:v]{video_filter}[vout];{audio_filter}",
                "-map",
                "[vout]",
                "-map",
                "[aout]",
                *enc_args,
                "-c:a",
                "aac",
                "-b:a",
                self.config.production.video.audio_bitrate,
                "-movflags",
                "+faststart",
                str(output_mp4),
            ]

        cmd = _build_cmd(encoder)
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=240, check=False)
        if proc.returncode != 0 and encoder != "libx264":
            notes.append(f"Hardware encoder {encoder} failed; falling back to libx264.")
            proc = subprocess.run(_build_cmd("libx264"), capture_output=True, text=True, timeout=240, check=False)
        if proc.returncode != 0:
            raise RuntimeError(f"FFmpeg render failed: {proc.stderr[-800:]}")
        notes.append(f"Rendered MP4 ({w}x{h}, {duration:.1f}s) with {encoder} and BGM at {int(bgm_volume*100)}%.")

    def summarize_result(self, result: ProductionOutput) -> str:
        return (
            f"Produced {result.content_id} ({result.duration_seconds}s, {result.tts_engine}, "
            f"{result.subtitle_engine}, {result.ffmpeg_encoder})."
        )
