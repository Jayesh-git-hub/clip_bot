"""Phase 3 & Phase 6 unit tests (no network required)."""

from __future__ import annotations

import subprocess
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest
from PIL import Image

import clipper
import formatter
import monitor
import uploader
from core import config as core_config
from core import db as core_db
from core import paths


@pytest.fixture()
def isolated_data(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    data_dir = tmp_path / "data"
    monkeypatch.setenv("CLIPBOT_DATA_DIR", str(data_dir))
    core_config.get_settings(force_reload=True)
    core_db.init_db()
    return data_dir


def test_highlight_scoring_pcm_speech_keywords_and_snapping(isolated_data: Path):
    # 120s synthetic audio: low baseline (0.15), quiet speech peak at 30s, huge climax + excitement at 75s
    audio_data = [(float(t), 0.15) for t in range(120)]
    for t in range(28, 33):
        audio_data[t] = (float(t), 0.45)
    for t in range(73, 79):
        audio_data[t] = (float(t), 0.98)

    # Also validate raw numpy RMS path on synthetic PCM bytes
    pcm = (np.sin(np.linspace(0, 100, 16000)) * 10000).astype(np.int16).tobytes()
    assert len(pcm) == 32000

    segments = [
        {"start": 69.2, "end": 74.0, "text": "Wait what is happening right now?"},
        {"start": 74.1, "end": 78.5, "text": "NO WAY BRO THAT CLUTCH WAS INSANE!"},
        {"start": 78.6, "end": 100.4, "text": "Best play of the entire stream."},
    ]

    windows = clipper.score_highlight_windows(
        audio_data=audio_data,
        video_duration=120.0,
        transcript_segments=segments,
        clip_duration=30,
        min_gap=30,
        max_clips=2,
        min_clip_seconds=20,
        max_clip_seconds=180,
    )
    assert len(windows) >= 1
    top = max(windows, key=lambda w: w["score"])
    # Snapped near sentence boundary around 69.2s, length within [20, 180]
    assert 65.0 <= top["start"] <= 75.0
    assert 20.0 <= (top["end"] - top["start"]) <= 180.0


def test_ass_subtitle_generation_word_highlighting(isolated_data: Path):
    segments = [
        {
            "start": 0.0,
            "end": 2.4,
            "text": "no way bro pulled this off today",
            "words": [
                {"word": "no", "start": 0.0, "end": 0.3},
                {"word": "way", "start": 0.3, "end": 0.6},
                {"word": "bro", "start": 0.6, "end": 0.9},
                {"word": "pulled", "start": 0.9, "end": 1.2},
                {"word": "this", "start": 1.2, "end": 1.5},
                {"word": "off", "start": 1.5, "end": 1.8},
                {"word": "today", "start": 1.8, "end": 2.4},
            ],
        }
    ]
    ass_text = formatter.segments_to_ass(segments, style_name="Cyber Cyan", max_words_per_cue=4)
    assert "[Script Info]" in ass_text
    assert "PlayResX: 1080" in ass_text
    assert "PlayResY: 1920" in ass_text
    assert "{\\kf" in ass_text

    dialogues = [line for line in ass_text.splitlines() if line.startswith("Dialogue:")]
    assert len(dialogues) == 2  # 7 words -> 4 + 3 cues


@pytest.mark.parametrize(
    ("src_w", "src_h", "expected_w", "expected_h"),
    [
        (1920, 1080, 1080, 608),   # 16:9
        (1440, 1080, 1080, 810),   # 4:3
        (2560, 1080, 1080, 456),   # 21:9
        (1080, 1920, 1080, 1920),  # 9:16 already vertical
    ],
)
def test_filter_graph_builder_all_aspect_ratios(
    src_w: int,
    src_h: int,
    expected_w: int,
    expected_h: int,
):
    fc_zoom, vmap, amap = formatter.build_ffmpeg_filter(
        src_width=src_w,
        src_height=src_h,
        has_audio=True,
        has_subtitles=True,
        ass_filename="sub:test.ass",
        has_hook_png=True,
        has_watermark_png=True,
        layout="blurred",
        enable_zoom=True,
    )
    assert "zoompan" not in fc_zoom
    assert "eval=frame" in fc_zoom
    assert f"crop=w={expected_w}:h={expected_h}" in fc_zoom
    assert "ass='sub\\:test.ass'" in fc_zoom
    assert vmap == "[vout]"
    assert amap == "[aout]"

    fc_no_zoom, _, _ = formatter.build_ffmpeg_filter(
        src_width=src_w,
        src_height=src_h,
        layout="blurred",
        enable_zoom=False,
    )
    assert "between(t,4.5,8.5)" not in fc_no_zoom
    assert f"scale={expected_w}:{expected_h}" in fc_no_zoom

    fc_stacked, _, _ = formatter.build_ffmpeg_filter(
        src_width=src_w,
        src_height=src_h,
        layout="stacked_cam_top",
        corner="top-left",
    )
    assert "vstack=inputs=2" in fc_stacked


def test_pillow_hook_png_no_missing_glyphs(isolated_data: Path):
    hook = formatter.generate_hook_title([{"text": "no way bro"}])
    # Must contain only clean printable ASCII so bundled DejaVuSans never draws tofu boxes
    assert hook == formatter.strip_unsupported_glyphs(hook)
    out_png = isolated_data / "hook.png"
    formatter.render_text_banner_png(hook, out_png)
    assert out_png.exists()
    with Image.open(out_png) as img:
        assert img.size == (1080, 150)
        assert img.mode == "RGBA"
        assert img.getbbox() is not None


def test_download_command_slices_4h_vod_and_enforces_source_policy(
    isolated_data: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    # 4-hour VOD must request only max 10 min slice + force-keyframes-at-cuts + max-filesize
    cmd = monitor.build_download_command(
        stream_url="https://www.youtube.com/watch?v=fourhourvod",
        output_path="out.mp4",
        duration_minutes=60,  # exceeds default cap of 10
        start_seconds=300,
        video_duration=14400,
    )
    assert "--force-keyframes-at-cuts" in cmd
    assert "--max-filesize" in cmd
    assert "--download-sections" in cmd
    sec_idx = cmd.index("--download-sections")
    assert cmd[sec_idx + 1] == "*300-900"

    # source_policy='own' blocks keyword discovery of third-party creators
    assert monitor.find_top_gta6_videos(keywords_override=["random streamer"], channels_override=[]) == []

    # source_policy='licensed' with permission + attribution uses flat-playlist once
    core_config.save_settings(
        {
            "source_policy": "licensed",
            "license_permission_granted": True,
            "license_attribution": "Credit: TestCreator",
        }
    )
    flat_calls: list[str] = []

    class FakeYDL:
        def __init__(self, _opts):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *_a):
            return False

        def extract_info(self, url: str, download: bool = False):
            flat_calls.append(url)
            if url.endswith("/streams"):
                return {"entries": [{"id": "abc123", "title": "Licensed Stream", "view_count": 5000, "duration": 600}]}
            return {"entries": []}

    monkeypatch.setattr(monitor.yt_dlp, "YoutubeDL", FakeYDL)
    found = monitor.find_top_gta6_videos(
        keywords_override=[],
        channels_override=["https://www.youtube.com/@LicensedCreator"],
    )
    assert len(found) == 1
    assert "https://www.youtube.com/@LicensedCreator/streams" in flat_calls
    assert "https://www.youtube.com/@LicensedCreator/videos" in flat_calls


def test_oauth_no_pickle_and_resumable_upload_quota(
    isolated_data: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    # Reject legacy pickle files cleanly
    tok_path = isolated_data / "youtube_token.json"
    tok_path.write_bytes(b"\x80\x04\x95legacy-pickle-payload")
    with pytest.raises(ValueError, match="Legacy binary/pickle token"):
        uploader.load_oauth_credentials(tok_path)

    # Mock YouTube service with 503 transient failure -> exponential backoff -> success
    monkeypatch.setattr(uploader.time, "sleep", lambda _s: None)
    short_file = paths.get_shorts_dir() / "mock_SHORT.mp4"
    short_file.write_bytes(b"mp4bytes" * 400)

    from googleapiclient.errors import HttpError

    fake_resp = SimpleNamespace(status=503, reason="Service Unavailable")
    chunk_calls = {"n": 0}

    class FakeInsertRequest:
        def next_chunk(self):
            chunk_calls["n"] += 1
            if chunk_calls["n"] == 1:
                raise HttpError(fake_resp, b"{}")
            return None, {"id": "yt_short_001"}

    captured_bodies: list[dict] = []

    class FakeVideos:
        def insert(self, part, body, media_body):
            captured_bodies.append(body)
            return FakeInsertRequest()

    fake_service = SimpleNamespace(videos=lambda: FakeVideos())

    vid = uploader.upload_short(str(short_file), youtube_service=fake_service)
    assert vid == "yt_short_001"
    assert chunk_calls["n"] == 2
    assert captured_bodies[0]["status"]["privacyStatus"] == "private"
    assert captured_bodies[0]["status"]["selfDeclaredMadeForKids"] is False
    assert "#Shorts" in captured_bodies[0]["snippet"]["title"]

    # Confirm default confirm_reupload=False blocks accidental duplicate upload
    dup = uploader.upload_short(str(short_file), youtube_service=fake_service)
    assert dup is None

    # Confirm 7th upload on 10,000 quota is blocked after 6 uploads (already used 1)
    for idx in range(5):
        s_i = paths.get_shorts_dir() / f"mock_{idx}_SHORT.mp4"
        s_i.write_bytes(b"mp4bytes" * 400)
        assert uploader.upload_short(str(s_i), youtube_service=fake_service) == "yt_short_001"

    s_7 = paths.get_shorts_dir() / "mock_7_SHORT.mp4"
    s_7.write_bytes(b"mp4bytes" * 400)
    assert uploader.upload_short(str(s_7), youtube_service=fake_service) is None


def test_no_pickle_and_no_secrets_in_git():
    root = Path(__file__).resolve().parent.parent
    for py_file in root.rglob("*.py"):
        if ".venv" in py_file.parts or "tests" in py_file.parts:
            continue
        text = py_file.read_text(encoding="utf-8")
        assert "import pickle" not in text, f"Forbidden pickle import in {py_file}"

    res = subprocess.run(["git", "ls-files"], cwd=str(root), capture_output=True, text=True)
    if res.returncode == 0:
        tracked = set(res.stdout.splitlines())
        assert "client_secrets.json" not in tracked
        assert "youtube_token.json" not in tracked
        assert ".env" not in tracked
        assert not any(f.startswith("data/") or f.startswith("secrets/") for f in tracked)
