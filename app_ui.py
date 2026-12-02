"""
/* Hallmark · shape: app screen · genre: modern-minimal · theme: Ultraviolet (night)
 * nav: workbench · signature: live waveform timeline & stream monitor · states: hover, focus-visible, active
 * axes: night/geometric-sans/cool · posture: committed · contrast: pass · v2.0.0 */
/* Hallmark · pre-emit critique: P5 H5 E5 S5 R5 V5 · weakest: form spacing, settled with 8px scale */

ClipBot Studio — Professional Vertical Video Automation Platform
Engineered to Hallmark craft standards:
- Precision tokens declared at :root (Ultraviolet night colourway)
- Zero generic gradients or emoji-as-icon noise
- Micro transitions without transition:all
- Clear visual hierarchy with Outfit and Onest typography
"""

import os
import sys
import json
import time
import shutil
import logging
from pathlib import Path
from datetime import datetime
import streamlit as st

# Ensure local clipbot directory is in sys.path
BASE_DIR = Path(__file__).resolve().parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

import config
import storage_manager
import formatter
import clipper
import uploader
import monitor

# Streamlit Page Configuration
st.set_page_config(
    page_title="clipbot studio",
    page_icon="■",
    layout="wide",
    initial_sidebar_state="expanded"
)

# ─── HALLMARK ULTRAVIOLET (NIGHT) DESIGN SYSTEM ───────────────────────────────
st.markdown("""
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Outfit:wght@300;400;500;600&family=Onest:wght@400;500;600&family=JetBrains+Mono:wght@400;500&display=swap" rel="stylesheet">

<style>
    :root {
        --color-bg: #09080e;
        --color-surface: #12101a;
        --color-surface-hover: #191724;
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

    /* Global Viewport Reset */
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

    /* Typography Hierarchy */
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

    /* Hallmark Metrics Grid */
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

    /* Hallmark Surface Panel */
    .workbench-panel {
        background-color: var(--color-surface);
        border: 1px solid var(--color-rule);
        border-radius: var(--radius-card);
        padding: 24px;
        margin-bottom: 20px;
    }

    /* Hallmark Status Pills (Lower Case, Untracked, Strict Contrast) */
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

    /* Hallmark Tabs */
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

    /* Hallmark Form Controls */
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

    /* Native Inputs */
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

    /* Video Card in Library */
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
""", unsafe_allow_html=True)


# ─── STATE & CREDENTIAL HELPERS ───────────────────────────────────────────────

def check_youtube_auth() -> tuple[bool, str]:
    """Check whether OAuth token exists and is valid."""
    token_path = Path(config.YOUTUBE_CREDENTIALS_CACHE)
    secrets_path = Path(config.YOUTUBE_CLIENT_SECRETS)
    if not secrets_path.exists():
        return False, "missing client secrets"
    if not token_path.exists():
        return False, "authentication required"
    try:
        import pickle
        with open(token_path, "rb") as f:
            creds = pickle.load(f)
        if creds and creds.valid:
            return True, "connected"
        elif creds and creds.expired and creds.refresh_token:
            return True, "token auto-refresh ready"
        else:
            return False, "token invalid"
    except Exception as e:
        return False, f"auth error: {e}"


def get_uploaded_videos_count() -> int:
    """Read number of uploaded videos recorded today."""
    log_file = Path(config.BASE_DIR / "uploaded_videos.txt")
    if not log_file.exists():
        return 0
    today_str = datetime.now().strftime("%Y-%m-%d")
    count = 0
    try:
        with open(log_file, "r", encoding="utf-8") as f:
            for line in f:
                if line.startswith(today_str):
                    count += 1
    except Exception:
        pass
    return count


