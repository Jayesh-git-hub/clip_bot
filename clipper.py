"""
Phase 2: Highlight Detector & Sample-Accurate Clipper
Combines numpy audio RMS energy + audio spike delta + transcript speech density
+ excitement/keyword scoring, snaps clip windows to sentence boundaries,
and forwards every formatting/upload override downstream.
"""

from __future__ import annotations

import subprocess
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

import numpy as np

from core import config as core_config
from core.logging_setup import setup_logging
from core.paths import get_clips_dir, sanitize_filename

log = setup_logging("clipper")

EXCITEMENT_KEYWORDS = (
    "no way",
    "oh my god",
    "omg",
    "what",
    "clutch",
    "insane",
    "crazy",
    "holy",
    "lets go",
    "let's go",
    "wait",
    "look",
    "bro",
)


def get_video_duration(video_path: str) -> float:
    """Get video duration in seconds via ffprobe with ffmpeg null fallback."""
    try:
        cmd = [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=noprint_wrappers=1:nokey=1",
            video_path,
        ]
        res = subprocess.run(cmd, capture_output=True, text=True)
        if res.returncode == 0 and res.stdout.strip():
            return float(res.stdout.strip())
    except (OSError, ValueError):
        pass

    cmd = ["ffmpeg", "-i", video_path, "-f", "null", "-"]
    res = subprocess.run(cmd, capture_output=True, text=True)
    for line in res.stderr.splitlines():
        if "Duration:" in line:
            t_str = line.split("Duration:")[1].split(",")[0].strip()
            h, m, s = t_str.split(":")
            return float(h) * 3600 + float(m) * 60 + float(s)
    raise RuntimeError(f"Could not determine duration of {video_path}")


def extract_audio_levels(video_path: str, interval: float = 1.0) -> list[tuple[float, float]]:
    """Decode mono 8 kHz s16le PCM and return normalized (timestamp_s, rms_0_to_1) pairs."""
    sample_rate = 8000
    cmd = ["ffmpeg", "-i", video_path, "-vn", "-ar", str(sample_rate), "-ac", "1", "-f", "s16le", "-"]
    try:
        proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        raw_audio, _ = proc.communicate()
        if not raw_audio:
            return []

        samples = np.frombuffer(raw_audio, dtype=np.int16).astype(np.float32)
        chunk_size = max(1, int(sample_rate * interval))
        total_chunks = len(samples) // chunk_size
        if total_chunks == 0:
            return []

        reshaped = samples[: total_chunks * chunk_size].reshape(total_chunks, chunk_size)
        rms = np.sqrt(np.mean(reshaped**2, axis=1))
        max_val = float(np.max(rms))
        norm = (rms / max_val) if max_val > 0 else np.zeros_like(rms)
        return [(i * interval, float(norm[i])) for i in range(total_chunks)]
    except Exception as exc:
        log.warning("Audio analysis error: %s", exc)
        return []


def _window_transcript_score(
    start: float,
    end: float,
    segments: list[dict[str, Any]],
) -> tuple[float, float]:
    """Compute (speech_density_0_to_1, keyword_exclamation_score_0_to_1) inside [start, end]."""
    if not segments:
        return 0.0, 0.0
    words_in_win = 0
    keyword_hits = 0.0
    for seg in segments:
        s0 = float(seg.get("start", 0.0))
        s1 = float(seg.get("end", 0.0))
        if s1 < start or s0 > end:
            continue
        text = str(seg.get("text", "")).strip()
        words_in_win += len(text.split())
        low = text.lower()
        if "!" in text or "?" in text:
            keyword_hits += 0.4
        if any(kw in low for kw in EXCITEMENT_KEYWORDS):
            keyword_hits += 0.6

    dur = max(1.0, end - start)
    wps = words_in_win / dur
    speech_density = min(1.0, wps / 3.0)
    keyword_score = min(1.0, keyword_hits / 2.0)
    return speech_density, keyword_score


