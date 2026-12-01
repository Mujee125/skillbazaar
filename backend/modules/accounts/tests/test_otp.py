import re
from datetime import timedelta

import pytest
from django.db import IntegrityError, transaction
from django.utils import timezone

from modules.accounts.models import OtpChallenge
from modules.accounts.phone import InvalidPhone
from modules.accounts.services import OTP_LIFETIME, OtpTooSoon, hash_code, issue_otp
from modules.notifications.ports import SmsDeliveryError

pytestmark = pytest.mark.django_db


class RecordingSender:
    sent = []

    def send(self, to, text):
        self.sent.append((to, text))


class BrokenSender:
    def send(self, to, text):
        raise SmsDeliveryError("provider down")


@pytest.fixture
def sender(settings):
    RecordingSender.sent.clear()
    settings.SMS_SENDER = "modules.accounts.tests.test_otp.RecordingSender"
    return RecordingSender


def sent_code(sender):
    return re.search(r"\b(\d{6})\b", sender.sent[-1][1]).group(1)


def test_issue_stores_a_hash_and_sends_the_code(sender):
    issue_otp("0300 1234567", "198.51.100.1")
    assert len(sender.sent) == 1
    assert sender.sent[0][0] == "+923001234567"
    code = sent_code(sender)
    row = OtpChallenge.objects.get()
    assert row.phone_number == "+923001234567"
    assert row.code_hash != code
    assert row.code_hash == hash_code("+923001234567", code)


def test_code_is_six_digits_and_expires_in_five_minutes(sender):
    issue_otp("03001234567", "198.51.100.1")
    row = OtpChallenge.objects.get()
    assert re.fullmatch(r"\d{6}", sent_code(sender))
    assert row.expires_at - row.issued_at == OTP_LIFETIME
    assert row.attempts == 0


def test_second_request_within_60_seconds_is_refused(sender):
    issue_otp("03001234567", "198.51.100.1")
    before = OtpChallenge.objects.get().code_hash
    with pytest.raises(OtpTooSoon) as err:
        issue_otp("+923001234567", "198.51.100.1")
    assert 1 <= err.value.retry_after <= 60
    assert len(sender.sent) == 1
    assert OtpChallenge.objects.get().code_hash == before


def test_new_code_allowed_after_60_seconds_and_resets_attempts(sender):
    issue_otp("03001234567", "198.51.100.1")
    OtpChallenge.objects.update(
        issued_at=timezone.now() - timedelta(seconds=61), attempts=3
    )
    issue_otp("03001234567", "198.51.100.1")
    row = OtpChallenge.objects.get()
    assert len(sender.sent) == 2
    assert row.attempts == 0
    assert row.code_hash == hash_code(row.phone_number, sent_code(sender))


def test_invalid_phone_sends_nothing_and_stores_nothing(sender):
    with pytest.raises(InvalidPhone):
        issue_otp("0211234567", "198.51.100.1")
    assert sender.sent == []
    assert OtpChallenge.objects.count() == 0


def test_failed_send_leaves_no_timer_behind(settings):
    settings.SMS_SENDER = "modules.accounts.tests.test_otp.BrokenSender"
    with pytest.raises(SmsDeliveryError):
        issue_otp("03001234567", "198.51.100.1")
    assert OtpChallenge.objects.count() == 0


def test_db_rejects_unnormalized_phone_in_challenge():
    now = timezone.now()
    with pytest.raises(IntegrityError), transaction.atomic():
        OtpChallenge.objects.create(
            phone_number="03001234567", code_hash="x", issued_at=now, expires_at=now
        )
