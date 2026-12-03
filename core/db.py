"""SQLite state store (WAL mode), quota ledger, job queue, and legacy flat-file migrator."""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from core.paths import BASE_DIR, get_db_path, get_settings_file

PACIFIC_TZ = ZoneInfo("America/Los_Angeles")


def utc_now_iso() -> str:
    return datetime.now(UTC).isoformat()


def pacific_today_str(now: datetime | None = None) -> str:
    """Return current calendar date (YYYY-MM-DD) in Pacific Time (YouTube quota reset zone)."""
    dt = now or datetime.now(UTC)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=UTC)
    return dt.astimezone(PACIFIC_TZ).strftime("%Y-%m-%d")


@contextmanager
def get_connection(db_path: Path | None = None) -> Iterator[sqlite3.Connection]:
    path = db_path or get_db_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path), timeout=30.0, isolation_level=None)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA foreign_keys=ON;")
        conn.execute("PRAGMA busy_timeout=5000;")
        yield conn
    finally:
        conn.close()


def init_db(db_path: Path | None = None) -> None:
    """Initialize required SQLite tables if they do not exist."""
    with get_connection(db_path) as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS jobs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                status TEXT NOT NULL,
                stage TEXT NOT NULL DEFAULT 'queued',
                source TEXT NOT NULL,
                source_type TEXT NOT NULL DEFAULT 'url',
                params_json TEXT NOT NULL DEFAULT '{}',
                attempts INTEGER NOT NULL DEFAULT 0,
                max_attempts INTEGER NOT NULL DEFAULT 3,
                next_retry_at TEXT,
                created TEXT NOT NULL,
                updated TEXT NOT NULL,
                error TEXT
            );

            CREATE TABLE IF NOT EXISTS clips (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                job_id INTEGER,
                path TEXT NOT NULL,
                raw_path TEXT,
                score REAL NOT NULL DEFAULT 0.0,
                start REAL NOT NULL DEFAULT 0.0,
                end REAL NOT NULL DEFAULT 0.0,
                hook_text TEXT,
                created_at TEXT NOT NULL,
                FOREIGN KEY (job_id) REFERENCES jobs(id) ON DELETE SET NULL
            );

            CREATE TABLE IF NOT EXISTS uploads (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                clip_id INTEGER,
                youtube_id TEXT,
                title TEXT,
                privacy TEXT NOT NULL DEFAULT 'private',
                status TEXT NOT NULL DEFAULT 'queued',
                uploaded_at TEXT,
                error TEXT,
                FOREIGN KEY (clip_id) REFERENCES clips(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS quota_ledger (
                date TEXT PRIMARY KEY,
                units INTEGER NOT NULL DEFAULT 0,
                daily_limit_reached INTEGER NOT NULL DEFAULT 0,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS settings (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS processed_sources (
                source_id TEXT PRIMARY KEY,
                title TEXT,
                processed_at TEXT NOT NULL
            );

            CREATE INDEX IF NOT EXISTS idx_jobs_status ON jobs(status);
            CREATE INDEX IF NOT EXISTS idx_clips_path ON clips(path);
            CREATE INDEX IF NOT EXISTS idx_uploads_status ON uploads(status);
            """
        )


def set_db_setting(key: str, value: Any, db_path: Path | None = None) -> None:
    init_db(db_path)
    now = utc_now_iso()
    encoded = json.dumps(value) if not isinstance(value, str) else value
    with get_connection(db_path) as conn:
        conn.execute(
            """
            INSERT INTO settings(key, value, updated_at)
            VALUES (?, ?, ?)
            ON CONFLICT(key) DO UPDATE SET value=excluded.value, updated_at=excluded.updated_at
            """,
            (key, encoded, now),
        )


def set_db_settings_bulk(values: dict[str, Any], db_path: Path | None = None) -> None:
    init_db(db_path)
    now = utc_now_iso()
    with get_connection(db_path) as conn:
        conn.execute("BEGIN")
        for k, v in values.items():
            encoded = json.dumps(v) if not isinstance(v, str) else v
            conn.execute(
                """
                INSERT INTO settings(key, value, updated_at)
                VALUES (?, ?, ?)
                ON CONFLICT(key) DO UPDATE SET value=excluded.value, updated_at=excluded.updated_at
                """,
                (k, encoded, now),
            )
        conn.execute("COMMIT")


def get_db_setting(key: str, default: str | None = None, db_path: Path | None = None) -> str | None:
    init_db(db_path)
    with get_connection(db_path) as conn:
        row = conn.execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
        return str(row["value"]) if row else default


def next_video_number(db_path: Path | None = None) -> int:
    """Atomically increment and return the global clip sequence number."""
    init_db(db_path)
    now = utc_now_iso()
    with get_connection(db_path) as conn:
        conn.execute("BEGIN IMMEDIATE")
        row = conn.execute("SELECT value FROM settings WHERE key = 'video_counter'").fetchone()
        current = int(row["value"]) if row else 0
        nxt = current + 1
        conn.execute(
            """
            INSERT INTO settings(key, value, updated_at)
            VALUES ('video_counter', ?, ?)
            ON CONFLICT(key) DO UPDATE SET value=excluded.value, updated_at=excluded.updated_at
            """,
            (str(nxt), now),
        )
        conn.execute("COMMIT")
        return nxt


# ─── QUOTA LEDGER ──────────────────────────────────────────────────────────────

def get_quota_status(
    daily_quota_units: int = 10000,
    upload_cost: int = 1600,
    now: datetime | None = None,
    db_path: Path | None = None,
) -> dict[str, Any]:
    """Return today's (Pacific Time) YouTube quota usage, remaining units, and uploads left."""
    init_db(db_path)
    date_pt = pacific_today_str(now)
    with get_connection(db_path) as conn:
        row = conn.execute(
            "SELECT units, daily_limit_reached FROM quota_ledger WHERE date = ?",
            (date_pt,),
        ).fetchone()
    units_used = int(row["units"]) if row else 0
    limit_reached = bool(row["daily_limit_reached"]) if row else False
    remaining_units = max(0, daily_quota_units - units_used)
    uploads_remaining = 0 if limit_reached else (remaining_units // max(1, upload_cost))
    uploads_used_est = units_used // max(1, upload_cost)
    return {
        "date_pt": date_pt,
        "units_used": units_used,
        "daily_quota_units": daily_quota_units,
        "upload_cost": upload_cost,
        "upload_quota_cost": upload_cost,
        "remaining_units": remaining_units,
        "uploads_used": uploads_used_est,
        "uploads_remaining": uploads_remaining,
        "daily_limit_reached": limit_reached or (remaining_units < upload_cost),
    }


def can_consume_quota(
    cost: int = 1600,
    daily_quota_units: int = 10000,
    now: datetime | None = None,
    db_path: Path | None = None,
) -> bool:
    status = get_quota_status(daily_quota_units=daily_quota_units, upload_cost=cost, now=now, db_path=db_path)
    return (not status["daily_limit_reached"]) and (status["remaining_units"] >= cost)


def record_quota_usage(
    units: int = 1600,
    mark_limit_reached: bool = False,
    now: datetime | None = None,
    db_path: Path | None = None,
) -> dict[str, Any]:
    init_db(db_path)
    date_pt = pacific_today_str(now)
    ts = utc_now_iso()
    with get_connection(db_path) as conn:
        conn.execute("BEGIN IMMEDIATE")
        row = conn.execute(
            "SELECT units, daily_limit_reached FROM quota_ledger WHERE date = ?",
            (date_pt,),
        ).fetchone()
        new_units = (int(row["units"]) if row else 0) + max(0, int(units))
        new_flag = 1 if (mark_limit_reached or (row and row["daily_limit_reached"])) else 0
        conn.execute(
            """
            INSERT INTO quota_ledger(date, units, daily_limit_reached, updated_at)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(date) DO UPDATE SET
                units=excluded.units,
                daily_limit_reached=excluded.daily_limit_reached,
                updated_at=excluded.updated_at
            """,
            (date_pt, new_units, new_flag, ts),
        )
        conn.execute("COMMIT")
    return get_quota_status(now=now, db_path=db_path)


# ─── JOBS, CLIPS & UPLOADS ─────────────────────────────────────────────────────

def create_job(
    source: str,
    source_type: str = "url",
    params: dict[str, Any] | None = None,
    max_attempts: int = 3,
    db_path: Path | None = None,
) -> int:
    init_db(db_path)
    now = utc_now_iso()
    with get_connection(db_path) as conn:
        cur = conn.execute(
            """
            INSERT INTO jobs(status, stage, source, source_type, params_json, attempts, max_attempts, created, updated)
            VALUES ('pending', 'queued', ?, ?, ?, 0, ?, ?, ?)
            """,
            (source, source_type, json.dumps(params or {}), max_attempts, now, now),
        )
        return int(cur.lastrowid)


def get_job(job_id: int, db_path: Path | None = None) -> dict[str, Any] | None:
    init_db(db_path)
    with get_connection(db_path) as conn:
        row = conn.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)).fetchone()
        return dict(row) if row else None


def list_jobs(limit: int = 50, db_path: Path | None = None) -> list[dict[str, Any]]:
    init_db(db_path)
    with get_connection(db_path) as conn:
        rows = conn.execute("SELECT * FROM jobs ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
        return [dict(r) for r in rows]


def update_job_status(
    job_id: int,
    status: str,
    stage: str | None = None,
    error: str | None = None,
    attempts: int | None = None,
    next_retry_at: str | None = None,
    db_path: Path | None = None,
) -> None:
    init_db(db_path)
    now = utc_now_iso()
    fields = ["status = ?", "updated = ?"]
    vals: list[Any] = [status, now]
    if stage is not None:
        fields.append("stage = ?")
        vals.append(stage)
    if error is not None:
        fields.append("error = ?")
        vals.append(error)
    if attempts is not None:
        fields.append("attempts = ?")
        vals.append(attempts)
    if next_retry_at is not None or status in {"pending", "completed", "cancelled"}:
        fields.append("next_retry_at = ?")
        vals.append(next_retry_at)
    vals.append(job_id)
    with get_connection(db_path) as conn:
        conn.execute(f"UPDATE jobs SET {', '.join(fields)} WHERE id = ?", vals)


def claim_next_job(db_path: Path | None = None) -> dict[str, Any] | None:
    """Atomically claim the oldest runnable job (pending, retry_wait due, or stale running)."""
    init_db(db_path)
    now = utc_now_iso()
    with get_connection(db_path) as conn:
        conn.execute("BEGIN IMMEDIATE")
        row = conn.execute(
            """
            SELECT * FROM jobs
            WHERE status = 'pending'
               OR (status = 'retry_wait' AND (next_retry_at IS NULL OR next_retry_at <= ?))
            ORDER BY id ASC
            LIMIT 1
            """,
            (now,),
        ).fetchone()
        if not row:
            conn.execute("COMMIT")
            return None
        job_id = int(row["id"])
        conn.execute(
            "UPDATE jobs SET status = 'running', updated = ? WHERE id = ?",
            (now, job_id),
        )
        updated_row = conn.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)).fetchone()
        conn.execute("COMMIT")
        return dict(updated_row) if updated_row else None


def recover_interrupted_jobs(db_path: Path | None = None) -> int:
    """Reset any jobs left in 'running' state after a worker crash back to 'pending'."""
    init_db(db_path)
    now = utc_now_iso()
    with get_connection(db_path) as conn:
        cur = conn.execute(
            "UPDATE jobs SET status = 'pending', updated = ? WHERE status = 'running'",
            (now,),
        )
        return int(cur.rowcount)


def record_clip(
    path: str,
    job_id: int | None = None,
    raw_path: str | None = None,
    score: float = 0.0,
    start: float = 0.0,
    end: float = 0.0,
    hook_text: str | None = None,
    db_path: Path | None = None,
) -> int:
    init_db(db_path)
    now = utc_now_iso()
    norm = str(Path(path))
    with get_connection(db_path) as conn:
        existing = conn.execute("SELECT id FROM clips WHERE path = ?", (norm,)).fetchone()
        if existing:
            clip_id = int(existing["id"])
            conn.execute(
                """
                UPDATE clips SET job_id=COALESCE(?, job_id), raw_path=COALESCE(?, raw_path),
                    score=?, start=?, end=?, hook_text=COALESCE(?, hook_text)
                WHERE id = ?
                """,
                (job_id, raw_path, score, start, end, hook_text, clip_id),
            )
            return clip_id
        cur = conn.execute(
            """
            INSERT INTO clips(job_id, path, raw_path, score, start, end, hook_text, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (job_id, norm, raw_path, score, start, end, hook_text, now),
        )
        return int(cur.lastrowid)


def list_clips(limit: int = 100, db_path: Path | None = None) -> list[dict[str, Any]]:
    init_db(db_path)
    with get_connection(db_path) as conn:
        rows = conn.execute("SELECT * FROM clips ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
        return [dict(r) for r in rows]


def queue_upload(
    clip_id: int,
    title: str | None = None,
    privacy: str = "private",
    db_path: Path | None = None,
) -> int:
    init_db(db_path)
    with get_connection(db_path) as conn:
        existing = conn.execute(
            "SELECT id FROM uploads WHERE clip_id = ? AND status IN ('queued', 'uploading')",
            (clip_id,),
        ).fetchone()
        if existing:
            return int(existing["id"])
        cur = conn.execute(
            """
            INSERT INTO uploads(clip_id, youtube_id, title, privacy, status)
            VALUES (?, NULL, ?, ?, 'queued')
            """,
            (clip_id, title, privacy),
        )
        return int(cur.lastrowid)


def get_next_queued_upload(db_path: Path | None = None) -> dict[str, Any] | None:
    init_db(db_path)
    with get_connection(db_path) as conn:
        row = conn.execute(
            """
            SELECT u.*, c.path AS clip_path
            FROM uploads u
            JOIN clips c ON c.id = u.clip_id
            WHERE u.status = 'queued'
            ORDER BY u.id ASC
            LIMIT 1
            """
        ).fetchone()
        return dict(row) if row else None


def mark_upload_result(
    upload_id: int,
    status: str,
    youtube_id: str | None = None,
    title: str | None = None,
    privacy: str | None = None,
    error: str | None = None,
    db_path: Path | None = None,
) -> None:
    init_db(db_path)
    ts = utc_now_iso() if status == "uploaded" else None
    with get_connection(db_path) as conn:
        conn.execute(
            """
            UPDATE uploads
            SET status = ?,
                youtube_id = COALESCE(?, youtube_id),
                title = COALESCE(?, title),
                privacy = COALESCE(?, privacy),
                uploaded_at = COALESCE(?, uploaded_at),
                error = ?
            WHERE id = ?
            """,
            (status, youtube_id, title, privacy, ts, error, upload_id),
        )


def is_clip_uploaded(clip_path: str, db_path: Path | None = None) -> bool:
    init_db(db_path)
    norm = str(Path(clip_path).resolve())
    raw_str = str(Path(clip_path))
    with get_connection(db_path) as conn:
        row = conn.execute(
            """
            SELECT u.id
            FROM uploads u
            JOIN clips c ON c.id = u.clip_id
            WHERE u.status = 'uploaded' AND u.youtube_id IS NOT NULL
              AND (c.path = ? OR c.path = ?)
            LIMIT 1
            """,
            (norm, raw_str),
        ).fetchone()
        return row is not None


def get_uploaded_map(db_path: Path | None = None) -> dict[str, dict[str, Any]]:
    """Return {clip_stem: upload_row} for the Shorts Library UI."""
    init_db(db_path)
    result: dict[str, dict[str, Any]] = {}
    with get_connection(db_path) as conn:
        rows = conn.execute(
            """
            SELECT u.*, c.path AS clip_path
            FROM uploads u
            JOIN clips c ON c.id = u.clip_id
            WHERE u.status = 'uploaded' AND u.youtube_id IS NOT NULL
            ORDER BY u.id ASC
            """
        ).fetchall()
    for r in rows:
        stem = Path(r["clip_path"]).stem
        result[stem] = dict(r)
    return result


def is_source_processed(source_id: str, db_path: Path | None = None) -> bool:
    init_db(db_path)
    with get_connection(db_path) as conn:
        row = conn.execute(
            "SELECT 1 FROM processed_sources WHERE source_id = ?",
            (source_id,),
        ).fetchone()
        return row is not None


def mark_source_processed(source_id: str, title: str = "", db_path: Path | None = None) -> None:
    init_db(db_path)
    now = utc_now_iso()
    with get_connection(db_path) as conn:
        conn.execute(
            """
            INSERT INTO processed_sources(source_id, title, processed_at)
            VALUES (?, ?, ?)
            ON CONFLICT(source_id) DO NOTHING
            """,
            (source_id, title, now),
        )


def count_processed_sources(db_path: Path | None = None) -> int:
    init_db(db_path)
    with get_connection(db_path) as conn:
        row = conn.execute("SELECT COUNT(*) AS cnt FROM processed_sources").fetchone()
        return int(row["cnt"]) if row else 0


# ─── ONE-TIME LEGACY FLAT-FILE MIGRATOR ────────────────────────────────────────

def migrate_legacy_flat_files(
    legacy_dir: Path | None = None,
    db_path: Path | None = None,
) -> dict[str, int]:
    """One-time migration from legacy flat files into SQLite & data/settings.json."""
    from core.paths import get_data_dir

    init_db(db_path)
    counts = {
        "processed_streams": 0,
        "uploaded_videos": 0,
        "upload_queue": 0,
        "video_counter": 0,
        "settings_override": 0,
    }
    if legacy_dir is None and get_data_dir().resolve() != (BASE_DIR / "data").resolve():
        return counts
    src_dir = legacy_dir or BASE_DIR

    if get_db_setting("_legacy_migrated", db_path=db_path) == "1":
        return counts

    now = utc_now_iso()

    # 1. processed_streams.txt
    proc_file = src_dir / "processed_streams.txt"
    if proc_file.exists():
        for line in proc_file.read_text(encoding="utf-8", errors="ignore").splitlines():
            sid = line.strip()
            if sid:
                mark_source_processed(sid, db_path=db_path)
                counts["processed_streams"] += 1

    # 2. video_counter.txt
    counter_file = src_dir / "video_counter.txt"
    if counter_file.exists():
        try:
            val = int(counter_file.read_text(encoding="utf-8").strip())
            set_db_setting("video_counter", str(val), db_path=db_path)
            counts["video_counter"] = val
        except (OSError, ValueError):
            pass

    # 3. uploaded_videos.txt
    up_file = src_dir / "uploaded_videos.txt"
    if up_file.exists():
        with get_connection(db_path) as conn:
            for line in up_file.read_text(encoding="utf-8", errors="ignore").splitlines():
                parts = [p.strip() for p in line.split("|")]
                if len(parts) >= 4:
                    iso_time, vid_id, title, file_path = parts[0], parts[1], parts[2], parts[3]
                    clip_id = record_clip(file_path, db_path=db_path)
                    conn.execute(
                        """
                        INSERT INTO uploads(clip_id, youtube_id, title, privacy, status, uploaded_at)
                        VALUES (?, ?, ?, 'public', 'uploaded', ?)
                        """,
                        (clip_id, vid_id, title, iso_time),
                    )
                    counts["uploaded_videos"] += 1

    # 4. upload_queue.json
    q_file = src_dir / "upload_queue.json"
    if q_file.exists():
        try:
            items = json.loads(q_file.read_text(encoding="utf-8"))
            if isinstance(items, list):
                for item_path in items:
                    if isinstance(item_path, str) and item_path.strip():
                        clip_id = record_clip(item_path.strip(), db_path=db_path)
                        if not is_clip_uploaded(item_path.strip(), db_path=db_path):
                            queue_upload(clip_id, privacy="private", db_path=db_path)
                            counts["upload_queue"] += 1
        except (OSError, json.JSONDecodeError):
            pass

    # 5. settings_override.json -> settings.json
    old_settings = src_dir / "settings_override.json"
    target_settings = get_settings_file()
    if old_settings.exists() and not target_settings.exists():
        try:
            raw_ov = json.loads(old_settings.read_text(encoding="utf-8"))
            if isinstance(raw_ov, dict):
                key_map = {
                    "CURRENT_NICHE": "current_niche",
                    "AFFILIATE_LINK": "affiliate_link",
                    "WATERMARK_TEXT": "watermark_text",
                    "CHANNEL_NAME": "channel_name",
                    "AUTO_UPLOAD_IMMEDIATELY": "auto_upload_immediately",
                    "LAYOUT_MODE": "layout_mode",
                    "FACECAM_CORNER": "facecam_corner",
                    "SOURCE_POLICY": "source_policy",
                    "LICENSE_PERMISSION_GRANTED": "license_permission_granted",
                    "LICENSE_ATTRIBUTION": "license_attribution",
                    "OWN_CHANNEL_URLS": "own_channel_urls",
                }
                mapped = {key_map.get(k, k): v for k, v in raw_ov.items()}
                target_settings.parent.mkdir(parents=True, exist_ok=True)
                target_settings.write_text(json.dumps(mapped, indent=2), encoding="utf-8")
                set_db_settings_bulk(mapped, db_path=db_path)
                counts["settings_override"] = len(mapped)
        except (OSError, json.JSONDecodeError):
            pass

    set_db_setting("_legacy_migrated", "1", db_path=db_path)
    set_db_setting("_legacy_migrated_at", now, db_path=db_path)
    return counts