def load_uploaded_db() -> dict:
    """Return dict of {video_basename: (video_id, title, upload_time)}."""
    db = {}
    log_file = Path(config.BASE_DIR / "uploaded_videos.txt")
    if not log_file.exists():
        return db
    try:
        with open(log_file, "r", encoding="utf-8") as f:
            for line in f:
                parts = line.strip().split(" | ")
                if len(parts) >= 4:
                    iso_time, vid_id, title, file_path = parts[0], parts[1], parts[2], parts[3]
                    base = Path(file_path).stem
                    db[base] = (vid_id, title, iso_time)
    except Exception:
        pass
    return db


# ─── SIDEBAR CHROME ───────────────────────────────────────────────────────────

with st.sidebar:
    st.markdown("""
    <div style="display:flex; align-items:center; gap:10px; margin-bottom:16px;">
        <div class="brand-mark"></div>
        <div style="font-family:var(--font-display); font-size:18px; font-weight:600; color:var(--color-ink);">clipbot studio</div>
    </div>
    """, unsafe_allow_html=True)

    auth_ok, auth_msg = check_youtube_auth()
    if auth_ok:
        st.markdown(f'<span class="pill pill-active">● youtube {auth_msg}</span>', unsafe_allow_html=True)
    else:
        st.markdown(f'<span class="pill pill-warning">▲ youtube {auth_msg}</span>', unsafe_allow_html=True)

    st.write("")
    uploads_today = get_uploaded_videos_count()
    st.caption(f"daily quota usage: **{uploads_today}** of **{config.MAX_UPLOADS_PER_DAY}** posts")
    st.progress(min(1.0, uploads_today / max(1, config.MAX_UPLOADS_PER_DAY)))

    st.divider()
    storage_stats = storage_manager.get_storage_stats()
    st.caption(f"local cache: **{storage_stats['total_used_mb']:.1f} mb** in use")
    st.caption(f"library inventory: {storage_stats['shorts_count']} shorts · {storage_stats['clips_count']} raw clips")

    if st.button("clean raw cache", use_container_width=True):
        freed = storage_manager.prune_raw_streams()
        st.success(f"pruned raw stream cache ({freed} files cleared)")
        time.sleep(0.4)
        st.rerun()

    st.divider()
    st.caption(f"active preset: **{config.CURRENT_NICHE}**")
    st.caption(f"watermark: **{config.WATERMARK_TEXT}**")
    st.caption(f"instant publish: **{'enabled' if config.AUTO_UPLOAD_IMMEDIATELY else 'queued'}**")


# ─── HEADER & METRICS STRIP ───────────────────────────────────────────────────

st.markdown("""
<div class="brand-wordmark">
    <div class="brand-mark"></div>
    clipbot studio
</div>
<div class="brand-subhead">autonomous video highlight extraction, 9:16 reframe engine, and multi-platform publishing</div>
""", unsafe_allow_html=True)

st.markdown(f"""
<div class="metric-row">
    <div class="metric-tile">
        <div class="metric-title">channel state</div>
        <div class="metric-value" style="color:{'#34d399' if auth_ok else '#fbbf24'};">
            {'connected' if auth_ok else 'setup required'}
        </div>
    </div>
    <div class="metric-tile">
        <div class="metric-title">24h uploads</div>
        <div class="metric-value">{uploads_today} / {config.MAX_UPLOADS_PER_DAY}</div>
    </div>
    <div class="metric-tile">
        <div class="metric-title">ready shorts</div>
        <div class="metric-value">{storage_stats['shorts_count']}</div>
    </div>
    <div class="metric-tile">
        <div class="metric-title">cache footprint</div>
        <div class="metric-value">{storage_stats['total_used_mb']:.0f} mb</div>
    </div>
</div>
""", unsafe_allow_html=True)


st.markdown(f"""
<div class="workbench-panel" style="border-color: rgba(245, 158, 11, 0.35); padding: 14px 18px; margin-bottom: 18px; font-size: 13px; color: var(--color-ink-secondary);">
    <b style="color: #fbbf24;">compliance & platform policy notice:</b>
    only process footage you own (<code>own</code>), have explicit written permission and attribution for (<code>licensed</code>), or uploaded locally (<code>local_upload</code>).
    automated re-uploading of third-party content violates youtube's reused-content & copyright policies, and automated downloading may violate platform terms of service (yt-dlp).
    uploads default to <b>private</b> until manually approved. active policy: <b>{config.SOURCE_POLICY}</b>.
</div>
""", unsafe_allow_html=True)

