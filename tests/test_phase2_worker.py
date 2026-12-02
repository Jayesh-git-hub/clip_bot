"""Phase 2 worker decoupling tests: job lifecycle, crash recovery, retries, cancellation, upload queue."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

import worker
from core import config as core_config
from core import db as core_db
from core import paths


@pytest.fixture()
def isolated_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    data_dir = tmp_path / "data"
    monkeypatch.setenv("CLIPBOT_DATA_DIR", str(data_dir))
    core_config.get_settings(force_reload=True)
    core_db.init_db()
    return data_dir


def test_worker_executes_job_stages_and_resumes_after_crash(
    isolated_env: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    src_video = paths.get_clips_dir() / "sample.mp4"
    src_video.write_bytes(b"fake-mp4-data")
    out_short = paths.get_shorts_dir() / "sample_SHORT.mp4"

    stages_seen: list[str] = []
    orig_update = core_db.update_job_status

    def spy_update(job_id: int, status: str, stage: str | None = None, **kwargs):
        if stage:
            stages_seen.append(stage)
        orig_update(job_id, status, stage=stage, **kwargs)

    monkeypatch.setattr(core_db, "update_job_status", spy_update)

    fake_clipper = SimpleNamespace(
        get_video_duration=lambda _p: 45.0,
        process_video=lambda *a, **k: [],
    )
    fake_formatter = SimpleNamespace(
        format_as_short=lambda *_a, **_k: (out_short.write_bytes(b"short-bytes" * 200), str(out_short))[1]
    )
    monkeypatch.setitem(sys.modules, "clipper", fake_clipper)
    monkeypatch.setitem(sys.modules, "formatter", fake_formatter)

    job_id = core_db.create_job(str(src_video), source_type="local_file", params={"zoom_enabled": False})
    # Simulate mid-flight worker crash: job left in 'running' state before restart
    core_db.update_job_status(job_id, "running", stage="formatting")

    res = worker.run_once()
    assert res["job_processed"] is True

    job = core_db.get_job(job_id)
    assert job is not None
    assert job["status"] == "completed"
    assert job["stage"] == "completed"
    assert "detecting" in stages_seen
    assert "formatting" in stages_seen
    assert "queueing" in stages_seen


def test_worker_retry_backoff_and_cancellation(isolated_env: Path, monkeypatch: pytest.MonkeyPatch):
    src_video = paths.get_clips_dir() / "retry.mp4"
    src_video.write_bytes(b"fake")

    call_count = {"n": 0}

    def flaky_duration(_p: str) -> float:
        call_count["n"] += 1
        if call_count["n"] == 1:
            raise RuntimeError("transient error")
        return 30.0

    out_short = paths.get_shorts_dir() / "retry_SHORT.mp4"
    monkeypatch.setitem(sys.modules, "clipper", SimpleNamespace(get_video_duration=flaky_duration))
    monkeypatch.setitem(
        sys.modules,
        "formatter",
        SimpleNamespace(format_as_short=lambda *_a, **_k: (out_short.write_bytes(b"x" * 2000), str(out_short))[1]),
    )

    job_id = core_db.create_job(str(src_video), source_type="local_file", max_attempts=3)
    worker.process_one_job()
    j1 = core_db.get_job(job_id)
    assert j1 is not None
    assert j1["status"] == "retry_wait"
    assert j1["attempts"] == 1
    assert j1["next_retry_at"] is not None

    # Force retry_at due now and re-run
    with core_db.get_connection() as conn:
        conn.execute("UPDATE jobs SET next_retry_at = '2000-01-01T00:00:00+00:00' WHERE id = ?", (job_id,))
    worker.process_one_job()
    j2 = core_db.get_job(job_id)
    assert j2 is not None
    assert j2["status"] == "completed"

    # Cancellation before running step stops cleanly
    cancel_id = core_db.create_job(str(src_video), source_type="local_file")
    core_db.update_job_status(cancel_id, "cancelled", stage="cancelled")
    assert worker.process_one_job() is False


def test_worker_owns_upload_queue_and_quota(isolated_env: Path, monkeypatch: pytest.MonkeyPatch):
    short_file = paths.get_shorts_dir() / "clip_99_SHORT.mp4"
    short_file.write_bytes(b"video" * 500)
    clip_id = core_db.record_clip(str(short_file))
    upload_id = core_db.queue_upload(clip_id, title="Test #Shorts", privacy="private")

    uploaded_calls: list[dict] = []

    def fake_upload(video_path: str, title_override=None, privacy_override=None, upload_id=None, **_kw):
        uploaded_calls.append(
            {
                "video_path": video_path,
                "title": title_override,
                "privacy": privacy_override,
                "upload_id": upload_id,
            }
        )
        core_db.mark_upload_result(upload_id, "uploaded", youtube_id="yt_123", title=title_override, privacy=privacy_override)
        core_db.record_quota_usage(units=1600)
        return "yt_123"

    monkeypatch.setitem(sys.modules, "uploader", SimpleNamespace(upload_short=fake_upload))

    did = worker.process_one_upload()
    assert did is True
    assert len(uploaded_calls) == 1
    assert uploaded_calls[0]["privacy"] == "private"
    assert uploaded_calls[0]["upload_id"] == upload_id

    # Exhaust quota -> next queued upload must be blocked cleanly
    clip2 = core_db.record_clip(str(short_file) + ".2.mp4")
    core_db.queue_upload(clip2, title="Blocked #Shorts", privacy="private")
    for _ in range(5):
        core_db.record_quota_usage(units=1600)
    assert worker.process_one_upload() is False
    assert len(uploaded_calls) == 1
    assert json.loads(json.dumps(core_db.get_quota_status()))["uploads_remaining"] == 0