def _snap_to_sentence_boundaries(
    raw_start: float,
    raw_end: float,
    video_duration: float,
    segments: list[dict[str, Any]] | None,
    min_len: float,
    max_len: float,
) -> tuple[float, float]:
    """Snap clip boundaries to nearby transcript sentence edges while enforcing [min_len, max_len]."""
    start = max(0.0, raw_start)
    end = min(video_duration, raw_end)

    if segments:
        best_start = start
        best_start_dist = 4.0
        best_end = end
        best_end_dist = 4.0
        for seg in segments:
            s0 = float(seg.get("start", 0.0))
            s1 = float(seg.get("end", 0.0))
            if abs(s0 - start) < best_start_dist:
                best_start = s0
                best_start_dist = abs(s0 - start)
            if abs(s1 - end) < best_end_dist:
                best_end = s1
                best_end_dist = abs(s1 - end)
        start, end = max(0.0, best_start), min(video_duration, best_end)

    dur = end - start
    if dur < min_len:
        end = min(video_duration, start + min_len)
        if end - start < min_len:
            start = max(0.0, end - min_len)
    elif dur > max_len:
        end = min(video_duration, start + max_len)
    return round(start, 2), round(end, 2)


def score_highlight_windows(
    audio_data: list[tuple[float, float]],
    video_duration: float,
    transcript_segments: list[dict[str, Any]] | None = None,
    clip_duration: int | None = None,
    min_gap: int | None = None,
    max_clips: int | None = None,
    min_clip_seconds: int | None = None,
    max_clip_seconds: int | None = None,
) -> list[dict[str, float]]:
    """
    Score candidate highlight windows using loudness RMS, audio spike delta,
    speech density, and transcript keyword/exclamation cues.
    Returns sorted list of {'start': float, 'end': float, 'score': float}.
    """
    s = core_config.get_settings()
    min_len = float(min_clip_seconds if min_clip_seconds is not None else s.min_clip_duration_seconds)
    max_len = float(max_clip_seconds if max_clip_seconds is not None else s.max_clip_duration_seconds)
    target_dur = float(max(min_len, min(max_len, clip_duration or s.clip_duration_seconds)))
    gap = float(min_gap if min_gap is not None else s.min_clip_gap_seconds)
    limit = int(max_clips if max_clips is not None else s.clips_per_stream)

    if video_duration < min_len:
        return []

    if video_duration <= target_dur + 5.0:
        st, en = _snap_to_sentence_boundaries(
            0.0, video_duration, video_duration, transcript_segments, min_len, max_len
        )
        return [{"start": st, "end": en, "score": 1.0}]

    if not audio_data or len(audio_data) < 4:
        step = max(gap, video_duration / (limit + 1))
        windows: list[dict[str, float]] = []
        for idx in range(1, limit + 1):
            st = step * idx
            if st + target_dur <= video_duration:
                windows.append({"start": round(st, 2), "end": round(st + target_dur, 2), "score": 0.5})
        return windows

    timestamps = np.array([t for t, _ in audio_data], dtype=np.float32)
    levels = np.array([lvl for _, lvl in audio_data], dtype=np.float32)

    # Spike delta above a local 5-sample median baseline
    deltas = np.zeros_like(levels)
    for i in range(len(levels)):
        lo = max(0, i - 5)
        baseline = float(np.median(levels[lo : i + 1]))
        deltas[i] = max(0.0, float(levels[i]) - baseline)
    max_delta = float(np.max(deltas))
    norm_deltas = deltas / max_delta if max_delta > 0 else deltas

    scored: list[tuple[float, float]] = []
    for ts, lvl, dlt in zip(timestamps.tolist(), levels.tolist(), norm_deltas.tolist(), strict=True):
        if ts + min_len > video_duration:
            continue
        win_start = max(0.0, ts - 5.0)
        win_end = min(video_duration, win_start + target_dur)
        density, kw_score = _window_transcript_score(win_start, win_end, transcript_segments or [])
        combined = (0.45 * lvl) + (0.25 * dlt) + (0.15 * density) + (0.15 * kw_score)
        scored.append((combined, ts))

    scored.sort(key=lambda item: item[0], reverse=True)

    chosen: list[dict[str, float]] = []
    for score, ts in scored:
        raw_start = max(0.0, ts - 5.0)
        raw_end = min(video_duration, raw_start + target_dur)
        snapped_start, snapped_end = _snap_to_sentence_boundaries(
            raw_start, raw_end, video_duration, transcript_segments, min_len, max_len
        )
        if any(abs(snapped_start - c["start"]) < gap for c in chosen):
            continue
        chosen.append({"start": snapped_start, "end": snapped_end, "score": round(float(score), 4)})
        if len(chosen) >= limit:
            break

    chosen.sort(key=lambda c: c["start"])
    return chosen