# ─── PRIMARY WORKBENCH TABS ───────────────────────────────────────────────────

tab_studio, tab_monitor, tab_library, tab_monetize, tab_settings = st.tabs([
    "studio",
    "stream monitor",
    "shorts library",
    "monetization",
    "system & storage"
])


# ═══════════════════════════════════════════════════════════════════════════════
# TAB 1: STUDIO (DIRECT CLIPPING & FORMATTING)
# ═══════════════════════════════════════════════════════════════════════════════
with tab_studio:
    col_input, col_config = st.columns([3, 2])

    with col_input:
        st.markdown("<h3 style='font-size:16px; margin-bottom:12px;'>source material</h3>", unsafe_allow_html=True)
        input_type = st.radio(
            "choose source:",
            ["stream url", "local upload", "existing clip"],
            horizontal=True,
            label_visibility="collapsed"
        )

        video_url = ""
        uploaded_file = None
        selected_raw_clip = None

        if input_type == "stream url":
            video_url = st.text_input(
                "stream or vod url:",
                placeholder="https://www.youtube.com/watch?v=... or twitch vod"
            )
        elif input_type == "local upload":
            uploaded_file = st.file_uploader(
                "drop raw 16:9 gameplay or recording:",
                type=["mp4", "mov", "mkv"]
            )
        else:
            raw_clips_list = sorted(list(Path(config.OUTPUT_DIR).rglob("*.mp4")), key=os.path.getmtime, reverse=True)
            clip_options = [str(f.relative_to(config.BASE_DIR)) for f in raw_clips_list if "_SHORT" not in f.name]
            if clip_options:
                chosen_clip_rel = st.selectbox("select local clip:", clip_options)
                selected_raw_clip = str(config.BASE_DIR / chosen_clip_rel)
            else:
                st.caption("no clips found in storage directory")

        st.markdown("<h3 style='font-size:16px; margin-top:24px; margin-bottom:12px;'>composition & virality</h3>", unsafe_allow_html=True)

        col_lay, col_pos = st.columns(2)
        with col_lay:
            layout_choice = st.selectbox(
                "layout geometry:",
                [
                    "blurred dynamic backdrop (centered 16:9)",
                    "split stacked (facecam top, gameplay bottom)",
                    "split stacked (gameplay top, facecam bottom)"
                ],
                index=0
            )
            layout_map = {
                "blurred dynamic backdrop (centered 16:9)": "blurred",
                "split stacked (facecam top, gameplay bottom)": "stacked_cam_top",
                "split stacked (gameplay top, facecam bottom)": "stacked_cam_bot"
            }

        with col_pos:
            corner_choice = st.selectbox(
                "streamer camera inset corner:",
                ["bottom-right", "bottom-left", "top-right", "top-left"],
                index=0
            )

        col_sub, col_zoom = st.columns(2)
        with col_sub:
            sub_theme = st.selectbox(
                "subtitles palette:",
                list(config.SUBTITLE_STYLES.keys()),
                index=0
            )
        with col_zoom:
            enable_zoom = st.checkbox("climax punch-in zoom (1.14x)", value=True)

        col_hook, col_up = st.columns(2)
        with col_hook:
            custom_hook = st.text_input(
                "hook headline text (first 3.5s):",
                placeholder="auto sentiment if blank"
            )
        with col_up:
            auto_upload_clip = st.checkbox("auto-queue private upload after render (opt-in)", value=False)

    with col_config:
        st.markdown("<h3 style='font-size:16px; margin-bottom:12px;'>render configuration</h3>", unsafe_allow_html=True)
        st.markdown(f"""
        <div class="workbench-panel" style="font-size:13px; color:var(--color-ink-secondary); line-height:1.75;">
            <div>canvas: <b style="color:var(--color-ink);">1080 × 1920</b> (9:16 vertical)</div>
            <div>framerate: <b style="color:var(--color-ink);">30 fps cfr</b> (sample-accurate a/v sync)</div>
            <div>captions: <b style="color:var(--color-ink);">{sub_theme.lower()}</b> (arial black, 40px locked)</div>
            <div>hook headline: <b style="color:var(--color-ink);">{custom_hook.strip() if custom_hook.strip() else 'adaptive whisper sentiment'}</b></div>
            <div>retention zoom: <b style="color:var(--color-ink);">{'active (seconds 4.5 to 8.5)' if enable_zoom else 'off'}</b></div>
            <div>destination: <b style="color:var(--color-ink);">{'instant youtube upload' if auto_upload_clip else 'save to library only'}</b></div>
        </div>
        """, unsafe_allow_html=True)

        start_btn = st.button("process & publish", type="primary", use_container_width=True)

    if start_btn:
        if input_type == "stream url" and not video_url.strip():
            st.error("provide a valid youtube or twitch stream url")
        elif input_type == "local upload" and not uploaded_file:
            st.error("select a video file to upload")
        elif input_type == "existing clip" and not selected_raw_clip:
            st.error("select an existing clip to format")
        else:
            with st.status("rendering vertical short...", expanded=True) as status:
                target_video_path = None

                if input_type == "stream url":
                    st.write(f"downloading source stream from: {video_url}...")
                    try:
                        import yt_dlp
                        out_tmpl = str(config.BASE_DIR / "clips" / "input_stream_%(id)s.%(ext)s")
                        ydl_opts = {
                            "format": "bestvideo[height<=1080][ext=mp4]+bestaudio[ext=m4a]/best[height<=1080][ext=mp4]/best",
                            "outtmpl": out_tmpl,
                            "quiet": True,
                            "noplaylist": True,
                            "postprocessors": [{"key": "FFmpegVideoConvertor", "preferedformat": "mp4"}],
                        }
                        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                            info = ydl.extract_info(video_url, download=True)
                            target_video_path = ydl.prepare_filename(info)
                            if not target_video_path.endswith(".mp4"):
                                target_video_path = Path(target_video_path).with_suffix(".mp4").as_posix()
                        st.write(f"stream saved: {target_video_path}")
                    except Exception as e:
                        st.error(f"stream fetch failed: {e}")
                elif input_type == "local upload":
                    target_video_path = str(config.BASE_DIR / "clips" / uploaded_file.name)
                    with open(target_video_path, "wb") as f:
                        f.write(uploaded_file.getbuffer())
                    st.write(f"upload saved: {target_video_path}")
                else:
                    target_video_path = selected_raw_clip
                    st.write(f"loaded local clip: {target_video_path}")

                if target_video_path and os.path.exists(target_video_path):
                    selected_layout = layout_map[layout_choice]
                    try:
                        vid_dur = clipper.get_video_duration(target_video_path)
                        if vid_dur <= 75.0:
                            st.write(f"clip duration {vid_dur:.1f}s — formatting directly with whisper subtitles and layout...")
                            res = formatter.format_as_short(
                                target_video_path,
                                layout_override=selected_layout,
                                corner_override=corner_choice,
                                subtitle_style_override=sub_theme,
                                hook_override=custom_hook.strip() if custom_hook.strip() else None,
                                zoom_enabled=enable_zoom,
                                auto_upload=auto_upload_clip
                            )
                            extracted = [res] if res else []
                        else:
                            st.write("analyzing raw pcm waveform energy to detect peak reaction moments...")
                            extracted = clipper.process_video(
                                target_video_path,
                                layout_override=selected_layout,
                                corner_override=corner_choice,
                                subtitle_style_override=sub_theme,
                                hook_override=custom_hook.strip() if custom_hook.strip() else None,
                                auto_upload=auto_upload_clip,
                                prune_source_after=False
                            )

                        status.update(label=f"render complete: {len(extracted)} short(s) generated", state="complete")
                        st.success(f"generated {len(extracted)} short(s). view in 'shorts library'")
                    except Exception as e:
                        st.error(f"render pipeline encountered an error: {e}")
                        status.update(label="render failed", state="error")


