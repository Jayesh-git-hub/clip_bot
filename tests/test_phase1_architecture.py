"""Phase 1 architecture tests: core config hot-reload, paths, SQLite WAL, quota ledger, migrator."""

from __future__ import annotations

import json
import time
from datetime import UTC, datetime
from pathlib import Path

import pytest

from core import config as core_config
from core import db as core_db
from core import logging_setup, paths


@pytest.fixture()
def isolated_data_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    data_dir = tmp_path / "data"
    monkeypatch.setenv("CLIPBOT_DATA_DIR", str(data_dir))
    core_config.get_settings(force_reload=True)
    return data_dir


def test_settings_hot_reload_and_persistence(isolated_data_dir: Path):
    s1 = core_config.get_settings()
    assert s1.privacy_status == "private"
    assert s1.watermark_text == "@YourHandle"

    time.sleep(0.02)
    core_config.save_settings(
        {
            "watermark_text": "@UpdatedCreator",
            "title_template": "NEW TEMPLATE #{number} #Shorts",
            "description_template": "Desc {link}",
            "default_tags": ["tagA", "tagB"],
            "current_niche": "VALORANT",
            "affiliate_link": "https://example.com/aff",
            "channel_name": "Updated Channel",
            "search_keywords": ["valorant clutch"],
            "stream_sources": ["https://www.youtube.com/@MyChannel"],
        }
    )

    s2 = core_config.get_settings()
    assert s2.watermark_text == "@UpdatedCreator"
    assert s2.title_template == "NEW TEMPLATE #{number} #Shorts"
    assert s2.description_template == "Desc {link}"
    assert s2.default_tags == ["tagA", "tagB"]
    assert s2.current_niche == "VALORANT"
    assert s2.affiliate_link == "https://example.com/aff"
    assert s2.channel_name == "Updated Channel"
    assert s2.search_keywords == ["valorant clutch"]
    assert s2.stream_sources == ["https://www.youtube.com/@MyChannel"]


def test_sqlite_wal_tables_and_migrator(isolated_data_dir: Path, tmp_path: Path):
    core_db.init_db()
    with core_db.get_connection() as conn:
        mode = conn.execute("PRAGMA journal_mode;").fetchone()[0]
        assert mode.lower() == "wal"
        tables = {
            r[0]
            for r in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            ).fetchall()
        }
        assert {"jobs", "clips", "uploads", "quota_ledger", "settings"}.issubset(tables)

    legacy = tmp_path / "legacy"
    legacy.mkdir()
    (legacy / "processed_streams.txt").write_text("vid1\nvid2\n", encoding="utf-8")
    (legacy / "video_counter.txt").write_text("42", encoding="utf-8")
    (legacy / "uploaded_videos.txt").write_text(
        "2026-11-20T15:00:00 | yt_abc | My Short | shorts/clip_01_SHORT.mp4\n",
        encoding="utf-8",
    )
    (legacy / "upload_queue.json").write_text(
        json.dumps(["shorts/clip_01_SHORT.mp4", "shorts/clip_02_SHORT.mp4"]),
        encoding="utf-8",
    )
    (legacy / "settings_override.json").write_text(
        json.dumps({"WATERMARK_TEXT": "@MigratedHandle", "CURRENT_NICHE": "PODCASTS"}),
        encoding="utf-8",
    )

    res1 = core_db.migrate_legacy_flat_files(legacy_dir=legacy)
    assert res1["processed_streams"] == 2
    assert res1["uploaded_videos"] == 1
    assert res1["upload_queue"] == 1  # clip_01 already uploaded, only clip_02 queued
    assert res1["video_counter"] == 42
    assert core_db.count_processed_sources() == 2
    assert core_db.next_video_number() == 43
    assert core_config.get_settings(force_reload=True).watermark_text == "@MigratedHandle"

    # Running migrator a second time must be a no-op
    res2 = core_db.migrate_legacy_flat_files(legacy_dir=legacy)
    assert sum(res2.values()) == 0


def test_quota_ledger_and_midnight_pacific_reset(isolated_data_dir: Path):
    # 2026-12-03 07:59 UTC == 2026-12-02 23:59 PST (UTC-8)
    before_midnight_pt = datetime(2026, 12, 3, 7, 59, tzinfo=UTC)
    # 2026-12-03 08:01 UTC == 2026-12-03 00:01 PST (next quota day)
    after_midnight_pt = datetime(2026, 12, 3, 8, 1, tzinfo=UTC)

    for _ in range(6):
        assert core_db.can_consume_quota(cost=1600, daily_quota_units=10000, now=before_midnight_pt)
        core_db.record_quota_usage(units=1600, now=before_midnight_pt)

    # 6 * 1600 = 9600 used -> 400 remaining < 1600, so 7th upload is blocked!
    assert not core_db.can_consume_quota(cost=1600, daily_quota_units=10000, now=before_midnight_pt)
    status_before = core_db.get_quota_status(now=before_midnight_pt)
    assert status_before["units_used"] == 9600
    assert status_before["uploads_remaining"] == 0

    # After midnight PT, quota resets to full 10,000 units (6 uploads)
    assert core_db.can_consume_quota(cost=1600, daily_quota_units=10000, now=after_midnight_pt)
    status_after = core_db.get_quota_status(now=after_midnight_pt)
    assert status_after["units_used"] == 0
    assert status_after["uploads_remaining"] == 6


def test_path_sanitization_and_rotating_log(isolated_data_dir: Path):
    safe = paths.safe_join(paths.get_clips_dir(), "../../evil\\payload?.mp4", allowed_exts={".mp4"})
    assert safe.parent == paths.get_clips_dir().resolve()
    assert ".." not in safe.name

    with pytest.raises(ValueError):
        paths.safe_join(paths.get_clips_dir(), "malware.exe", allowed_exts={".mp4"})

    logger = logging_setup.setup_logging("test_phase1")
    logger.info("phase 1 rotating log test")
    assert paths.get_log_file().exists()
