"""
/* Hallmark · shape: app screen · genre: modern-minimal · theme: Ultraviolet (night)
 * nav: workbench · signature: live waveform timeline & stream monitor · states: hover, focus-visible, active
 * axes: night/geometric-sans/cool · posture: committed · contrast: pass · v2.0.0 */
/* Hallmark · pre-emit critique: P5 H5 E5 S5 R5 V5 · weakest: form spacing, settled with 8px scale */

ClipBot Studio — Decoupled Local-First Vertical Video Automation UI
Streamlit strictly inserts jobs, persists settings, and renders live SQLite/log state.
"""

from __future__ import annotations

import json
import os
import time
from pathlib import Path

import streamlit as st

import storage_manager
from core import config as core_config
from core import db as core_db
from core.logging_setup import setup_logging
from core.paths import (
    get_client_secrets_path,
    get_clips_dir,
    get_log_file,
    get_shorts_dir,
    get_youtube_token_path,
    safe_join,
)

log = setup_logging("ui")

core_db.init_db()
core_db.migrate_legacy_flat_files()

STAGE_PROGRESS = {
    "queued": 0.05,
    "downloading": 0.20,
    "detecting": 0.40,
    "clipping": 0.60,
    "formatting": 0.80,
    "queueing": 0.92,
    "completed": 1.0,
    "cancelled": 0.0,
    "failed": 0.0,
}