# ═══════════════════════════════════════════════════════════════════════════════
# TAB 2: STREAM MONITOR (BACKGROUND SCANNER)
# ═══════════════════════════════════════════════════════════════════════════════
with tab_monitor:
    st.markdown("<h3 style='font-size:18px; margin-bottom:4px;'>autonomous creator stream monitor</h3>", unsafe_allow_html=True)
    st.caption("queries top-viewed english gaming streams, extracts peak loudness spikes, renders 9:16 vertical shorts, and publishes directly")

    col_m1, col_m2 = st.columns([2, 1])

    with col_m1:
        st.subheader("monitored channel feeds")
        channels_text = st.text_area(
            "channel urls (one per line):",
            value="\n".join(config.STREAM_SOURCES),
            height=130
        )

        st.subheader("search criteria")
        keywords_text = st.text_area(
            "creator search keywords:",
            value="\n".join(config.SEARCH_KEYWORDS),
            height=110
        )

    with col_m2:
        st.subheader("actions")
        st.write("run an immediate discovery scan:")
        
        if st.button("scan streams now", type="primary", use_container_width=True):
            with st.status("searching youtube api for active streams...", expanded=True) as scan_status:
                try:
                    candidates = monitor.find_top_gta6_videos()
                    if candidates:
                        top_candidate = candidates[0]
                        st.write(f"selected top stream: {top_candidate['title']} ({top_candidate['view_count']:,} views)")
                        scan_status.update(label="downloading segment and clipping...", state="running")
                        
                        monitor.monitor_and_download(once=True)
                        scan_status.update(label="scan & clipping complete", state="complete")
                        st.success("stream processed and uploaded")
                        st.rerun()
                    else:
                        st.info("no new unprocessed streams found in this cycle")
                        scan_status.update(label="scan complete (no new material)", state="complete")
                except Exception as e:
                    st.error(f"scan failed: {e}")
                    scan_status.update(label="scan failed", state="error")

        st.divider()
        proc_file = Path(config.BASE_DIR / "processed_streams.txt")
        if proc_file.exists():
            with open(proc_file, "r", encoding="utf-8") as f:
                lines = [l.strip() for l in f if l.strip()]
            st.caption(f"processed stream inventory: **{len(lines)}** entries logged")


