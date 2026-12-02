"""
Shorts Formatter (Enhanced with OpenShorts AI Features & Multi-Layouts)
Converts raw 16:9 clips into viral YouTube Shorts format (9:16, 1080x1920) with:
1. Dynamic Punch-In Zoom beats on peak reactions (retention booster)
2. Viral Hook Headline overlay for the first 3.5 seconds
3. High-retention bold subtitles (MrBeast Neon Yellow, Crisp White, Cyber Cyan)
4. Multi-layout engine:
   - Centered 16:9 gameplay + blurred dynamic background
   - Stacked layout: Streamer facecam (top) + Full gameplay (bottom)
5. Frame-accurate audio/video synchronization
"""

import os
import subprocess
import json
import logging
from pathlib import Path

from config import (
    OUTPUT_WIDTH, OUTPUT_HEIGHT, OUTPUT_FPS, OUTPUT_BITRATE,
    SHORTS_DIR, WATERMARK_TEXT, CAPTION_FONT_SIZE,
    CAPTION_MARGIN_V, USE_AUTO_CAPTIONS, CHANNEL_NAME,
    LAYOUT_MODE, FACECAM_CORNER, SUBTITLE_STYLES, ACTIVE_SUBTITLE_STYLE
)

import sys
log = logging.getLogger(__name__)
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [FORMATTER] %(message)s",
    handlers=[logging.FileHandler("clipbot.log", encoding="utf-8"), logging.StreamHandler(sys.stdout)]
)

Path(SHORTS_DIR).mkdir(exist_ok=True)


def transcribe_audio(video_path: str) -> list[dict]:
    """
    Use OpenAI Whisper to transcribe audio and get timestamps.
    Returns list of clean {start, end, text} segments.
    """
    try:
        import whisper
        log.info(f"Transcribing audio with Whisper: {video_path}")
        model = whisper.load_model("base")
        result = model.transcribe(
            video_path,
            word_timestamps=False,
            condition_on_previous_text=False,
            fp16=False
        )

        segments = []
        for seg in result.get("segments", []):
            text = seg.get("text", "").strip()
            if text and any(c.isalnum() for c in text):
                segments.append({
                    "start": seg["start"],
                    "end": seg["end"],
                    "text": text
                })

        log.info(f"Transcribed {len(segments)} dialogue segments")
        return segments
    except ImportError:
        log.warning("Whisper not installed. Skipping captions. Run: pip install openai-whisper")
        return []
    except Exception as e:
        log.warning(f"Transcription failed: {e}")
        return []


def generate_hook_title(segments: list[dict]) -> str:
    """
    Generate a punchy, viral hook headline based on transcribed dialogue or high energy.
    Displayed as a high-contrast banner at the top for the first 3.5s to maximize viewer retention.
    """
    curated_hooks = [
        "WAIT FOR THE END 💀",
        "BRO REGRETTED THIS IMMEDIATELY 😭",
        "HE WAS NOT READY FOR THIS 🔥",
        "HOW DID HE SURVIVE THIS?! 😱",
        "MOST INSANE MOMENT 🤯",
        "WATCH HIS REACTION CAREFULLY 😂",
        "YOU WON'T BELIEVE WHAT HAPPENS NEXT 💀",
        "HE ACTUALLY PULLED IT OFF 🏎️",
    ]

    if segments:
        full_intro = " ".join(s.get("text", "") for s in segments[:3]).lower()
        if any(w in full_intro for w in ["what", "no way", "oh my god", "bro", "look"]):
            return "NO WAY HE DID THIS... 💀"
        elif any(w in full_intro for w in ["kill", "die", "dead", "cops", "police", "arrest"]):
            return "THE POLICE ESCAPE WAS INSANE 🚨"
        elif any(w in full_intro for w in ["car", "drive", "fast", "speed", "plane", "helicopter"]):
            return "THE CRAZIEST STUNT EVER 🏎️"
        elif any(w in full_intro for w in ["money", "rich", "rob", "heist"]):
            return "GREATEST HEIST MOMENT EVER 💰"

    # Deterministic rotation based on segment count
    idx = len(segments) % len(curated_hooks)
    return curated_hooks[idx]


