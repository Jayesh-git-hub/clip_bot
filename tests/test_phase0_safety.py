"""Phase 0 compliance and safety guard tests."""

from pathlib import Path

import pytest

import config
import monitor
from core import config as core_config

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture(autouse=True)
def _isolated_data(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("CLIPBOT_DATA_DIR", str(tmp_path / "data"))
    core_config.get_settings(force_reload=True)


def test_default_privacy_and_opt_in_upload():
    assert config.PRIVACY_STATUS == "private"
    assert config.AUTO_UPLOAD_IMMEDIATELY is False
    assert config.SOURCE_POLICY in {"own", "licensed", "local_upload"}


def test_third_party_discovery_blocked_by_default():
    allowed, reason = monitor.check_source_policy_allowed("own", False, "")
    assert not allowed
    assert "blocked" in reason.lower()

    allowed_local, _ = monitor.check_source_policy_allowed("local_upload", True, "Credit: X")
    assert not allowed_local

    allowed_missing_attr, _ = monitor.check_source_policy_allowed("licensed", True, "   ")
    assert not allowed_missing_attr

    allowed_licensed, mode = monitor.check_source_policy_allowed("licensed", True, "Clipped with permission from Creator")
    assert allowed_licensed
    assert mode == "licensed"


def test_audit_doc_exists():
    audit = ROOT / "AUDIT.md"
    assert audit.exists()
    content = audit.read_text(encoding="utf-8")
    assert "monitor.py:" in content
    assert "uploader.py:" in content