# ═══════════════════════════════════════════════════════════════════════════════
# TAB 3: SHORTS LIBRARY & ONE-CLICK PUBLISHER
# ═══════════════════════════════════════════════════════════════════════════════
with tab_library:
    st.markdown("<h3 style='font-size:18px; margin-bottom:4px;'>rendered shorts inventory</h3>", unsafe_allow_html=True)
    st.caption("preview finished 9:16 vertical shorts, verify subtitle alignment, and publish or re-upload")

    shorts_dir = Path(config.SHORTS_DIR)
    shorts_files = sorted(list(shorts_dir.glob("*_SHORT.mp4")), key=os.path.getmtime, reverse=True)
    uploaded_db = load_uploaded_db()

    if not shorts_files:
        st.info("no rendered shorts found in library yet. use 'studio' or 'stream monitor' to create some")
    else:
        st.caption(f"inventory count: **{len(shorts_files)}** formatted shorts")

        for vid in shorts_files:
            base_stem = vid.stem
            is_up = base_stem in uploaded_db
            vid_id, up_title, up_time = uploaded_db.get(base_stem, (None, None, None))
            size_mb = os.path.getsize(vid) / (1024 * 1024)

            with st.container():
                st.markdown('<div class="video-card">', unsafe_allow_html=True)
                c_vid, c_meta = st.columns([1, 2])

                with c_vid:
                    st.video(str(vid))
                    st.caption(f"{vid.name} · {size_mb:.1f} mb · 1080x1920")

                with c_meta:
                    if is_up and vid_id:
                        st.markdown(f'<span class="pill pill-active">published on youtube</span>', unsafe_allow_html=True)
                        st.markdown(f"url: [https://youtube.com/shorts/{vid_id}](https://youtube.com/shorts/{vid_id})")
                        st.caption(f"uploaded: {up_time}")
                    else:
                        st.markdown(f'<span class="pill pill-pending">ready to publish</span>', unsafe_allow_html=True)

                    clip_title = st.text_input(
                        "title:",
                        value=up_title if up_title else f"insane moment #{base_stem[-2:]} #shorts",
                        key=f"title_{base_stem}"
                    )
                    
                    c_b1, c_b2 = st.columns(2)
                    with c_b1:
                        if st.button("approve & publish (private)", key=f"up_{base_stem}", type="primary" if not is_up else "secondary"):
                            with st.spinner("uploading to youtube data api (private)..."):
                                res_id = uploader.upload_short(
                                    str(vid),
                                    title_override=clip_title,
                                    force_reupload=False
                                )
                                if res_id:
                                    st.success(f"published: https://youtube.com/shorts/{res_id}")
                                    st.rerun()
                                else:
                                    st.error("upload failed or daily quota reached. check clipbot.log")

                    with c_b2:
                        if st.button("delete short", key=f"del_{base_stem}"):
                            try:
                                vid.unlink()
                                st.warning(f"deleted {vid.name}")
                                st.rerun()
                            except Exception as e:
                                st.error(f"deletion failed: {e}")

                st.markdown('</div>', unsafe_allow_html=True)