def segments_to_srt(segments: list[dict], max_words_per_line: int = 4) -> str:
    """
    Convert transcription segments to clean, bite-sized SRT subtitle format.
    Splits long sentences into natural 3-4 word lines so text is dynamic, punchy, and modern.
    """
    def fmt_time(seconds: float) -> str:
        h = int(seconds // 3600)
        m = int((seconds % 3600) // 60)
        s = int(seconds % 60)
        ms = int((seconds % 1) * 1000)
        return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"

    chunks = []
    for seg in segments:
        text = seg.get("text", "").strip()
        if not text:
            continue

        words = text.split()
        if len(words) <= max_words_per_line:
            chunks.append(seg)
        else:
            duration = max(0.5, seg["end"] - seg["start"])
            n = (len(words) + max_words_per_line - 1) // max_words_per_line
            step = duration / n
            for i in range(n):
                sub_words = words[i * max_words_per_line : (i + 1) * max_words_per_line]
                chunks.append({
                    "start": seg["start"] + i * step,
                    "end": seg["start"] + (i + 1) * step,
                    "text": " ".join(sub_words)
                })

    lines = []
    for i, seg in enumerate(chunks, 1):
        lines.append(str(i))
        lines.append(f"{fmt_time(seg['start'])} --> {fmt_time(seg['end'])}")
        lines.append(seg["text"])
        lines.append("")

    return "\n".join(lines)


def get_corner_crop_filter(corner: str) -> str:
    """Return FFmpeg crop expression for streamer facecam inset."""
    if corner == "bottom-right":
        return "crop=w=iw*0.36:h=ih*0.48:x=iw*0.64:y=ih*0.52"
    elif corner == "bottom-left":
        return "crop=w=iw*0.36:h=ih*0.48:x=0:y=ih*0.52"
    elif corner == "top-left":
        return "crop=w=iw*0.36:h=ih*0.48:x=0:y=0"
    elif corner == "top-right":
        return "crop=w=iw*0.36:h=ih*0.48:x=iw*0.64:y=0"
    else:  # default bottom-right
        return "crop=w=iw*0.36:h=ih*0.48:x=iw*0.64:y=ih*0.52"


def build_ffmpeg_filter(
    has_subtitles: bool,
    srt_path: str = None,
    hook_text: str = None,
    layout: str = None,
    corner: str = None,
    subtitle_style: str = None,
    enable_zoom: bool = True
) -> tuple[str, str, str]:
    """
    Build advanced FFmpeg complex filter:
    Supports:
    - 'blurred': Centered gameplay with dynamic blur backdrop + punch-in zoom
    - 'stacked_cam_top': Streamer facecam on top (1080x800), gameplay on bottom (1080x1120)
    - 'stacked_cam_bot': Gameplay on top (1080x1120), facecam on bottom (1080x800)
    """
    layout = layout or LAYOUT_MODE
    corner = corner or FACECAM_CORNER
    subtitle_style = subtitle_style or ACTIVE_SUBTITLE_STYLE
    style_info = SUBTITLE_STYLES.get(subtitle_style, SUBTITLE_STYLES["MrBeast Neon Yellow"])

    if layout in ["stacked_cam_top", "stacked_cam_bot"]:
        cam_crop = get_corner_crop_filter(corner)
        cam_h = 800
        game_h = 1120

        # Stacked layout graph
        if layout == "stacked_cam_top":
            base_layout = (
                f"[0:v]split=2[cam_in][game_in];"
                f"[cam_in]{cam_crop},scale={OUTPUT_WIDTH}:{cam_h}:force_original_aspect_ratio=increase,"
                f"crop={OUTPUT_WIDTH}:{cam_h}[top_cam];"
                f"[game_in]scale={OUTPUT_WIDTH}:{game_h}:force_original_aspect_ratio=increase,"
                f"crop={OUTPUT_WIDTH}:{game_h}[bot_game];"
                f"[top_cam][bot_game]vstack=inputs=2[merged]"
            )
        else:  # stacked_cam_bot
            base_layout = (
                f"[0:v]split=2[cam_in][game_in];"
                f"[cam_in]{cam_crop},scale={OUTPUT_WIDTH}:{cam_h}:force_original_aspect_ratio=increase,"
                f"crop={OUTPUT_WIDTH}:{cam_h}[bot_cam];"
                f"[game_in]scale={OUTPUT_WIDTH}:{game_h}:force_original_aspect_ratio=increase,"
                f"crop={OUTPUT_WIDTH}:{game_h}[top_game];"
                f"[top_game][bot_cam]vstack=inputs=2[merged]"
            )
    else:
        # Default: blurred backdrop + centered 16:9 gameplay
        bg = (
            f"[0:v]scale={OUTPUT_WIDTH}:{OUTPUT_HEIGHT}:force_original_aspect_ratio=increase,"
            f"crop={OUTPUT_WIDTH}:{OUTPUT_HEIGHT},"
            f"boxblur=20:5[bg]"
        )

        if enable_zoom:
            fg = (
                f"[0:v]scale={OUTPUT_WIDTH}:-2,"
                f"zoompan=z='if(between(it,4.5,8.5),1.14,1.0)':d=1:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s={OUTPUT_WIDTH}x608:fps={OUTPUT_FPS}"
                f"[fg]"
            )
        else:
            fg = f"[0:v]scale={OUTPUT_WIDTH}:-2[fg]"

        overlay = f"[bg][fg]overlay=0:(H-h)/2[merged]"
        base_layout = f"{bg};{fg};{overlay}"

    # Viral Hook Banner (top 3.5 seconds)
    if hook_text:
        safe_hook = hook_text.replace("'", "").replace(":", "")
        hook_filter = (
            f"[merged]drawbox=y=160:color=black@0.65:width=iw:height=120:t=fill:enable='between(t,0,3.5)',"
            f"drawtext=text='{safe_hook}':font='Arial':fontsize=46:fontcolor=yellow:"
            f"bordercolor=black:borderw=4:x=(w-tw)/2:y=195:enable='between(t,0,3.5)'"
            f"[hooked]"
        )
        current_layer = "[hooked]"
        filter_chain = f"{base_layout};{hook_filter}"
    else:
        current_layer = "[merged]"
        filter_chain = base_layout

    # Watermark in bottom-right
    watermark = (
        f"{current_layer}drawtext="
        f"text='{WATERMARK_TEXT}':"
        f"fontsize=36:"
        f"fontcolor=white:"
        f"bordercolor=black:borderw=2:"
        f"x=w-tw-30:y=h-th-80"
        f"[watermarked]"
    )

    # Subtitles with styled presets
    if has_subtitles and srt_path and os.path.exists(srt_path):
        srt_escaped = srt_path.replace("\\", "/").replace(":", "\\:")
        subtitle = (
            f"[watermarked]subtitles='{srt_escaped}':"
            f"force_style='PlayResX={OUTPUT_WIDTH},PlayResY={OUTPUT_HEIGHT},"
            f"FontName=Arial Black,"
            f"FontSize={CAPTION_FONT_SIZE},"
            f"PrimaryColour={style_info['PrimaryColour']},"
            f"OutlineColour={style_info['OutlineColour']},"
            f"Outline={style_info['Outline']},"
            f"Shadow={style_info['Shadow']},"
            f"Alignment=2,"
            f"MarginV={CAPTION_MARGIN_V}'"
            f"[vout]"
        )
        video_filters = f"{filter_chain};{watermark};{subtitle}"
        video_output = "[vout]"
    else:
        video_filters = f"{filter_chain};{watermark}"
        video_output = "[watermarked]"

    # Audio filter: lock timestamps to 0 and resample in sync with video frames
    audio_filter = "[0:a]aresample=async=1:first_pts=0,asetpts=PTS-STARTPTS[aout]"

    filter_complex = f"{video_filters};{audio_filter}"
    return filter_complex, video_output, "[aout]"


def format_as_short(
    clip_path: str,
    layout_override: str = None,
    corner_override: str = None,
    subtitle_style_override: str = None,
    hook_override: str = None,
    zoom_enabled: bool = True,
    auto_upload: bool = None
) -> str | None:
    """
    Main function: convert a raw clip to viral YouTube Shorts format.
    Returns path to formatted Short video.
    """
    base = Path(clip_path).stem
    short_path = os.path.join(SHORTS_DIR, f"{base}_SHORT.mp4")
    srt_path = os.path.join(SHORTS_DIR, f"{base}.srt")

    log.info(f"\n🎞️ Formatting Viral Short: {clip_path}")

    # Step 1: Transcribe & generate viral hook headline
    srt_exists = False
    if hook_override:
        hook_text = hook_override
    else:
        hook_text = "WAIT FOR THE END 💀"

    if USE_AUTO_CAPTIONS:
        segments = transcribe_audio(clip_path)
        if segments:
            srt_content = segments_to_srt(segments)
            with open(srt_path, "w", encoding="utf-8") as f:
                f.write(srt_content)
            srt_exists = True
            log.info(f"Captions saved: {srt_path}")
            if not hook_override:
                hook_text = generate_hook_title(segments)
        elif not hook_override:
            hook_text = generate_hook_title([])

    log.info(f"🎯 Viral Hook Headline: '{hook_text}'")

    # Step 2: Build FFmpeg filter
    filter_complex, video_map, audio_map = build_ffmpeg_filter(
        has_subtitles=srt_exists,
        srt_path=srt_path,
        hook_text=hook_text,
        layout=layout_override,
        corner=corner_override,
        subtitle_style=subtitle_style_override,
        enable_zoom=zoom_enabled
    )

    # Step 3: Run FFmpeg with locked A/V sync
    cmd = [
        "ffmpeg", "-y",
        "-i", clip_path,
        "-filter_complex", filter_complex,
        "-map", video_map,
        "-map", audio_map,
        "-c:v", "libx264",
        "-preset", "veryfast",
        "-threads", "0",
        "-b:v", OUTPUT_BITRATE,
        "-maxrate", OUTPUT_BITRATE,
        "-bufsize", "10M",
        "-c:a", "aac",
        "-b:a", "192k",
        "-r", str(OUTPUT_FPS),
        "-fps_mode", "cfr",
        "-movflags", "+faststart",
        "-pix_fmt", "yuv420p",
        short_path
    ]

    result = subprocess.run(cmd, capture_output=True, text=True)

    if result.returncode == 0 and os.path.exists(short_path):
        size_mb = os.path.getsize(short_path) / (1024 * 1024)
        log.info(f"✅ Viral Short ready: {short_path} ({size_mb:.1f} MB)")

        # Queue for upload
        import uploader
        uploader.queue_for_upload(short_path)

        # Immediate YouTube upload check
        import config
        should_upload = auto_upload if auto_upload is not None else getattr(config, "AUTO_UPLOAD_IMMEDIATELY", True)
        if should_upload:
            try:
                log.info(f"🚀 Uploading immediately to YouTube: {short_path}")
                video_id = uploader.upload_short(short_path)
                if video_id:
                    log.info(f"🎉 INSTANTLY POSTED TO YOUTUBE: https://youtube.com/shorts/{video_id}")
                else:
                    log.warning(f"Upload paused or held in queue for {short_path}")
            except Exception as e:
                log.warning(f"Immediate upload notice: {e}")

        return short_path
    else:
        log.error(f"❌ Format failed: {result.stderr[-300:]}")
        return None


if __name__ == "__main__":
    if len(sys.argv) > 1:
        format_as_short(sys.argv[1])
    else:
        for f in Path("clips").rglob("clip_*.mp4"):
            format_as_short(str(f))