st.set_page_config(
    page_title="clipbot studio",
    page_icon="■",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ─── HALLMARK ULTRAVIOLET (NIGHT) DESIGN SYSTEM ───────────────────────────────
st.markdown(
    """
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Outfit:wght@300;400;500;600&family=Onest:wght@400;500;600&family=JetBrains+Mono:wght@400;500&display=swap" rel="stylesheet">

<style>
    :root {
        --color-bg: #09080e;
        --color-surface: #12101a;
        --color-surface-hover: #191724;
        --color-surface-elevated: #1f1c2e;
        --color-surface-card: #14121d;
        --color-ink: #f1eff8;
        --color-ink-secondary: #c2bed4;
        --color-muted: #847e9e;
        --color-rule: #262235;
        --color-rule-active: #4a4166;
        --color-accent: #7c4dff;
        --color-accent-deep: #6536e8;
        --color-accent-soft: rgba(124, 77, 255, 0.12);
        --color-accent-ink: #ffffff;
        --color-success: #10b981;
        --color-warning: #f59e0b;
        --font-display: 'Outfit', -apple-system, sans-serif;
        --font-body: 'Onest', -apple-system, sans-serif;
        --font-mono: 'JetBrains Mono', monospace;
        --radius-sm: 6px;
        --radius-card: 14px;
        --radius-pill: 999px;
        --ease-out: cubic-bezier(0.16, 1, 0.3, 1);
        --dur-short: 150ms;
    }

    html, body {
        overflow-x: clip !important;
        background-color: var(--color-bg) !important;
    }
    .stApp {
        background-color: var(--color-bg) !important;
        color: var(--color-ink) !important;
        font-family: var(--font-body) !important;
        letter-spacing: -0.01em;
    }
    .block-container {
        padding-top: 1.5rem !important;
        padding-bottom: 2.5rem !important;
        max-width: 1380px !important;
    }
    h1, h2, h3, h4, h5, h6 {
        font-family: var(--font-display) !important;
        font-weight: 500 !important;
        letter-spacing: -0.025em !important;
        color: var(--color-ink) !important;
    }
    .brand-wordmark {
        font-family: var(--font-display);
        font-size: 26px;
        font-weight: 600;
        letter-spacing: -0.03em;
        color: var(--color-ink);
        display: flex;
        align-items: center;
        gap: 10px;
    }
    .brand-mark {
        width: 14px;
        height: 14px;
        border-radius: 3px;
        background-color: var(--color-accent);
    }
    .brand-subhead {
        font-size: 13.5px;
        color: var(--color-muted);
        margin-top: 2px;
        margin-bottom: 24px;
        font-weight: 400;
    }
    .metric-row {
        display: grid;
        grid-template-columns: repeat(4, 1fr);
        gap: 14px;
        margin-bottom: 24px;
    }
    .metric-tile {
        background-color: var(--color-surface);
        border: 1px solid var(--color-rule);
        border-radius: var(--radius-card);
        padding: 16px 20px;
        transition: border-color var(--dur-short) var(--ease-out);
    }
    .metric-tile:hover {
        border-color: var(--color-rule-active);
    }
    .metric-title {
        font-size: 11px;
        font-weight: 500;
        text-transform: lowercase;
        color: var(--color-muted);
        letter-spacing: 0.02em;
    }
    .metric-value {
        font-family: var(--font-display);
        font-size: 22px;
        font-weight: 500;
        color: var(--color-ink);
        margin-top: 6px;
    }
    .workbench-panel {
        background-color: var(--color-surface);
        border: 1px solid var(--color-rule);
        border-radius: var(--radius-card);
        padding: 24px;
        margin-bottom: 20px;
    }
    .pill {
        display: inline-flex;
        align-items: center;
        gap: 6px;
        padding: 4px 12px;
        border-radius: var(--radius-pill);
        font-size: 11.5px;
        font-weight: 500;
        text-transform: lowercase;
        letter-spacing: 0;
    }
    .pill-active {
        background-color: rgba(16, 185, 129, 0.12);
        color: #34d399;
        border: 1px solid rgba(16, 185, 129, 0.28);
    }
    .pill-pending {
        background-color: rgba(124, 77, 255, 0.12);
        color: #b39ddb;
        border: 1px solid rgba(124, 77, 255, 0.28);
    }
    .pill-warning {
        background-color: rgba(245, 158, 11, 0.12);
        color: #fbbf24;
        border: 1px solid rgba(245, 158, 11, 0.28);
    }
    .stTabs [data-baseweb="tab-list"] {
        gap: 4px;
        background-color: var(--color-surface) !important;
        border-radius: var(--radius-pill);
        padding: 4px;
        border: 1px solid var(--color-rule);
        margin-bottom: 24px;
    }
    .stTabs [data-baseweb="tab"] {
        border-radius: var(--radius-pill) !important;
        color: var(--color-muted) !important;
        font-family: var(--font-display) !important;
        font-weight: 500 !important;
        font-size: 13px !important;
        text-transform: lowercase !important;
        padding: 8px 18px !important;
        border: none !important;
        transition: background-color var(--dur-short) var(--ease-out), color var(--dur-short) var(--ease-out) !important;
    }
    .stTabs [aria-selected="true"] {
        background-color: var(--color-surface-hover) !important;
        color: var(--color-ink) !important;
        border: 1px solid var(--color-rule-active) !important;
    }
    .stButton > button[kind="primary"] {
        background-color: var(--color-accent) !important;
        color: var(--color-accent-ink) !important;
        border: 1px solid var(--color-accent-deep) !important;
        border-radius: var(--radius-pill) !important;
        font-family: var(--font-display) !important;
        font-weight: 500 !important;
        font-size: 13.5px !important;
        text-transform: lowercase !important;
        padding: 10px 22px !important;
        transition: background-color var(--dur-short) var(--ease-out), transform var(--dur-short) var(--ease-out) !important;
    }
    .stButton > button[kind="primary"]:hover {
        background-color: var(--color-accent-deep) !important;
        transform: translateY(-1px) !important;
    }
    .stButton > button {
        background-color: var(--color-surface-hover) !important;
        color: var(--color-ink) !important;
        border: 1px solid var(--color-rule) !important;
        border-radius: var(--radius-pill) !important;
        font-family: var(--font-display) !important;
        font-weight: 500 !important;
        font-size: 13px !important;
        text-transform: lowercase !important;
        transition: background-color var(--dur-short) var(--ease-out), border-color var(--dur-short) var(--ease-out) !important;
    }
    .stButton > button:hover {
        border-color: var(--color-rule-active) !important;
        background-color: var(--color-surface-elevated) !important;
    }
    button:focus-visible {
        outline: 2px solid var(--color-accent) !important;
        outline-offset: 2px !important;
    }
    .stTextInput input, .stTextArea textarea, .stSelectbox select {
        background-color: var(--color-surface-card) !important;
        border: 1px solid var(--color-rule) !important;
        color: var(--color-ink) !important;
        border-radius: 8px !important;
        font-family: var(--font-body) !important;
        font-size: 13.5px !important;
    }
    .stTextInput input:focus-visible, .stTextArea textarea:focus-visible {
        border-color: var(--color-accent) !important;
        outline: none !important;
    }
    .video-card {
        background-color: var(--color-surface);
        border: 1px solid var(--color-rule);
        border-radius: var(--radius-card);
        padding: 18px;
        margin-bottom: 16px;
        transition: border-color var(--dur-short) var(--ease-out);
    }
    .video-card:hover {
        border-color: var(--color-rule-active);
    }
</style>
""",
    unsafe_allow_html=True,
)


# ─── STATE & AUTH HELPERS ─────────────────────────────────────────────────────

def check_youtube_auth() -> tuple[bool, str]:
    """Verify OAuth token JSON exists and is usable."""
    secrets_path = get_client_secrets_path()
    token_path = get_youtube_token_path()
    if not secrets_path.exists():
        return False, "missing client secrets"
    if not token_path.exists():
        return False, "authentication required"
    try:
        from google.oauth2.credentials import Credentials

        creds = Credentials.from_authorized_user_file(
            str(token_path),
            ["https://www.googleapis.com/auth/youtube.upload"],
        )
        if creds and creds.valid:
            return True, "connected"
        if creds and creds.expired and creds.refresh_token:
            return True, "token auto-refresh ready"
        return False, "token invalid"
    except Exception:
        return False, "re-authentication required (legacy token format)"


settings = core_config.get_settings()
auth_ok, auth_msg = check_youtube_auth()
quota = core_db.get_quota_status(
    daily_quota_units=settings.daily_quota_units,
    upload_cost=settings.upload_quota_cost,
)
storage_stats = storage_manager.get_storage_stats()
jobs_recent = core_db.list_jobs(limit=25)
active_jobs = [j for j in jobs_recent if j["status"] in {"pending", "running", "retry_wait"}]

# ─── SIDEBAR CHROME ───────────────────────────────────────────────────────────

with st.sidebar:
    st.markdown(
        """
    <div style="display:flex; align-items:center; gap:10px; margin-bottom:16px;">
        <div class="brand-mark"></div>
        <div style="font-family:var(--font-display); font-size:18px; font-weight:600; color:var(--color-ink);">clipbot studio</div>
    </div>
    """,
        unsafe_allow_html=True,
    )

    if auth_ok:
        st.markdown(f'<span class="pill pill-active">● youtube {auth_msg}</span>', unsafe_allow_html=True)
    else:
        st.markdown(f'<span class="pill pill-warning">▲ youtube {auth_msg}</span>', unsafe_allow_html=True)

    st.write("")
    st.caption(
        f"quota ({quota['date_pt']} PT): **{quota['units_used']:,} / {quota['daily_quota_units']:,} units** "
        f"(**{quota['uploads_remaining']}** uploads left)"
    )
    st.progress(min(1.0, quota["units_used"] / max(1, quota["daily_quota_units"])))

    st.divider()
    st.caption(f"local cache: **{storage_stats['total_used_mb']:.1f} mb** in use")
    st.caption(f"inventory: {storage_stats['shorts_count']} shorts · {storage_stats['clips_count']} raw clips")

    if st.button("clean raw cache", use_container_width=True):
        freed = storage_manager.prune_raw_streams()
        st.success(f"pruned raw stream cache ({freed} files cleared)")
        time.sleep(0.3)
        st.rerun()

    st.divider()
    st.caption(f"active preset: **{settings.current_niche}**")
    st.caption(f"watermark: **{settings.watermark_text}**")
    st.caption(f"source policy: **{settings.source_policy}**")
    st.caption(f"upload privacy: **{settings.privacy_status}**")
    st.caption(f"auto-queue upload: **{'enabled' if settings.auto_upload_immediately else 'manual approval'}**")


# ─── HEADER & METRICS STRIP ───────────────────────────────────────────────────

st.markdown(
    """
<div class="brand-wordmark">
    <div class="brand-mark"></div>
    clipbot studio
</div>
<div class="brand-subhead">local-first vertical video pipeline with background sqlite worker & youtube quota ledger</div>
""",
    unsafe_allow_html=True,
)

st.markdown(
    f"""
<div class="metric-row">
    <div class="metric-tile">
        <div class="metric-title">channel state</div>
        <div class="metric-value" style="color:{'#34d399' if auth_ok else '#fbbf24'};">
            {'connected' if auth_ok else 'setup required'}
        </div>
    </div>
    <div class="metric-tile">
        <div class="metric-title">quota remaining (pt)</div>
        <div class="metric-value">{quota['uploads_remaining']} left ({quota['remaining_units']:,} u)</div>
    </div>
    <div class="metric-tile">
        <div class="metric-title">active worker jobs</div>
        <div class="metric-value">{len(active_jobs)}</div>
    </div>
    <div class="metric-tile">
        <div class="metric-title">ready shorts</div>
        <div class="metric-value">{storage_stats['shorts_count']}</div>
    </div>
</div>
""",
    unsafe_allow_html=True,
)

st.markdown(
    f"""
<div class="workbench-panel" style="border-color: rgba(245, 158, 11, 0.35); padding: 14px 18px; margin-bottom: 18px; font-size: 13px; color: var(--color-ink-secondary);">
    <b style="color: #fbbf24;">compliance & platform policy notice:</b>
    only process footage you own (<code>own</code>), hold explicit written permission and attribution for (<code>licensed</code>), or upload locally (<code>local_upload</code>).
    automated re-uploading of third-party content violates youtube reused-content & copyright policies, and automated downloading may violate platform terms of service (yt-dlp).
    uploads default to <b>{settings.privacy_status}</b> until approved. active policy: <b>{settings.source_policy}</b>.
</div>
""",
    unsafe_allow_html=True,
)

# ─── PRIMARY WORKBENCH TABS ───────────────────────────────────────────────────

tab_studio, tab_jobs, tab_monitor, tab_library, tab_monetize, tab_settings = st.tabs(
    [
        "studio",
        f"worker queue ({len(active_jobs)})",
        "stream monitor",
        "shorts library",
        "monetization",
        "system & storage",
    ]
)

# ═══════════════════════════════════════════════════════════════════════════════
# TAB 1: STUDIO (ENQUEUE NON-BLOCKING RENDER JOBS)
# ═══════════════════════════════════════════════════════════════════════════════
with tab_studio:
    col_input, col_config = st.columns([3, 2])

    with col_input:
        st.markdown("<h3 style='font-size:16px; margin-bottom:12px;'>source material</h3>", unsafe_allow_html=True)
        input_type = st.radio(
            "choose source:",
            ["local upload", "existing clip", "stream url"],
            horizontal=True,
            label_visibility="collapsed",
        )

        video_url = ""
        uploaded_file = None
        selected_raw_clip = None
        start_sec = 0
        duration_min = min(5, settings.max_download_minutes)

        if input_type == "stream url":
            video_url = st.text_input(
                "stream or vod url:",
                placeholder="https://www.youtube.com/watch?v=... (slice downloaded only)",
            )
            c_s1, c_s2 = st.columns(2)
            with c_s1:
                start_sec = int(st.number_input("slice start offset (seconds):", min_value=0, value=0, step=30))
            with c_s2:
                duration_min = int(
                    st.number_input(
                        f"slice length (minutes, max {settings.max_download_minutes}):",
                        min_value=1,
                        max_value=settings.max_download_minutes,
                        value=min(5, settings.max_download_minutes),
                    )
                )
        elif input_type == "local upload":
            uploaded_file = st.file_uploader(
                f"drop raw video (max {settings.max_upload_size_mb} mb):",
                type=["mp4", "mov", "mkv"],
            )
        else:
            clips_root = get_clips_dir()
            raw_clips_list = sorted(list(clips_root.rglob("*.mp4")), key=os.path.getmtime, reverse=True)
            clip_options = [str(f.relative_to(clips_root)) for f in raw_clips_list if "_SHORT" not in f.name]
            if clip_options:
                chosen_clip_rel = st.selectbox("select local clip:", clip_options)
                selected_raw_clip = str(clips_root / chosen_clip_rel)
            else:
                st.caption("no raw clips found in data/clips")

        st.markdown("<h3 style='font-size:16px; margin-top:24px; margin-bottom:12px;'>composition & virality</h3>", unsafe_allow_html=True)

        col_lay, col_pos = st.columns(2)
        with col_lay:
            layout_labels = [
                "blurred dynamic backdrop (centered 16:9)",
                "split stacked (facecam top, gameplay bottom)",
                "split stacked (gameplay top, facecam bottom)",
            ]
            layout_map = {
                layout_labels[0]: "blurred",
                layout_labels[1]: "stacked_cam_top",
                layout_labels[2]: "stacked_cam_bot",
            }
            rev_layout = {v: k for k, v in layout_map.items()}
            default_layout_idx = layout_labels.index(rev_layout.get(settings.layout_mode, layout_labels[0]))
            layout_choice = st.selectbox("layout geometry:", layout_labels, index=default_layout_idx)

        with col_pos:
            corners = ["bottom-right", "bottom-left", "top-right", "top-left"]
            corner_choice = st.selectbox(
                "streamer camera inset corner:",
                corners,
                index=corners.index(settings.facecam_corner) if settings.facecam_corner in corners else 0,
            )

        col_sub, col_zoom = st.columns(2)
        with col_sub:
            sub_keys = list(core_config.SUBTITLE_STYLES.keys())
            sub_theme = st.selectbox(
                "subtitles palette:",
                sub_keys,
                index=sub_keys.index(settings.active_subtitle_style) if settings.active_subtitle_style in sub_keys else 0,
            )
        with col_zoom:
            enable_zoom = st.checkbox("climax punch-in zoom (1.14x)", value=settings.zoom_enabled)

        col_hook, col_up = st.columns(2)
        with col_hook:
            custom_hook = st.text_input("hook headline text (first 3.5s):", placeholder="auto sentiment if blank")
        with col_up:
            auto_upload_clip = st.checkbox(
                f"auto-queue {settings.privacy_status} upload after render",
                value=settings.auto_upload_immediately,
            )

    with col_config:
        st.markdown("<h3 style='font-size:16px; margin-bottom:12px;'>job configuration</h3>", unsafe_allow_html=True)
        st.markdown(
            f"""
        <div class="workbench-panel" style="font-size:13px; color:var(--color-ink-secondary); line-height:1.75;">
            <div>canvas: <b style="color:var(--color-ink);">1080 × 1920</b> (9:16 vertical, aspect-safe)</div>
            <div>framerate: <b style="color:var(--color-ink);">30 fps cfr</b> (aresample sync lock)</div>
            <div>captions: <b style="color:var(--color-ink);">{sub_theme.lower()}</b> (ass word highlight, 40px)</div>
            <div>hook banner: <b style="color:var(--color-ink);">{custom_hook.strip() if custom_hook.strip() else 'adaptive transcript hook'}</b></div>
            <div>retention zoom: <b style="color:var(--color-ink);">{'active (4.5s to 8.5s)' if enable_zoom else 'off'}</b></div>
            <div>upload privacy: <b style="color:var(--color-ink);">{settings.privacy_status}</b></div>
        </div>
        """,
            unsafe_allow_html=True,
        )

        enqueue_btn = st.button("queue render job", type="primary", use_container_width=True)

    if enqueue_btn:
        params = {
            "layout": layout_map[layout_choice],
            "corner": corner_choice,
            "subtitle_style": sub_theme,
            "hook_text": custom_hook.strip() or None,
            "zoom_enabled": bool(enable_zoom),
            "auto_upload": bool(auto_upload_clip),
            "start_sec": start_sec,
            "duration_min": duration_min,
        }

        if input_type == "stream url":
            url_clean = video_url.strip()
            if not url_clean or not url_clean.startswith(("http://", "https://")):
                st.error("provide a valid http/https stream or vod url")
            elif settings.source_policy == "local_upload":
                st.error("stream url blocked by active source_policy='local_upload'")
            else:
                jid = core_db.create_job(source=url_clean, source_type="url", params=params)
                st.success(f"queued url job #{jid} for background worker (slicing {duration_min}m from {start_sec}s)")
        elif input_type == "local upload":
            if not uploaded_file:
                st.error("select a video file to upload")
            else:
                size_bytes = getattr(uploaded_file, "size", 0) or len(uploaded_file.getbuffer())
                if size_bytes > settings.max_upload_size_mb * 1024 * 1024:
                    st.error(f"file exceeds {settings.max_upload_size_mb} mb upload limit")
                else:
                    try:
                        dest = safe_join(get_clips_dir(), uploaded_file.name, {".mp4", ".mov", ".mkv"})
                        dest.write_bytes(uploaded_file.getbuffer())
                        jid = core_db.create_job(source=str(dest), source_type="local_file", params=params)
                        st.success(f"saved {dest.name} and queued job #{jid} for background worker")
                    except ValueError as exc:
                        st.error(f"invalid upload file: {exc}")
        else:
            if not selected_raw_clip or not Path(selected_raw_clip).exists():
                st.error("select an existing clip to format")
            else:
                jid = core_db.create_job(source=selected_raw_clip, source_type="existing_clip", params=params)
                st.success(f"queued existing clip job #{jid} for background worker")


# ═══════════════════════════════════════════════════════════════════════════════
# TAB 2: WORKER QUEUE & LIVE LOG TAIL
# ═══════════════════════════════════════════════════════════════════════════════
with tab_jobs:
    c_j1, c_j2 = st.columns([3, 1])
    with c_j1:
        st.markdown("<h3 style='font-size:18px;'>background worker queue</h3>", unsafe_allow_html=True)
        st.caption("jobs run asynchronously in worker.py so the ui never freezes and crashes auto-resume")
    with c_j2:
        if st.button("refresh queue status", use_container_width=True):
            st.rerun()

    if not jobs_recent:
        st.info("no jobs in database yet. queue one from the studio tab.")
    else:
        for job in jobs_recent[:12]:
            jid = job["id"]
            status_val = job["status"]
            stage_val = job.get("stage") or "queued"
            progress_val = STAGE_PROGRESS.get(stage_val, 0.1)
            if status_val == "completed":
                progress_val = 1.0
            with st.container():
                st.markdown('<div class="video-card">', unsafe_allow_html=True)
                jc1, jc2, jc3 = st.columns([3, 1, 1])
                with jc1:
                    st.markdown(f"**job #{jid}** · `{job['source_type']}` · `{status_val}` ({stage_val})")
                    st.caption(f"source: {job['source']} · attempts: {job['attempts']}/{job['max_attempts']} · created: {job['created']}")
                    st.progress(progress_val)
                    if job.get("error"):
                        st.caption(f"last error: {job['error']}")
                with jc2:
                    if status_val in {"pending", "running", "retry_wait"} and st.button("cancel", key=f"cancel_{jid}"):
                        core_db.update_job_status(jid, "cancelled", stage="cancelled", error="Cancelled from UI")
                        st.rerun()
                with jc3:
                    if status_val in {"failed", "cancelled"} and st.button("retry", key=f"retry_{jid}"):
                        core_db.update_job_status(jid, "pending", stage="queued", attempts=0, error="")
                        st.rerun()
                st.markdown("</div>", unsafe_allow_html=True)

    st.divider()
    st.subheader("live worker log tail (last 40 lines)")
    log_path = get_log_file()
    if log_path.exists():
        lines = log_path.read_text(encoding="utf-8", errors="replace").splitlines()
        st.code("\n".join(lines[-40:]), language="log")
    else:
        st.caption("log file will appear when the worker or ui logs events.")


# ═══════════════════════════════════════════════════════════════════════════════
# TAB 3: STREAM MONITOR (POLICY-GUARDED DISCOVERY)
# ═══════════════════════════════════════════════════════════════════════════════
with tab_monitor:
    st.markdown("<h3 style='font-size:18px; margin-bottom:4px;'>policy-guarded stream monitor</h3>", unsafe_allow_html=True)
    st.caption("persists monitored feeds/keywords and queues an async discovery job under active source_policy")

    col_m1, col_m2 = st.columns([2, 1])

    with col_m1:
        channels_text = st.text_area(
            "channel urls (one per line — own channels or licensed creator URLs):",
            value="\n".join(settings.stream_sources),
            height=130,
        )
        keywords_text = st.text_area(
            "search keywords (only used when source_policy='licensed' with permission & attribution):",
            value="\n".join(settings.search_keywords),
            height=110,
        )

    with col_m2:
        st.subheader("actions")
        if st.button("save feeds & scan now", type="primary", use_container_width=True):
            parsed_channels = [line.strip() for line in channels_text.splitlines() if line.strip()]
            parsed_keywords = [line.strip() for line in keywords_text.splitlines() if line.strip()]
            updated = core_config.save_settings(
                {
                    "stream_sources": parsed_channels,
                    "search_keywords": parsed_keywords,
                    "own_channel_urls": parsed_channels if settings.source_policy == "own" else settings.own_channel_urls,
                }
            )
            import monitor

            allowed, reason = monitor.check_source_policy_allowed(
                source_policy=updated.source_policy,
                licensed_ok=updated.license_permission_granted,
                attribution=updated.license_attribution,
                own_channels=updated.own_channel_urls,
            )
            if not allowed:
                st.error(f"blocked by compliance guard: {reason}")
            else:
                jid = core_db.create_job(
                    source="stream_monitor_scan",
                    source_type="discover",
                    params={
                        "channels": parsed_channels,
                        "keywords": parsed_keywords,
                        "auto_upload": updated.auto_upload_immediately,
                    },
                )
                st.success(f"saved feeds and queued discovery job #{jid} in background worker")

        st.divider()
        st.caption(f"processed stream ids logged: **{core_db.count_processed_sources()}**")


# ═══════════════════════════════════════════════════════════════════════════════
# TAB 4: SHORTS LIBRARY & MANUAL APPROVE/PUBLISH
# ═══════════════════════════════════════════════════════════════════════════════
with tab_library:
    st.markdown("<h3 style='font-size:18px; margin-bottom:4px;'>rendered shorts inventory</h3>", unsafe_allow_html=True)
    st.caption("preview finished 9:16 shorts and explicitly approve & queue uploads")

    shorts_dir = get_shorts_dir()
    shorts_files = sorted(list(shorts_dir.glob("*_SHORT.mp4")), key=os.path.getmtime, reverse=True)
    uploaded_map = core_db.get_uploaded_map()

    if not shorts_files:
        st.info("no rendered shorts in data/shorts yet. queue a job in studio.")
    else:
        st.caption(f"inventory count: **{len(shorts_files)}** formatted shorts")
        for vid in shorts_files:
            base_stem = vid.stem
            up_row = uploaded_map.get(base_stem)
            vid_id = up_row.get("youtube_id") if up_row else None
            up_title = up_row.get("title") if up_row else None
            up_time = up_row.get("uploaded_at") if up_row else None
            size_mb = vid.stat().st_size / (1024 * 1024)

            with st.container():
                st.markdown('<div class="video-card">', unsafe_allow_html=True)
                c_vid, c_meta = st.columns([1, 2])
                with c_vid:
                    st.video(str(vid))
                    st.caption(f"{vid.name} · {size_mb:.1f} mb · 1080x1920")

                with c_meta:
                    if vid_id:
                        st.markdown(f'<span class="pill pill-active">published ({up_row.get("privacy", "private")})</span>', unsafe_allow_html=True)
                        st.markdown(f"url: [https://youtube.com/shorts/{vid_id}](https://youtube.com/shorts/{vid_id})")
                        st.caption(f"uploaded: {up_time}")
                    else:
                        st.markdown('<span class="pill pill-pending">awaiting manual approval</span>', unsafe_allow_html=True)

                    clip_title = st.text_input(
                        "title:",
                        value=up_title if up_title else settings.title_template.replace("{number}", base_stem[-8:]),
                        key=f"title_{base_stem}",
                    )
                    privacy_choice = st.selectbox(
                        "upload privacy:",
                        ["private", "unlisted", "public"],
                        index=["private", "unlisted", "public"].index(settings.privacy_status),
                        key=f"priv_{base_stem}",
                    )
                    confirm_reup = False
                    if vid_id:
                        confirm_reup = st.checkbox("confirm explicit re-upload of already published short", key=f"reup_{base_stem}")

                    c_b1, c_b2 = st.columns(2)
                    with c_b1:
                        disabled_pub = bool(vid_id and not confirm_reup)
                        if st.button(
                            f"approve & queue ({privacy_choice})",
                            key=f"up_{base_stem}",
                            type="primary" if not vid_id else "secondary",
                            disabled=disabled_pub,
                        ):
                            clip_id = core_db.record_clip(str(vid))
                            core_db.queue_upload(clip_id, title=clip_title.strip(), privacy=privacy_choice)
                            st.success("queued for background upload worker")
                            st.rerun()

                    with c_b2:
                        if st.button("delete short", key=f"del_{base_stem}"):
                            vid.unlink(missing_ok=True)
                            st.warning(f"deleted {vid.name}")
                            st.rerun()

                st.markdown("</div>", unsafe_allow_html=True)


# ═══════════════════════════════════════════════════════════════════════════════
# TAB 5: MONETIZATION, PRESETS & HOT-RELOAD SETTINGS
# ═══════════════════════════════════════════════════════════════════════════════
with tab_monetize:
    st.markdown("<h3 style='font-size:18px; margin-bottom:4px;'>monetization engine, compliance & templates</h3>", unsafe_allow_html=True)
    st.caption("all settings save to data/settings.json + sqlite and take effect on the very next render with zero restart")

    col_n1, col_n2 = st.columns(2)

    with col_n1:
        st.subheader("active niche & source policy")
        niche_keys = list(core_config.NICHE_PRESETS.keys())
        chosen_preset = st.selectbox(
            "select niche:",
            niche_keys,
            index=niche_keys.index(settings.current_niche) if settings.current_niche in niche_keys else 0,
        )
        p_info = core_config.NICHE_PRESETS[chosen_preset]

        source_policy_val = st.selectbox(
            "source policy:",
            ["own", "licensed", "local_upload"],
            index=["own", "licensed", "local_upload"].index(settings.source_policy),
        )
        own_channels_raw = st.text_area(
            "own channel urls (used when source_policy='own'):",
            value="\n".join(settings.own_channel_urls),
            height=75,
            disabled=(source_policy_val != "own"),
        )
        license_ok_val = st.checkbox(
            "i hold explicit written permission/license for third-party streams",
            value=settings.license_permission_granted,
            disabled=(source_policy_val != "licensed"),
        )
        license_attr_val = st.text_input(
            "attribution / credit text (required for 'licensed'):",
            value=settings.license_attribution,
            disabled=(source_policy_val != "licensed"),
        )

        st.subheader("branding, privacy & links")
        privacy_default = st.selectbox(
            "default upload privacy:",
            ["private", "unlisted", "public"],
            index=["private", "unlisted", "public"].index(settings.privacy_status),
        )
        auto_up_optin = st.checkbox(
            "auto-queue uploads after rendering (opt-in)",
            value=settings.auto_upload_immediately,
        )
        affiliate_url = st.text_input("whop community / affiliate link:", value=settings.affiliate_link)
        watermark = st.text_input("watermark handle:", value=settings.watermark_text)
        channel_name = st.text_input("channel name:", value=settings.channel_name)

    with col_n2:
        st.subheader("metadata & retention settings")
        use_preset_defaults = chosen_preset != settings.current_niche
        t_temp = st.text_input(
            "title template:",
            value=p_info["title_template"] if use_preset_defaults else settings.title_template,
        )
        d_temp = st.text_area(
            "description template:",
            value=p_info["desc_template"] if use_preset_defaults else settings.description_template,
            height=170,
        )
        t_tags = st.text_input(
            "default tags (comma-separated):",
            value=", ".join(p_info["tags"] if use_preset_defaults else settings.default_tags),
        )
        retain_sources = st.checkbox(
            "retain downloaded raw source videos after clipping",
            value=settings.retain_source_files,
        )
        whisper_size = st.selectbox(
            "faster-whisper model size:",
            ["tiny", "base", "small"],
            index=["tiny", "base", "small"].index(settings.whisper_model_size)
            if settings.whisper_model_size in ["tiny", "base", "small"]
            else 1,
        )

    if st.button("save settings (applies immediately)", type="primary"):
        tags_list = [t.strip() for t in t_tags.split(",") if t.strip()]
        own_list = [u.strip() for u in own_channels_raw.splitlines() if u.strip()]
        core_config.save_settings(
            {
                "current_niche": chosen_preset,
                "affiliate_link": affiliate_url.strip(),
                "watermark_text": watermark.strip(),
                "channel_name": channel_name.strip(),
                "title_template": t_temp.strip(),
                "description_template": d_temp,
                "default_tags": tags_list,
                "source_policy": source_policy_val,
                "own_channel_urls": own_list,
                "license_permission_granted": bool(license_ok_val),
                "license_attribution": license_attr_val.strip(),
                "privacy_status": privacy_default,
                "auto_upload_immediately": bool(auto_up_optin),
                "retain_source_files": bool(retain_sources),
                "whisper_model_size": whisper_size,
            }
        )
        st.success("settings saved and hot-reloaded — no restart needed")
        time.sleep(0.3)
        st.rerun()


# ═══════════════════════════════════════════════════════════════════════════════
# TAB 6: SYSTEM, QUOTA LEDGER & STORAGE HYGIENE
# ═══════════════════════════════════════════════════════════════════════════════
with tab_settings:
    st.markdown("<h3 style='font-size:18px; margin-bottom:4px;'>system health & storage hygiene</h3>", unsafe_allow_html=True)

    col_q1, col_q2 = st.columns(2)
    with col_q1:
        st.subheader("youtube upload quota ledger")
        st.markdown(
            f"""
        <div style="font-size:13px; color:var(--color-ink-secondary); line-height:1.7;">
            • <b>daily api allowance:</b> {quota['daily_quota_units']:,} units/day (resets midnight Pacific Time)<br>
            • <b>cost per videos.insert:</b> {quota['upload_quota_cost']:,} units (~{quota['daily_quota_units'] // quota['upload_quota_cost']} uploads/day max)<br>
            • <b>used today ({quota['date_pt']} PT):</b> {quota['units_used']:,} units ({quota['uploads_remaining']} uploads remaining)<br><br>
            unverified Google Cloud projects restrict uploads to <b>private</b> until passing the YouTube API Services compliance audit.
        </div>
        """,
            unsafe_allow_html=True,
        )

        st.divider()
        st.subheader("oauth credentials state")
        st.code(f"secrets: {get_client_secrets_path()}\ntoken:   {get_youtube_token_path()}", language="text")
        if st.button("verify credentials connection"):
            try:
                import uploader

                uploader._get_youtube_service()
                st.success("connected to youtube data api v3")
            except Exception as exc:
                st.error(f"verification failed: {exc}")

    with col_q2:
        st.subheader("storage consumption")
        curr_stats = storage_manager.get_storage_stats()
        st.caption(f"total disk usage: **{curr_stats['total_used_mb']:.1f} mb**")
        st.caption(f"formatted shorts: **{curr_stats['shorts_size_mb']:.1f} mb** ({curr_stats['shorts_count']} files)")
        st.caption(f"raw clips: **{curr_stats['clips_size_mb']:.1f} mb** ({curr_stats['clips_count']} files)")

        if st.button("prune raw stream segments", use_container_width=True):
            freed = storage_manager.prune_raw_streams()
            st.success(f"pruned raw streams cache ({freed} files removed)")
            time.sleep(0.3)
            st.rerun()

        if st.button("deep clean: prune temp files", use_container_width=True):
            res = storage_manager.prune_all_cache(keep_shorts=True)
            st.info(f"prune complete: {json.dumps(res)}")
            time.sleep(0.3)
            st.rerun()