# ═══════════════════════════════════════════════════════════════════════════════
# TAB 4: MONETIZATION & PRESETS
# ═══════════════════════════════════════════════════════════════════════════════
with tab_monetize:
    st.markdown("<h3 style='font-size:18px; margin-bottom:4px;'>monetization engine & niche profiles</h3>", unsafe_allow_html=True)
    st.caption("configure affiliate and community links injected into video descriptions and switch niche presets")

    col_n1, col_n2 = st.columns(2)

    with col_n1:
        st.subheader("active niche profile")
        chosen_preset = st.selectbox(
            "select niche:",
            list(config.NICHE_PRESETS.keys()),
            index=list(config.NICHE_PRESETS.keys()).index(config.CURRENT_NICHE) if config.CURRENT_NICHE in config.NICHE_PRESETS else 0
        )
        p_info = config.NICHE_PRESETS[chosen_preset]
        st.caption(f"preset name: **{p_info['name']}**")
        st.caption(f"default layout: **{p_info['default_layout']}**")

        st.subheader("branding, source policy & links")
        source_policy_val = st.selectbox(
            "source policy:",
            ["own", "licensed", "local_upload"],
            index=["own", "licensed", "local_upload"].index(config.SOURCE_POLICY)
            if config.SOURCE_POLICY in ["own", "licensed", "local_upload"] else 0,
        )
        license_ok_val = st.checkbox(
            "i hold explicit written permission/license for these third-party streams",
            value=bool(getattr(config, "LICENSE_PERMISSION_GRANTED", False)),
            disabled=(source_policy_val != "licensed"),
        )
        license_attr_val = st.text_input(
            "attribution / credit text (required for 'licensed'):",
            value=getattr(config, "LICENSE_ATTRIBUTION", ""),
            disabled=(source_policy_val != "licensed"),
        )
        affiliate_url = st.text_input("whop community / affiliate link:", value=config.AFFILIATE_LINK)
        watermark = st.text_input("watermark handle:", value=config.WATERMARK_TEXT)
        channel_name = st.text_input("channel name:", value=config.CHANNEL_NAME)

    with col_n2:
        st.subheader("metadata templates")
        t_temp = st.text_input("title template:", value=p_info['title_template'])
        d_temp = st.text_area("description template:", value=p_info['desc_template'], height=180)
        t_tags = st.text_input("default tags:", value=", ".join(p_info['tags']))

    if st.button("save settings", type="primary"):
        new_settings = {
            "CURRENT_NICHE": chosen_preset,
            "AFFILIATE_LINK": affiliate_url.strip(),
            "WATERMARK_TEXT": watermark.strip(),
            "CHANNEL_NAME": channel_name.strip(),
            "SOURCE_POLICY": source_policy_val,
            "LICENSE_PERMISSION_GRANTED": bool(license_ok_val),
            "LICENSE_ATTRIBUTION": license_attr_val.strip(),
        }
        try:
            with open(config.SETTINGS_OVERRIDE_FILE, "w", encoding="utf-8") as f:
                json.dump(new_settings, f, indent=2)
            st.success(f"settings saved. active niche updated to '{chosen_preset}'")
            time.sleep(0.4)
            st.rerun()
        except Exception as e:
            st.error(f"failed to save settings: {e}")