def detect_highlight_moments(audio_data: list[tuple[float, float]], video_duration: float) -> list[float]:
    """Compatibility helper returning sorted clip start timestamps."""
    return [w["start"] for w in score_highlight_windows(audio_data, video_duration)]


def extract_clip(
    video_path: str,
    start_time: float,
    output_path: str,
    duration: float | None = None,
) -> bool:
    """Extract a clip segment with sample-accurate A/V synchronization."""
    s = core_config.get_settings()
    clip_len = float(duration if duration is not None else s.clip_duration_seconds)
    cmd = [
        "ffmpeg",
        "-y",
        "-ss",
        f"{start_time:.2f}",
        "-i",
        video_path,
        "-t",
        f"{clip_len:.2f}",
        "-c:v",
        "libx264",
        "-preset",
        "fast",
        "-crf",
        "22",
        "-c:a",
        "aac",
        "-b:a",
        "192k",
        "-af",
        "aresample=async=1:first_pts=0",
        "-avoid_negative_ts",
        "make_zero",
        "-fps_mode",
        "cfr",
        "-movflags",
        "+faststart",
        output_path,
    ]
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode == 0 and Path(output_path).exists():
        log.info("Extracted clip (sync locked): %s", output_path)
        return True
    log.error("Clip extraction failed: %s", (res.stderr or "")[-250:])
    return False


def process_video(
    video_path: str,
    layout_override: str | None = None,
    corner_override: str | None = None,
    subtitle_style_override: str | None = None,
    hook_override: str | None = None,
    zoom_enabled: bool | None = None,
    auto_upload: bool | None = None,
    prune_source_after: bool | None = None,
    clip_duration: int | None = None,
    job_id: int | None = None,
    cancel_check: Callable[[], bool] | None = None,
) -> list[str]:
    """Full highlight analysis -> extraction -> formatting pipeline for videos >= min_source_seconds."""
    import formatter

    s = core_config.get_settings()
    if not Path(video_path).exists():
        log.error("Source video not found: %s", video_path)
        return []

    duration = get_video_duration(video_path)
    if duration < s.min_source_seconds:
        log.warning("Source %.1fs is shorter than min_source_seconds=%.1fs", duration, s.min_source_seconds)
        return []

    base_name = sanitize_filename(Path(video_path).stem, max_len=50)
    clip_dir = get_clips_dir() / f"{base_name}_clips"
    clip_dir.mkdir(parents=True, exist_ok=True)

    audio_data = extract_audio_levels(video_path)
    # Transcribe short/medium videos up front so highlight scoring can snap to sentence boundaries
    transcript_segments: list[dict[str, Any]] = []
    if s.use_auto_captions and duration <= 900:
        transcript_segments = formatter.transcribe_audio(video_path)

    windows = score_highlight_windows(
        audio_data=audio_data,
        video_duration=duration,
        transcript_segments=transcript_segments,
        clip_duration=clip_duration,
    )
    log.info("Selected %d highlight window(s) from %.1fs source.", len(windows), duration)

    generated_shorts: list[str] = []
    for idx, win in enumerate(windows, 1):
        if cancel_check and cancel_check():
            raise InterruptedError("Cancelled during clipping loop")

        clip_path = str(clip_dir / f"clip_{idx:02d}.mp4")
        seg_dur = max(float(s.min_clip_duration_seconds), win["end"] - win["start"])
        if not extract_clip(video_path, win["start"], clip_path, duration=seg_dur):
            continue

        short_path = formatter.format_as_short(
            clip_path,
            layout_override=layout_override,
            corner_override=corner_override,
            subtitle_style_override=subtitle_style_override,
            hook_override=hook_override,
            zoom_enabled=s.zoom_enabled if zoom_enabled is None else zoom_enabled,
            auto_upload=auto_upload,
            job_id=job_id,
            raw_path=clip_path,
            score=win["score"],
            start_sec=win["start"],
            end_sec=win["end"],
        )
        if short_path:
            generated_shorts.append(short_path)

    should_prune = (not s.retain_source_files) if prune_source_after is None else prune_source_after
    if should_prune and Path(video_path).exists():
        try:
            Path(video_path).unlink()
            log.info("Pruned temporary source video: %s", video_path)
        except OSError as exc:
            log.warning("Could not prune %s: %s", video_path, exc)

    return generated_shorts


if __name__ == "__main__":
    if len(sys.argv) > 1:
        process_video(sys.argv[1])
