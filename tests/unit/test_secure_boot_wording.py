import os, sys
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "../../components/settings")))
from hw_qualify import parse_secure_boot_text


def test_not_enabled_is_off():
    assert parse_secure_boot_text("SecureBoot disabled") is False
    assert parse_secure_boot_text("SecureBoot is not enabled") is False
    assert parse_secure_boot_text("SecureBoot enabled") is True
    assert parse_secure_boot_text("") is None
