import logging
from datetime import timedelta

import pytest
from django.utils import timezone

from modules.accounts.models import OtpRequest
from modules.accounts.services import OtpRateLimited, issue_otp
from modules.accounts.tests.support import age_challenge
from modules.notifications.ports import SmsDeliveryError

pytestmark = pytest.mark.django_db

PHONE = "+923001234567"
IP = "198.51.100.1"
OTHER_IP = "203.0.113.9"


def _phone(n):
    return f"+9230012345{n:02d}"


def _limits(settings, phone=(1000, 600), ip=(1000, 3600), glob=(None, 3600)):
    """Override the limits. Every scope must be given."""
    settings.OTP_REQUEST_LIMITS = {
        "phone": {"max": phone[0], "seconds": phone[1]},
        "ip": {"max": ip[0], "seconds": ip[1]},
        "global": {"max": glob[0], "seconds": glob[1], "warn_at": 0.8},
    }


def _send_three():
    for _ in range(3):
        issue_otp(PHONE, IP)
        age_challenge(PHONE)  # the 60 s gap has passed


def test_default_limits_match_the_ticket(settings):
    limits = settings.OTP_REQUEST_LIMITS
    assert limits["phone"] == {"max": 3, "seconds": 600}
    assert limits["ip"] == {"max": 40, "seconds": 3600}
    assert limits["global"]["max"] is None  # off until the PO gives a number


def test_fourth_code_in_ten_minutes_is_refused(sender):
    _send_three()
    with pytest.raises(OtpRateLimited) as info:
        issue_otp(PHONE, IP)
    assert info.value.scope == "phone"
    assert 1 <= info.value.retry_after <= 600
    assert len(sender.sent) == 3
    assert OtpRequest.objects.count() == 3


def test_old_requests_drop_out_of_the_window(sender):
    _send_three()
    OtpRequest.objects.update(requested_at=timezone.now() - timedelta(minutes=11))
    issue_otp(PHONE, IP)
    assert len(sender.sent) == 4


def test_ip_limit_counts_all_phones(sender, settings):
    _limits(settings, ip=(3, 3600))
    for n in range(3):
        issue_otp(_phone(n), IP)
    with pytest.raises(OtpRateLimited) as info:
        issue_otp(_phone(3), IP)
    assert info.value.scope == "ip"
    assert len(sender.sent) == 3
    issue_otp(_phone(3), OTHER_IP)  # another network is not affected
    assert len(sender.sent) == 4


def test_global_limit_and_warning_at_80_percent(sender, settings, caplog):
    _limits(settings, glob=(5, 3600))
    with caplog.at_level(logging.WARNING, logger="accounts.otp"):
        for n in range(3):
            issue_otp(_phone(n), f"192.0.2.{n + 1}")
        assert "OTP volume" not in caplog.text
        issue_otp(_phone(3), "192.0.2.4")  # 4 of 5 = 80 percent
    assert "OTP volume" in caplog.text
    issue_otp(_phone(4), "192.0.2.5")
    with pytest.raises(OtpRateLimited) as info:
        issue_otp(_phone(5), "192.0.2.6")
    assert info.value.scope == "global"
    assert len(sender.sent) == 5


def test_failed_sms_does_not_use_up_the_quota(sender, monkeypatch):
    def down(self, to, text):
        raise SmsDeliveryError("down")

    monkeypatch.setattr(sender, "send", down)
    with pytest.raises(SmsDeliveryError):
        issue_otp(PHONE, IP)
    assert OtpRequest.objects.count() == 0
    monkeypatch.undo()
    issue_otp(PHONE, IP)
    assert OtpRequest.objects.count() == 1


def test_bad_ip_stores_nothing(sender):
    with pytest.raises(ValueError):
        issue_otp(PHONE, "not-an-ip")
    assert OtpRequest.objects.count() == 0
    assert sender.sent == []
