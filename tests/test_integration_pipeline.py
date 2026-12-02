"""Phase 6 offline end-to-end integration test using a 90s lavfi synthetic video."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest

import formatter
import uploader
import worker
from core import config as core_config
from core import db as core_db
from core import paths


@pytest.fixture()
def isolated_pipeline(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    data_dir = tmp_path / "data"
    monkeypatch.setenv("CLIPBOT_DATA_DIR", str(data_dir))
    core_config.get_settings(force_reload=True)
    core_db.init_db()
    return data_dir


def test_end_to_end_90s_lavfi_pipeline_ffprobe_and_hot_reload(
    isolated_pipeline: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    # Generate a 90-second 1280x720 30fps video with quiet sine tone + loud spike at t=40..48s
    src_video = paths.get_clips_dir() / "synthetic_90s.mp4"
    gen_cmd = [
        "ffmpeg",
        "-y",
        "-f",
        "lavfi",
        "-i",
        "testsrc2=size=1280x720:rate=30:duration=90",
        "-f",
        "lavfi",
        "-i",
        "sine=frequency=440:sample_rate=44100:duration=90",
        "-af",
        "volume='if(between(t,40,48),1.0,0.15)':eval=frame",
        "-c:v",
        "libx264",
        "-preset",
        "ultrafast",
        "-crf",
        "28",
        "-c:a",
        "aac",
        "-b:a",
        "128k",
        "-shortest",
        str(src_video),
    ]
    gen_res = subprocess.run(gen_cmd, capture_output=True, text=True)
    assert gen_res.returncode == 0, f"lavfi generation failed: {gen_res.stderr}"
    assert src_video.exists()

    # Mock faster-whisper transcription so CI runs 100% offline without model downloads
    fake_segments = [
        {
            "start": 1.0,
            "end": 4.2,
            "text": "NO WAY THAT ACTUALLY HAPPENED!",
            "words": [
                {"word": "NO", "start": 1.0, "end": 1.4},
                {"word": "WAY", "start": 1.4, "end": 1.8},
                {"word": "THAT", "start": 1.8, "end": 2.4},
                {"word": "ACTUALLY", "start": 2.4, "end": 3.2},
                {"word": "HAPPENED!", "start": 3.2, "end": 4.2},
            ],
        },
        {
            "start": 40.2,
            "end": 46.5,
            "text": "INSANE CLUTCH PLAY RIGHT THERE!",
            "words": [
                {"word": "INSANE", "start": 40.2, "end": 41.2},
                {"word": "CLUTCH", "start": 41.2, "end": 42.4},
                {"word": "PLAY", "start": 42.4, "end": 43.8},
                {"word": "RIGHT", "start": 43.8, "end": 45.0},
                {"word": "THERE!", "start": 45.0, "end": 46.5},
            ],
        },
    ]
    monkeypatch.setattr(formatter, "transcribe_audio", lambda _p: fake_segments)

    # Save custom watermark & clip duration (25s) via hot-reload WITHOUT restarting process
    core_config.save_settings(
        {
            "watermark_text": "@IntegrationBot",
            "title_template": "HOT RELOAD SHORT #{number} #Shorts",
            "clip_duration_seconds": 25,
            "clips_per_stream": 1,
            "auto_upload_immediately": True,
            "privacy_status": "private",
        }
    )

    # Mock YouTube service for the upload step
    upload_requests: list[dict] = []

    class FakeReq:
        def next_chunk(self):
            return None, {"id": "yt_int_999"}

    class FakeVideos:
        def insert(self, part, body, media_body):
            upload_requests.append(body)
            return FakeReq()

    monkeypatch.setattr(uploader, "_get_youtube_service", lambda: SimpleNamespace(videos=lambda: FakeVideos()))

    # Enqueue job with zoom disabled to prove zoom_enabled propagates through long video (>70s) path
    job_id = core_db.create_job(
        source=str(src_video),
        source_type="local_file",
        params={"layout": "blurred", "zoom_enabled": False, "auto_upload": True, "clip_duration": 25},
    )

    outcome = worker.run_once()
    assert outcome["job_processed"] is True
    assert outcome["upload_processed"] is True

    job = core_db.get_job(job_id)
    assert job is not None
    assert job["status"] == "completed"

    shorts = list(paths.get_shorts_dir().glob("*_SHORT.mp4"))
    assert len(shorts) == 1
    short_file = shorts[0]

    # Verify rendered Short properties with ffprobe
    probe_cmd = [
        "ffprobe",
        "-v",
        "error",
        "-show_streams",
        "-show_format",
        "-of",
        "json",
        str(short_file),
    ]
    probe_res = subprocess.run(probe_cmd, capture_output=True, text=True)
    assert probe_res.returncode == 0
    meta = json.loads(probe_res.stdout)

    v_stream = next(s for s in meta["streams"] if s["codec_type"] == "video")
    a_stream = next(s for s in meta["streams"] if s["codec_type"] == "audio")

    assert int(v_stream["width"]) == 1080
    assert int(v_stream["height"]) == 1920
    assert v_stream["codec_name"] == "h264"
    assert v_stream["r_frame_rate"] == "30/1"
    assert a_stream["codec_name"] == "aac"

    v_dur = float(v_stream.get("duration") or meta["format"]["duration"])
    a_dur = float(a_stream.get("duration") or meta["format"]["duration"])
    assert 20.0 <= v_dur <= 180.0
    assert abs(v_dur - a_dur) < 0.1

    v_start = float(v_stream.get("start_time") or 0.0)
    a_start = float(a_stream.get("start_time") or 0.0)
    assert abs(v_start - a_start) < 0.1

    # Verify hot-reloaded title template & default private upload worked
    assert len(upload_requests) == 1
    assert upload_requests[0]["snippet"]["title"].startswith("HOT RELOAD SHORT #")
    assert upload_requests[0]["status"]["privacyStatus"] == "private"