# ═══════════════════════════════════════════════════════════════════════════════
# TAB 5: SYSTEM, QUOTA & STORAGE HYGIENE
# ═══════════════════════════════════════════════════════════════════════════════
with tab_settings:
    st.markdown("<h3 style='font-size:18px; margin-bottom:4px;'>system health & storage hygiene</h3>", unsafe_allow_html=True)

    col_q1, col_q2 = st.columns(2)

    with col_q1:
        st.subheader("youtube upload quota tiers")
        st.markdown("""
        <div style="font-size:13px; color:var(--color-ink-secondary); line-height:1.7;">
            • <b>standard tier (unverified):</b> ~10 uploads per rolling 24-hour cycle<br>
            • <b>advanced tier (verified with video or id):</b> 50 to 100 uploads per day<br><br>
            to increase your channel ceiling: open <b>studio.youtube.com</b> → settings → channel → feature eligibility → advanced features.
        </div>
        """, unsafe_allow_html=True)

        st.divider()
        st.subheader("oauth credentials state")
        st.code(f"secrets: {config.YOUTUBE_CLIENT_SECRETS}\ntoken:   {config.YOUTUBE_CREDENTIALS_CACHE}", language="text")
        if st.button("verify credentials connection"):
            try:
                srv = uploader._get_youtube_service()
                st.success("connected to youtube data api v3")
            except Exception as e:
                st.error(f"verification failed: {e}")

    with col_q2:
        st.subheader("storage consumption")
        curr_stats = storage_manager.get_storage_stats()

        st.caption(f"total disk usage: **{curr_stats['total_used_mb']:.1f} mb**")
        st.caption(f"formatted shorts: **{curr_stats['shorts_size_mb']:.1f} mb** ({curr_stats['shorts_count']} files)")
        st.caption(f"raw extracted clips: **{curr_stats['clips_size_mb']:.1f} mb** ({curr_stats['clips_count']} files)")

        st.write("")
        if st.button("prune raw stream segments", use_container_width=True):
            freed = storage_manager.prune_raw_streams()
            st.success(f"pruned raw streams cache ({freed} files removed)")
            time.sleep(0.4)
            st.rerun()

        if st.button("deep clean: prune temp files", use_container_width=True):
            res = storage_manager.prune_all_cache(keep_shorts=True)
            st.info(f"prune complete: {res}")
            time.sleep(0.4)
            st.rerun()

    st.divider()
    st.subheader("activity log (last 30 entries)")
    log_file = Path(config.BASE_DIR / "clipbot.log")
    if log_file.exists():
        try:
            with open(log_file, "r", encoding="utf-8") as f:
                lines = f.readlines()
            st.code("".join(lines[-30:]), language="log")
        except Exception as e:
            st.caption(f"could not read log file: {e}")
