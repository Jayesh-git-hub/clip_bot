"""Dependency, binary, and bundled font verification for ClipBot."""

from __future__ import annotations

import subprocess
import sys

from core.paths import get_assets_fonts_dir


def main() -> int:
    print("=== ClipBot Dependency & Asset Check ===\n")
    ok = True

    for binary, flag in (("ffmpeg", "-version"), ("ffprobe", "-version"), ("yt-dlp", "--version")):
        try:
            r = subprocess.run([binary, flag], capture_output=True, text=True)
            if r.returncode == 0:
                first = (r.stdout or "").splitlines()[0][:70]
                print(f"  {binary:16s} OK  ({first})")
            else:
                print(f"  {binary:16s} ERROR")
                ok = False
        except FileNotFoundError:
            print(f"  {binary:16s} MISSING")
            ok = False

    fonts_dir = get_assets_fonts_dir()
    for font_name in ("DejaVuSans-Bold.ttf", "DejaVuSans.ttf"):
        fp = fonts_dir / font_name
        if fp.exists() and fp.stat().st_size > 0:
            print(f"  font:{font_name:11s} OK  ({fp})")
        else:
            print(f"  font:{font_name:11s} MISSING ({fp})")
            ok = False

    for mod in (
        "streamlit",
        "pydantic_settings",
        "numpy",
        "PIL",
        "faster_whisper",
        "yt_dlp",
        "googleapiclient",
        "google_auth_oauthlib",
    ):
        try:
            __import__(mod)
            print(f"  pkg:{mod:12s} OK")
        except ImportError:
            print(f"  pkg:{mod:12s} MISSING")
            ok = False

    print("\n" + ("ALL CHECKS PASSED" if ok else "SOME CHECKS FAILED"))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
