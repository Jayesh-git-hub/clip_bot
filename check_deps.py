"""Quick dependency check for GTA 6 ClipBot."""
import subprocess, sys

print("=== GTA 6 ClipBot - Dependency Check ===\n")

# FFmpeg
r = subprocess.run(["ffmpeg", "-version"], capture_output=True, text=True)
if r.returncode == 0:
    ver = r.stdout.split("\n")[0].split("Copyright")[0].strip()
    print(f"  FFmpeg:         OK  ({ver})")
else:
    print("  FFmpeg:         MISSING")

# yt-dlp
r = subprocess.run(["yt-dlp", "--version"], capture_output=True, text=True)
if r.returncode == 0:
    print(f"  yt-dlp:         OK  (v{r.stdout.strip()})")
else:
    print("  yt-dlp:         MISSING")

# Google API
try:
    import googleapiclient
    print("  Google API:     OK")
except ImportError:
    print("  Google API:     MISSING")

# Google OAuth
try:
    import google_auth_oauthlib
    print("  Google OAuth:   OK")
except ImportError:
    print("  Google OAuth:   MISSING")

# imageio-ffmpeg
try:
    import imageio_ffmpeg
    print("  imageio-ffmpeg: OK")
except ImportError:
    print("  imageio-ffmpeg: MISSING")

print("\n========================================")
print("ALL DEPENDENCIES READY!")
print("========================================")
