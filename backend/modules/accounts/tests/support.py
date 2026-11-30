"""Helpers shared by the accounts tests."""
import re
from datetime import timedelta

from django.utils import timezone

SENDER_PATH = "modules.accounts.tests.support.RecordingSender"


class RecordingSender:
    """Fake SMS adapter: remembers every message in a class-level list."""

    sent = []

    def send(self, to, text):
        RecordingSender.sent.append((to, text))


def sent_code(sender):
    """The 6-digit code in the last SMS."""
    return re.search(r"\b\d{6}\b", sender.sent[-1][1]).group()


def wrong_code(code):
    """A different 6-digit code."""
    return f"{(int(code) + 1) % 1_000_000:06d}"


def age_challenge(phone, seconds=61):
    """Pretend the code was sent `seconds` ago, so a new one may be requested."""
    from modules.accounts.models import OtpChallenge

    OtpChallenge.objects.filter(phone_number=phone).update(
        issued_at=timezone.now() - timedelta(seconds=seconds)
    )
