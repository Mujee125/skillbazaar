"""The fake SMS sender must never start by accident (PO 2026-12-04)."""
import os
import subprocess
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parent.parent


def load_settings(sender=None, flag=None):
    """Import config.settings in a fresh process with the two variables set as given."""
    env = dict(os.environ)
    env.pop("SMS_SENDER", None)
    env.pop("ALLOW_FAKE_SMS", None)
    if sender is not None:
        env["SMS_SENDER"] = sender
    if flag is not None:
        env["ALLOW_FAKE_SMS"] = flag
    return subprocess.run(
        [sys.executable, "-c", "import config.settings"],
        cwd=BACKEND, env=env, capture_output=True, text=True,
    )


def test_fake_sender_without_flag_refuses_to_start():
    result = load_settings()
    assert result.returncode != 0
    assert "ALLOW_FAKE_SMS" in result.stderr


def test_fake_sender_with_flag_starts():
    result = load_settings(flag="1")
    assert result.returncode == 0, result.stderr


def test_other_sender_without_flag_starts():
    result = load_settings(sender="some.real.Sender")
    assert result.returncode == 0, result.stderr
