"""Single rotating file logger configuration anchored under BASE_DIR/data/logs."""

from __future__ import annotations

import contextlib
import logging
import sys
from logging.handlers import RotatingFileHandler

from core.paths import get_log_file

_CONFIGURED = False


def setup_logging(name: str | None = None, level: int = logging.INFO) -> logging.Logger:
    """Configure root logging once with RotatingFileHandler and UTF-8 stdout stream."""
    global _CONFIGURED

    if sys.platform == "win32":
        for stream in (sys.stdout, sys.stderr):
            if hasattr(stream, "reconfigure"):
                with contextlib.suppress(Exception):
                    stream.reconfigure(encoding="utf-8", errors="replace")

    root = logging.getLogger()
    log_path = get_log_file()

    # Reconfigure if log path changed (e.g., CLIPBOT_DATA_DIR changed in tests)
    existing_file_handlers = [
        h for h in root.handlers if isinstance(h, RotatingFileHandler)
    ]
    needs_setup = (
        not _CONFIGURED
        or not existing_file_handlers
        or existing_file_handlers[0].baseFilename != str(log_path)
    )

    if needs_setup:
        for h in list(root.handlers):
            root.removeHandler(h)
            with contextlib.suppress(Exception):
                h.close()

        root.setLevel(level)
        formatter = logging.Formatter("%(asctime)s [%(levelname)s] [%(name)s] %(message)s")

        file_handler = RotatingFileHandler(
            log_path,
            maxBytes=5 * 1024 * 1024,
            backupCount=5,
            encoding="utf-8",
        )
        file_handler.setFormatter(formatter)
        root.addHandler(file_handler)

        stream_handler = logging.StreamHandler(sys.stdout)
        stream_handler.setFormatter(formatter)
        root.addHandler(stream_handler)
        _CONFIGURED = True

    return logging.getLogger(name or "clipbot")
