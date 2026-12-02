"""
Phase 3: Vertical Shorts Formatter (faster-whisper + ASS Word-Level Captions + Pillow Hook Banner)
Converts any input aspect ratio (16:9, 4:3, 21:9, 9:16) to 1080x1920 30fps CFR H.264/AAC MP4
without zoompan distortion, missing-glyph emoji boxes, or shell escaping bugs.
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
import threading
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFont

from core import config as core_config
from core import db as core_db
from core.logging_setup import setup_logging
from core.paths import get_assets_fonts_dir, get_shorts_dir, sanitize_filename

log = setup_logging("formatter")

_WHISPER_LOCK = threading.Lock()
_WHISPER_SINGLETON: dict[str, Any] = {"key": None, "model": None}

_EMOJI_STRIP_RE = re.compile(r"[^\x20-\x7E]+")


def strip_unsupported_glyphs(text: str) -> str:
    """Keep clean ASCII/printable text so bundled DejaVuSans never renders missing-glyph boxes."""
    cleaned = _EMOJI_STRIP_RE.sub(" ", text or "").strip()
    return " ".join(cleaned.split())


def get_bundled_font_path(bold: bool = True) -> Path:
    fonts_dir = get_assets_fonts_dir()
    candidate = fonts_dir / ("DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf")
    if candidate.exists():
        return candidate
    fallback = fonts_dir / "DejaVuSans.ttf"
    if fallback.exists():
        return fallback
    raise FileNotFoundError(f"Bundled open-license font missing from {fonts_dir}")


def get_whisper_model(model_size: str | None = None):
    """Load faster-whisper WhisperModel once per process (singleton, CUDA auto-detect, CPU int8)."""
    from faster_whisper import WhisperModel

    s = core_config.get_settings()
    size = model_size or s.whisper_model_size or "base"

    device = "cpu"
    compute_type = "int8"
    try:
        import ctranslate2

        if ctranslate2.get_cuda_device_count() > 0:
            device = "cuda"
            compute_type = "float16"
    except Exception:
        pass

    key = (size, device, compute_type)
    with _WHISPER_LOCK:
        if _WHISPER_SINGLETON["key"] != key or _WHISPER_SINGLETON["model"] is None:
            log.info("Loading faster-whisper singleton model=%s device=%s compute=%s", size, device, compute_type)
            _WHISPER_SINGLETON["model"] = WhisperModel(size, device=device, compute_type=compute_type)
            _WHISPER_SINGLETON["key"] = key
        return _WHISPER_SINGLETON["model"]


def transcribe_audio(video_path: str) -> list[dict[str, Any]]:
    """Transcribe audio via faster-whisper with word_timestamps=True."""
    try:
        model = get_whisper_model()
        segments_iter, _info = model.transcribe(
            video_path,
            word_timestamps=True,
            vad_filter=True,
            condition_on_previous_text=False,
        )
        segments: list[dict[str, Any]] = []
        for seg in segments_iter:
            text = (seg.text or "").strip()
            if not text or not any(c.isalnum() for c in text):
                continue
            words_list = []
            for w in (getattr(seg, "words", None) or []):
                w_txt = (getattr(w, "word", "") or "").strip()
                if w_txt:
                    words_list.append(
                        {
                            "word": w_txt,
                            "start": float(getattr(w, "start", seg.start)),
                            "end": float(getattr(w, "end", seg.end)),
                        }
                    )
            segments.append(
                {
                    "start": float(seg.start),
                    "end": float(seg.end),
                    "text": text,
                    "words": words_list,
                }
            )
        log.info("Transcribed %d segment(s) with word timestamps.", len(segments))
        return segments
    except Exception as exc:
        log.warning("faster-whisper transcription skipped: %s", exc)
        return []


def generate_hook_title(segments: list[dict[str, Any]]) -> str:
    """Generate clean ASCII hook headline without emojis that could render as missing glyphs."""
    curated = [
        "WAIT FOR THE END",
        "HE WAS NOT READY FOR THIS",
        "HOW DID HE SURVIVE THIS?!",
        "WATCH HIS REACTION",
        "MOST INSANE MOMENT",
        "NOBODY SAW THIS COMING",
    ]
    if segments:
        intro = " ".join(str(s.get("text", "")) for s in segments[:3]).lower()
        if any(w in intro for w in ("what", "no way", "oh my god", "bro", "look")):
            return "NO WAY HE DID THIS"
        if any(w in intro for w in ("kill", "die", "cops", "police", "clutch")):
            return "INSANE CLUTCH MOMENT"
        if any(w in intro for w in ("car", "drive", "fast", "plane", "jump")):
            return "CRAZIEST STUNT EVER"
    return curated[len(segments) % len(curated)]


def _ass_timestamp(sec: float) -> str:
    sec = max(0.0, sec)
    h = int(sec // 3600)
    m = int((sec % 3600) // 60)
    s = int(sec % 60)
    cs = int(round((sec - int(sec)) * 100))
    if cs >= 100:
        s += 1
        cs -= 100
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"


def _ass_escape(text: str) -> str:
    return text.replace("\\", "").replace("{", "(").replace("}", ")")


def segments_to_ass(
    segments: list[dict[str, Any]],
    style_name: str = "MrBeast Neon Yellow",
    max_words_per_cue: int = 4,
    width: int = 1080,
    height: int = 1920,
    font_size: int = 40,
    margin_v: int = 260,
) -> str:
    """Generate ASS subtitle document with word-level \\k karaoke highlighting and max 4 words/cue."""
    style = core_config.SUBTITLE_STYLES.get(style_name, core_config.SUBTITLE_STYLES["MrBeast Neon Yellow"])
    primary = style["PrimaryColour"]
    secondary = style.get("HighlightColour", "&H00FFFFFF")
    outline_col = style["OutlineColour"]
    outline = style["Outline"]
    shadow = style["Shadow"]

    header = "\n".join(
        [
            "[Script Info]",
            "ScriptType: v4.00+",
            f"PlayResX: {width}",
            f"PlayResY: {height}",
            "ScaledBorderAndShadow: yes",
            "",
            "[V4+ Styles]",
            "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, "
            "Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, "
            "Alignment, MarginL, MarginR, MarginV, Encoding",
            f"Style: Default,DejaVu Sans,{font_size},{primary},{secondary},{outline_col},&H80000000,"
            f"-1,0,0,0,100,100,0,0,1,{outline},{shadow},2,40,40,{margin_v},1",
            "",
            "[Events]",
            "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
        ]
    )

    events: list[str] = []
    for seg in segments:
        words = seg.get("words") or []
        if not words:
            raw_words = str(seg.get("text", "")).split()
            if not raw_words:
                continue
            seg_start = float(seg.get("start", 0.0))
            seg_end = max(seg_start + 0.4, float(seg.get("end", seg_start + 0.4)))
            step = (seg_end - seg_start) / len(raw_words)
            words = [
                {"word": w, "start": seg_start + i * step, "end": seg_start + (i + 1) * step}
                for i, w in enumerate(raw_words)
            ]

        for i in range(0, len(words), max_words_per_cue):
            chunk = words[i : i + max_words_per_cue]
            c_start = float(chunk[0]["start"])
            c_end = max(c_start + 0.15, float(chunk[-1]["end"]))
            parts: list[str] = []
            for w in chunk:
                dur_cs = max(5, int(round((float(w["end"]) - float(w["start"])) * 100)))
                word_txt = _ass_escape(strip_unsupported_glyphs(str(w["word"])) or str(w["word"]))
                parts.append(f"{{\\kf{dur_cs}}}{word_txt}")
            events.append(f"Dialogue: 0,{_ass_timestamp(c_start)},{_ass_timestamp(c_end)},Default,,0,0,0,,{' '.join(parts)}")

    return header + "\n" + "\n".join(events) + "\n"


def render_text_banner_png(
    text: str,
    out_png: Path,
    width: int = 1080,
    height: int = 150,
    font_size: int = 44,
    text_color: tuple[int, int, int, int] = (255, 224, 50, 255),
    bg_color: tuple[int, int, int, int] = (10, 8, 18, 210),
    border_color: tuple[int, int, int, int] = (124, 77, 255, 230),
    draw_box: bool = True,
) -> Path:
    """Render crisp transparent PNG overlay via Pillow + bundled DejaVuSans-Bold.ttf."""
    clean = strip_unsupported_glyphs(text) or "HIGHLIGHT"
    font_path = get_bundled_font_path(bold=True)
    font = ImageFont.truetype(str(font_path), font_size)

    img = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    if draw_box:
        pad_x = 40
        draw.rounded_rectangle(
            [(pad_x, 10), (width - pad_x, height - 10)],
            radius=22,
            fill=bg_color,
            outline=border_color,
            width=3,
        )

    bbox = draw.textbbox((0, 0), clean, font=font)
    tw = bbox[2] - bbox[0]
    th = bbox[3] - bbox[1]
    while tw > width - 120 and font_size > 20:
        font_size -= 2
        font = ImageFont.truetype(str(font_path), font_size)
        bbox = draw.textbbox((0, 0), clean, font=font)
        tw = bbox[2] - bbox[0]
        th = bbox[3] - bbox[1]

    tx = (width - tw) // 2
    ty = (height - th) // 2 - bbox[1]
    draw.text((tx + 2, ty + 2), clean, font=font, fill=(0, 0, 0, 220))
    draw.text((tx, ty), clean, font=font, fill=text_color)

    out_png.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_png, format="PNG")
    return out_png


def probe_video_stream(video_path: str) -> dict[str, Any]:
    """Probe input video resolution and audio stream existence via ffprobe."""
    cmd = [
        "ffprobe",
        "-v",
        "error",
        "-show_entries",
        "stream=codec_type,width,height",
        "-show_entries",
        "format=duration",
        "-of",
        "json",
        video_path,
    ]
    res = subprocess.run(cmd, capture_output=True, text=True)
    width, height, has_audio, duration = 1920, 1080, True, 0.0
    if res.returncode == 0 and res.stdout.strip():
        try:
            payload = json.loads(res.stdout)
            duration = float(payload.get("format", {}).get("duration") or 0.0)
            audio_found = False
            for st in payload.get("streams", []):
                if st.get("codec_type") == "video" and st.get("width") and st.get("height"):
                    width = int(st["width"])
                    height = int(st["height"])
                elif st.get("codec_type") == "audio":
                    audio_found = True
            has_audio = audio_found
        except (ValueError, TypeError):
            pass
    return {"width": width, "height": height, "has_audio": has_audio, "duration": duration}


def _even(val: float) -> int:
    iv = max(2, int(round(val)))
    return iv if iv % 2 == 0 else iv - 1


def compute_foreground_dimensions(src_w: int, src_h: int, target_w: int = 1080, target_h: int = 1920) -> tuple[int, int]:
    """Compute even-pixel aspect-ratio-preserving dimensions inside (target_w, target_h)."""
    src_w = max(2, src_w)
    src_h = max(2, src_h)
    scale = min(target_w / src_w, target_h / src_h)
    return _even(src_w * scale), _even(src_h * scale)


def get_corner_crop_filter(corner: str) -> str:
    if corner == "bottom-left":
        return "crop=w=iw*0.36:h=ih*0.48:x=0:y=ih*0.52"
    if corner == "top-left":
        return "crop=w=iw*0.36:h=ih*0.48:x=0:y=0"
    if corner == "top-right":
        return "crop=w=iw*0.36:h=ih*0.48:x=iw*0.64:y=0"
    return "crop=w=iw*0.36:h=ih*0.48:x=iw*0.64:y=ih*0.52"


def escape_ffmpeg_filter_path(path: str) -> str:
    """Escape path safely for FFmpeg subtitles/ass filter on Windows and POSIX."""
    p = path.replace("\\", "/")
    p = p.replace(":", "\\:")
    p = p.replace("'", "\\'")
    return p


def build_ffmpeg_filter(
    src_width: int,
    src_height: int,
    has_audio: bool = True,
    has_subtitles: bool = False,
    ass_filename: str | None = None,
    has_hook_png: bool = False,
    has_watermark_png: bool = False,
    layout: str = "blurred",
    corner: str = "bottom-right",
    enable_zoom: bool = True,
    target_w: int = 1080,
    target_h: int = 1920,
) -> tuple[str, str, str | None]:
    """
    Build aspect-safe FFmpeg filter graph using eval=frame scale+crop (no zoompan)
    and Pillow transparent PNG overlays for hook banner and watermark.
    """
    fg_w, fg_h = compute_foreground_dimensions(src_width, src_height, target_w, target_h)

    if layout in {"stacked_cam_top", "stacked_cam_bot"}:
        cam_crop = get_corner_crop_filter(corner)
        cam_h = 800
        game_h = target_h - cam_h
        if layout == "stacked_cam_top":
            base_layout = (
                f"[0:v]split=2[cam_in][game_in];"
                f"[cam_in]{cam_crop},scale={target_w}:{cam_h}:force_original_aspect_ratio=increase,"
                f"crop={target_w}:{cam_h}[top_cam];"
                f"[game_in]scale={target_w}:{game_h}:force_original_aspect_ratio=increase,"
                f"crop={target_w}:{game_h}[bot_game];"
                f"[top_cam][bot_game]vstack=inputs=2[merged]"
            )
        else:
            base_layout = (
                f"[0:v]split=2[cam_in][game_in];"
                f"[cam_in]{cam_crop},scale={target_w}:{cam_h}:force_original_aspect_ratio=increase,"
                f"crop={target_w}:{cam_h}[bot_cam];"
                f"[game_in]scale={target_w}:{game_h}:force_original_aspect_ratio=increase,"
                f"crop={target_w}:{game_h}[top_game];"
                f"[top_game][bot_cam]vstack=inputs=2[merged]"
            )
    else:
        bg = (
            f"[0:v]scale={target_w}:{target_h}:force_original_aspect_ratio=increase,"
            f"crop={target_w}:{target_h},boxblur=20:5[bg]"
        )
        if enable_zoom:
            fg = (
                f"[0:v]scale=w='trunc({fg_w}*(1+0.14*between(t,4.5,8.5))/2)*2':h=-2:eval=frame,"
                f"crop=w={fg_w}:h={fg_h}:x='(iw-ow)/2':y='(ih-oh)/2'[fg]"
            )
        else:
            fg = f"[0:v]scale={fg_w}:{fg_h}[fg]"
        base_layout = f"{bg};{fg};[bg][fg]overlay=(W-w)/2:(H-h)/2[merged]"

    chains = [base_layout]
    curr_label = "[merged]"
    next_input_idx = 1

    if has_hook_png:
        hook_idx = next_input_idx
        next_input_idx += 1
        chains.append(f"{curr_label}[{hook_idx}:v]overlay=0:150:enable='between(t,0,3.5)'[hooked]")
        curr_label = "[hooked]"

    if has_watermark_png:
        wm_idx = next_input_idx
        next_input_idx += 1
        chains.append(f"{curr_label}[{wm_idx}:v]overlay=W-w-30:H-h-70[watermarked]")
        curr_label = "[watermarked]"

    if has_subtitles and ass_filename:
        esc = escape_ffmpeg_filter_path(ass_filename)
        chains.append(f"{curr_label}ass='{esc}'[vout]")
        curr_label = "[vout]"

    audio_map: str | None = None
    if has_audio:
        chains.append("[0:a]aresample=async=1:first_pts=0,asetpts=PTS-STARTPTS[aout]")
        audio_map = "[aout]"

    return ";".join(chains), curr_label, audio_map


def format_as_short(
    clip_path: str,
    layout_override: str | None = None,
    corner_override: str | None = None,
    subtitle_style_override: str | None = None,
    hook_override: str | None = None,
    zoom_enabled: bool | None = None,
    auto_upload: bool | None = None,
    job_id: int | None = None,
    raw_path: str | None = None,
    score: float = 0.0,
    start_sec: float = 0.0,
    end_sec: float = 0.0,
) -> str | None:
    """Format a clip into 1080x1920 30fps CFR Short with ASS captions & Pillow PNG overlays."""
    s = core_config.get_settings()
    shorts_dir = get_shorts_dir()
    shorts_dir.mkdir(parents=True, exist_ok=True)

    src_p = Path(clip_path)
    parent_name = src_p.parent.name
    stem_part = sanitize_filename(src_p.stem, max_len=40)
    if parent_name.endswith("_clips"):
        prefix = sanitize_filename(parent_name[:-6], max_len=30)
        base = f"{prefix}_{stem_part}"
    elif job_id is not None:
        base = f"job{job_id}_{stem_part}"
    else:
        base = stem_part
    short_path = shorts_dir / f"{base}_SHORT.mp4"
    ass_path = shorts_dir / f"{base}.ass"
    hook_png = shorts_dir / f"{base}_hook.png"
    wm_png = shorts_dir / f"{base}_wm.png"

    meta = probe_video_stream(clip_path)
    segments = transcribe_audio(clip_path) if (s.use_auto_captions and meta["has_audio"]) else []

    hook_text = strip_unsupported_glyphs(hook_override) if hook_override else generate_hook_title(segments)
    sub_style = subtitle_style_override or s.active_subtitle_style

    has_ass = False
    if segments:
        ass_content = segments_to_ass(
            segments,
            style_name=sub_style,
            width=s.output_width,
            height=s.output_height,
            font_size=s.caption_font_size,
            margin_v=s.caption_margin_v,
        )
        ass_path.write_text(ass_content, encoding="utf-8")
        has_ass = True

    has_hook = False
    if hook_text:
        render_text_banner_png(hook_text, hook_png, width=s.output_width, height=140, font_size=44, draw_box=True)
        has_hook = True

    has_wm = False
    wm_txt = strip_unsupported_glyphs(s.watermark_text)
    if wm_txt:
        render_text_banner_png(
            wm_txt,
            wm_png,
            width=420,
            height=64,
            font_size=30,
            text_color=(245, 245, 255, 220),
            draw_box=False,
        )
        has_wm = True

    filter_complex, video_map, audio_map = build_ffmpeg_filter(
        src_width=meta["width"],
        src_height=meta["height"],
        has_audio=meta["has_audio"],
        has_subtitles=has_ass,
        ass_filename=ass_path.name if has_ass else None,
        has_hook_png=has_hook,
        has_watermark_png=has_wm,
        layout=layout_override or s.layout_mode,
        corner=corner_override or s.facecam_corner,
        enable_zoom=s.zoom_enabled if zoom_enabled is None else zoom_enabled,
        target_w=s.output_width,
        target_h=s.output_height,
    )

    cmd: list[str] = ["ffmpeg", "-y", "-i", str(Path(clip_path).resolve())]
    if has_hook:
        cmd.extend(["-i", hook_png.name])
    if has_wm:
        cmd.extend(["-i", wm_png.name])

    cmd.extend(["-filter_complex", filter_complex, "-map", video_map])
    if audio_map:
        cmd.extend(["-map", audio_map, "-c:a", "aac", "-b:a", "192k"])
    else:
        cmd.append("-an")

    cmd.extend(
        [
            "-c:v",
            "libx264",
            "-preset",
            "veryfast",
            "-threads",
            "0",
            "-b:v",
            s.output_bitrate,
            "-maxrate",
            s.output_bitrate,
            "-bufsize",
            "10M",
            "-r",
            str(s.output_fps),
            "-fps_mode",
            "cfr",
            "-movflags",
            "+faststart",
            "-pix_fmt",
            "yuv420p",
            short_path.name,
        ]
    )

    log.info("Rendering Short: %s", short_path)
    res = subprocess.run(cmd, cwd=str(shorts_dir), capture_output=True, text=True)

    # Prune helper overlay PNGs after render
    for tmp in (hook_png, wm_png):
        tmp.unlink(missing_ok=True)

    if res.returncode != 0 or not short_path.exists():
        log.error("FFmpeg format failed: %s", (res.stderr or "")[-400:])
        return None

    clip_id = core_db.record_clip(
        path=str(short_path),
        job_id=job_id,
        raw_path=raw_path or clip_path,
        score=score,
        start=start_sec,
        end=end_sec,
        hook_text=hook_text,
    )

    should_upload = s.auto_upload_immediately if auto_upload is None else bool(auto_upload)
    if should_upload:
        core_db.queue_upload(clip_id, privacy=s.privacy_status)

    log.info("Short ready: %s (clip_id=%d)", short_path, clip_id)
    return str(short_path)


if __name__ == "__main__":
    if len(sys.argv) > 1:
        format_as_short(sys.argv[1])
