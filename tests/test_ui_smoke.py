"""UI smoke test executing app_ui.py with Streamlit AppTest to catch any runtime KeyError/AttributeError."""

from __future__ import annotations

from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from core import config as core_config


def test_app_ui_renders_without_exception(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("CLIPBOT_DATA_DIR", str(tmp_path / "data"))
    core_config.get_settings(force_reload=True)

    app_path = Path(__file__).resolve().parent.parent / "app_ui.py"
    at = AppTest.from_file(str(app_path), default_timeout=15)
    at.run()
    assert not at.exception, f"UI raised exception(s): {at.exception}"
