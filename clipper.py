"""
Phase 2: Highlight Detector & Clipper
Analyzes downloaded stream footage, detects exciting moments,
and extracts clean 55-second clips ready for Shorts formatting.
"""

import os
import subprocess
import json
import logging
import numpy as np
from pathlib import Path

from config import (
    CLIP_DURATION_SECONDS, MIN_CLIP_GAP_SECONDS,
    AUDIO_SPIKE_THRESHOLD, CLIPS_PER_STREAM, OUTPUT_DIR
)

import sys
log = logging.getLogger(__name__)
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [CLIPPER] %(message)s",
    handlers=[logging.FileHandler("clipbot.log", encoding="utf-8"), logging.StreamHandler(sys.stdout)]
)

Path(OUTPUT_DIR).mkdir(exist_ok=True)


def get_video_duration(video_path: str) -> float:
    """Get video duration in seconds using ffprobe (instant and accurate)."""
    try:
        cmd = [
            "ffprobe", "-v", "error",
            "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1",
            video_path
        ]
        result = subprocess.run(cmd, capture_output=True, text=True)
        if result.returncode == 0 and result.stdout.strip():
            return float(result.stdout.strip())
    except Exception:
        pass

    # Fallback to ffmpeg null scan
    cmd = ["ffmpeg", "-i", video_path, "-f", "null", "-"]
    result = subprocess.run(cmd, capture_output=True, text=True)
    for line in result.stderr.split("\n"):
        if "Duration:" in line:
            time_str = line.split("Duration:")[1].split(",")[0].strip()
            parts = time_str.split(":")
            hours = float(parts[0])
            minutes = float(parts[1])
            seconds = float(parts[2])
            return hours * 3600 + minutes * 60 + seconds
    raise RuntimeError(f"Could not determine duration of {video_path}")


def extract_audio_levels(video_path: str, interval: float = 1.0) -> list[tuple[float, float]]:
    """
    Extract audio volume levels over time using fast PCM decoding into numpy.
    Returns list of (timestamp_seconds, volume_level) tuples.
    volume_level is 0.0–1.0 normalized RMS.
    """
    log.info(f"Analyzing audio levels in: {video_path}")
    
    sample_rate = 8000
    cmd = [
        "ffmpeg", "-i", video_path,
        "-vn", "-ar", str(sample_rate), "-ac", "1",
        "-f", "s16le", "-"
    ]
    
    try:
        proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        raw_audio, _ = proc.communicate()
        
        if not raw_audio:
            log.warning("No audio stream decoded from video")
            return []
            
        samples = np.frombuffer(raw_audio, dtype=np.int16).astype(np.float32)
        chunk_size = int(sample_rate * interval)
        total_chunks = len(samples) // chunk_size
        
        if total_chunks == 0:
            return []
            
        rms_values = []
        timestamps = []
        
        for i in range(total_chunks):
            chunk = samples[i * chunk_size : (i + 1) * chunk_size]
            rms = np.sqrt(np.mean(chunk ** 2))
            rms_values.append(rms)
            timestamps.append(i * interval)
            
        rms_array = np.array(rms_values)
        max_val = np.max(rms_array)
        
        if max_val > 0:
            normalized_levels = (rms_array / max_val).tolist()
        else:
            normalized_levels = [0.0] * len(rms_values)
            
        return list(zip(timestamps, normalized_levels))
        
    except Exception as e:
        log.warning(f"Audio analysis error: {e}")
        return []


def detect_highlight_moments(audio_data: list[tuple[float, float]], video_duration: float) -> list[float]:
    """
    Find the best moments to clip based on audio energy.
    Returns list of start timestamps (seconds) for highlight clips.
    """
    # Fallback if audio data is too sparse or failed
    if not audio_data or len(audio_data) < 10:
        log.warning("Insufficient audio data — using evenly-spaced highlight clips")
        step = max(30.0, video_duration / (CLIPS_PER_STREAM + 1))
        return [step * i for i in range(1, CLIPS_PER_STREAM + 1) if step * i + CLIP_DURATION_SECONDS <= video_duration]
    
    timestamps, levels = zip(*audio_data)
    timestamps = list(timestamps)
    levels = list(levels)
    
    # Adaptive threshold: top 15% loudest moments, or min 0.4
    non_zero = [lvl for lvl in levels if lvl > 0.05]
    if non_zero:
        adaptive_threshold = max(0.35, float(np.percentile(non_zero, 80)))
    else:
        adaptive_threshold = AUDIO_SPIKE_THRESHOLD
        
    log.info(f"Targeting audio peaks above adaptive threshold: {adaptive_threshold:.2f}")
    
    # Sort moments by loudest volume descending
    sorted_moments = sorted(zip(levels, timestamps), reverse=True)
    
    highlights = []
    
    for level, ts in sorted_moments:
        if level < adaptive_threshold:
            continue
            
        # Avoid picking moments too close to already chosen clips
        if any(abs(ts - h) < MIN_CLIP_GAP_SECONDS for h in highlights):
            continue
            
        if ts + CLIP_DURATION_SECONDS > video_duration:
            continue
        if ts < 5:  # Skip introductory seconds
            continue
            
        # Start clip slightly before the loud peak for context
        clip_start = max(0.0, ts - 5.0)
        highlights.append(clip_start)
        
        log.info(f"  🔥 Highlight at {ts:.1f}s (volume={level:.2f}) → clip start {clip_start:.1f}s")
        
        if len(highlights) >= CLIPS_PER_STREAM:
            break
            
    # If adaptive threshold was too strict, pick top peaks regardless of threshold
    if len(highlights) < 2 and sorted_moments:
        log.info("Adding top remaining peaks to reach clip target...")
        for level, ts in sorted_moments:
            if ts + CLIP_DURATION_SECONDS > video_duration or ts < 5:
                continue
            if any(abs(ts - h) < MIN_CLIP_GAP_SECONDS for h in highlights):
                continue
            highlights.append(max(0.0, ts - 5.0))
            if len(highlights) >= min(3, CLIPS_PER_STREAM):
                break
                
    highlights.sort()
    return highlights


