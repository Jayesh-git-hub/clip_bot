"""
GTA 6 ClipBot — Main Entry Point
Runs all 4 phases simultaneously:
  Phase 1: Monitor streams (monitor.py)
  Phase 2: Extract clips (clipper.py)
  Phase 3: Format as Shorts (formatter.py)
  Phase 4: Upload to YouTube (uploader.py)
"""

import threading
import logging
import sys
import os
from pathlib import Path

# Force UTF-8 on Windows terminal so emojis don't crash charmap
if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

# Setup logging before anything else
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(name)s] %(message)s",
    handlers=[
        logging.FileHandler("clipbot.log", encoding="utf-8"),
        logging.StreamHandler(sys.stdout)
    ]
)
log = logging.getLogger("MAIN")


def print_banner():
    print("""
╔══════════════════════════════════════════════════════╗
║          🎮  GTA 6 CLIPBOT  🎮                        ║
║   Auto-Clip → Format → Upload to YouTube Shorts      ║
║   Instant Post Pipeline Active (Zero Delay)          ║
╚══════════════════════════════════════════════════════╝
""")


def check_dependencies() -> bool:
    """Check all required tools are installed."""
    ok = True
    
    # Check FFmpeg
    import subprocess
    result = subprocess.run(["ffmpeg", "-version"], capture_output=True)
    if result.returncode != 0:
        log.error("❌ FFmpeg not found! Install from: https://ffmpeg.org/download.html")
        log.error("   Windows: winget install ffmpeg  OR  choco install ffmpeg")
        ok = False
    else:
        log.info("✅ FFmpeg found")
    
    # Check yt-dlp
    result = subprocess.run(["yt-dlp", "--version"], capture_output=True)
    if result.returncode != 0:
        log.error("❌ yt-dlp not found! Run: pip install yt-dlp")
        ok = False
    else:
        log.info(f"✅ yt-dlp found")
    
    # Check YouTube API libraries
    try:
        import googleapiclient
        log.info("✅ Google API client found")
    except ImportError:
        log.error("❌ Google API client not found! Run: pip install google-api-python-client google-auth-oauthlib")
        ok = False
    
    # Check client_secrets.json
    from config import YOUTUBE_CLIENT_SECRETS
    if not os.path.exists(YOUTUBE_CLIENT_SECRETS):
        log.warning(f"⚠️  {YOUTUBE_CLIENT_SECRETS} not found — uploads will be queued but not sent")
        log.warning("   Get it from: console.cloud.google.com → APIs → Credentials")
    else:
        log.info(f"✅ {YOUTUBE_CLIENT_SECRETS} found")
    
    return ok


def run_monitor():
    """Thread: Stream monitor (Phase 1)."""
    try:
        import monitor
        monitor.monitor_and_download()
    except Exception as e:
        log.exception(f"Monitor crashed: {e}")


def run_uploader():
    """Thread: Upload scheduler (Phase 4)."""
    try:
        import uploader
        uploader.run_upload_scheduler()
    except Exception as e:
        log.exception(f"Uploader crashed: {e}")


def manual_process_video(video_path: str):
    """
    Manual mode: process an existing video file through the full pipeline.
    Use this to test the system without a live stream.
    
    Usage: python main.py --video path/to/video.mp4
    """
    log.info(f"Manual mode: processing {video_path}")
    
    import clipper
    clips = clipper.process_video(video_path)
    
    if clips:
        log.info(f"✅ Created and formatted {len(clips)} clips into Shorts!")
        log.info("Shorts are queued for upload.")
        log.info("To upload immediately, run: python uploader.py --now")
    else:
        log.error("No clips were extracted")


def process_stream_url(stream_url: str):
    """
    Direct mode: feed a live stream or YouTube video URL directly.
    Downloads 10 minutes, extracts highlights, formats to Shorts, and queues for upload.
    
    Usage: python main.py --stream "https://www.youtube.com/watch?v=..."
    """
    import monitor
    from datetime import datetime
    from config import OUTPUT_DIR
    
    log.info(f"Targeting specific stream: {stream_url}")
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_file = os.path.join(OUTPUT_DIR, f"{timestamp}_stream.mp4")
    
    success = monitor.download_stream_segment(stream_url, output_file, duration_minutes=10, is_live=True)
    if success:
        log.info(f"Downloaded stream segment to {output_file}. Starting clipping...")
        manual_process_video(output_file)
    else:
        log.error("Could not download stream segment. Check URL.")


def main():
    print_banner()
    
    # Check CLI args
    if len(sys.argv) > 1:
        if sys.argv[1] == "--video" and len(sys.argv) > 2:
            # Test mode: process a specific video
            check_dependencies()
            manual_process_video(sys.argv[2])
            return
            
        elif sys.argv[1] == "--stream" and len(sys.argv) > 2:
            # Direct stream mode: clip directly from a live stream link
            check_dependencies()
            process_stream_url(sys.argv[2])
            return
        
        elif sys.argv[1] == "--upload-now":
            # Upload immediately from queue
            import uploader
            file = sys.argv[2] if len(sys.argv) > 2 else None
            uploader.upload_now(file)
            return

        elif sys.argv[1] == "--top":
            # Automatically select top-viewed English video and process it
            check_dependencies()
            import monitor
            monitor.monitor_and_download(once=True)
            return
        
        elif sys.argv[1] == "--check":
            # Just check dependencies
            check_dependencies()
            return
    
    # Full auto mode
    log.info("Starting GTA 6 ClipBot in FULL AUTO mode...")
    
    if not check_dependencies():
        log.error("\n⛔ Fix the above errors before running. See SETUP.md")
        sys.exit(1)
    
    log.info("\n🚀 Launching all systems...\n")
    
    # Launch Phase 1 (Monitor) in background thread
    monitor_thread = threading.Thread(target=run_monitor, daemon=True, name="Monitor")
    monitor_thread.start()
    log.info("▶ Phase 1: Stream Monitor → RUNNING")
    
    # Launch Phase 4 (Upload Scheduler) in background thread
    # Phases 2 & 3 (Clipper + Formatter) are triggered inline by the monitor
    upload_thread = threading.Thread(target=run_uploader, daemon=True, name="Uploader")
    upload_thread.start()
    log.info("▶ Phase 4: Upload Scheduler → RUNNING")
    
    log.info("▶ Phase 2: Clipper → triggered automatically on stream download")
    log.info("▶ Phase 3: Formatter → triggered automatically after clipping")
    
    log.info("\n✅ ClipBot is running! Check clipbot.log for activity.")
    log.info("   Press Ctrl+C to stop.\n")
    
    try:
        # Keep main thread alive
        monitor_thread.join()
    except KeyboardInterrupt:
        log.info("\n⛔ ClipBot stopped by user")


if __name__ == "__main__":
    main()
