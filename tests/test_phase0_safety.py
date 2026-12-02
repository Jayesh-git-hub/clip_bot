"""Phase 0 compliance and safety guard tests."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import config
import monitor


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