def extract_clip(video_path: str, start_time: float, output_path: str) -> bool:
    """Extract a clip from video with sample-accurate audio and lip sync."""
    cmd = [
        "ffmpeg", "-y",
        "-ss", str(start_time),
        "-i", video_path,
        "-t", str(CLIP_DURATION_SECONDS),
        "-c:v", "libx264",
        "-preset", "fast",
        "-crf", "22",
        "-c:a", "aac",
        "-b:a", "192k",
        "-af", "aresample=async=1:first_pts=0",
        "-avoid_negative_ts", "make_zero",
        "-fps_mode", "cfr",
        "-movflags", "+faststart",
        output_path
    ]
    
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode == 0 and os.path.exists(output_path):
        log.info(f"  ✂️ Extracted (A/V sync locked): {output_path}")
        return True
    else:
        log.error(f"  Clip extraction failed: {result.stderr[-200:]}")
        return False


def process_video(
    video_path: str,
    layout_override: str = None,
    corner_override: str = None,
    subtitle_style_override: str = None,
    hook_override: str = None,
    auto_upload: bool = None,
    prune_source_after: bool = False
) -> list[str]:
    """
    Full pipeline: analyze video → find highlights → extract clips → format as Shorts.
    Returns list of extracted clip file paths.
    """
    log.info(f"\n{'='*60}")
    log.info(f"Processing: {video_path}")
    log.info(f"{'='*60}")
    
    if not os.path.exists(video_path):
        log.error(f"File not found: {video_path}")
        return []
    
    base_name = Path(video_path).stem
    clip_dir = os.path.join(OUTPUT_DIR, base_name + "_clips")
    Path(clip_dir).mkdir(exist_ok=True)
    
    # Step 1: Get duration
    try:
        duration = get_video_duration(video_path)
        log.info(f"Video duration: {duration:.1f}s ({duration/60:.1f} min)")
    except Exception as e:
        log.error(f"Could not read video duration: {e}")
        return []
    
    if duration < CLIP_DURATION_SECONDS + 10:
        log.warning("Video too short for clipping")
        return []
    
    # Step 2: Audio analysis
    try:
        audio_data = extract_audio_levels(video_path)
        log.info(f"Audio samples: {len(audio_data)}")
    except Exception as e:
        log.warning(f"Audio analysis failed: {e}")
        audio_data = []
    
    # Step 3: Detect highlights
    highlight_starts = detect_highlight_moments(audio_data, duration)
    log.info(f"Found {len(highlight_starts)} highlight moment(s)")
    
    # Step 4: Extract clips and format/upload each one immediately!
    extracted = []
    import formatter
    for i, start_time in enumerate(highlight_starts, 1):
        clip_path = os.path.join(clip_dir, f"clip_{i:02d}.mp4")
        if extract_clip(video_path, start_time, clip_path):
            extracted.append(clip_path)
            # Format and upload this clip immediately before moving to the next
            log.info(f"\n⚡ Formatting and processing clip {i}/{len(highlight_starts)}...")
            formatter.format_as_short(
                clip_path,
                layout_override=layout_override,
                corner_override=corner_override,
                subtitle_style_override=subtitle_style_override,
                hook_override=hook_override,
                auto_upload=auto_upload
            )
    
    # Optional storage hygiene: prune raw source video if requested
    if prune_source_after and "stream" in os.path.basename(video_path).lower():
        try:
            os.remove(video_path)
            log.info(f"🧹 Cleaned up temporary source video: {video_path}")
        except Exception as e:
            log.warning(f"Could not prune source video {video_path}: {e}")

    log.info(f"\n✅ All {len(extracted)} clips processed and uploaded from {video_path}")
    return extracted


if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1:
        process_video(sys.argv[1])
    else:
        # Test with any .mp4 in clips/ folder
        for f in Path(OUTPUT_DIR).glob("*.mp4"):
            process_video(str(f))
            break
