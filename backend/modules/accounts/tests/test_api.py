import pytest
from rest_framework.test import APIClient

from modules.accounts.models import Account, AccountStatus, AccountType, OtpRequest, User
from modules.accounts.tests.support import sent_code, wrong_code
from modules.notifications.ports import SmsDeliveryError

pytestmark = pytest.mark.django_db

REQUEST = "/v1/auth/otp/request"
VERIFY = "/v1/auth/otp/verify"
PHONE = "03001234567"
IP = "203.0.113.7"


def _post(url, body, ip=IP, **extra):
    return APIClient().post(url, body, format="json", REMOTE_ADDR=ip, **extra)


def _body(code, account_type=AccountType.CUSTOMER.value):
    return {"phone": PHONE, "code": code, "account_type": account_type}


def test_request_sends_a_code(sender):
    reply = _post(REQUEST, {"phone": PHONE})
    assert reply.status_code == 202
    assert len(sender.sent) == 1


def test_request_with_a_bad_phone_is_400(sender):
    reply = _post(REQUEST, {"phone": "abc"})
    assert reply.status_code == 400
    assert reply.json() == {"error": "invalid_phone"}
    assert sender.sent == []


def test_second_request_within_60_seconds_is_429(sender):
    assert _post(REQUEST, {"phone": PHONE}).status_code == 202
    reply = _post(REQUEST, {"phone": PHONE})
    assert reply.status_code == 429
    assert 1 <= int(reply["Retry-After"]) <= 60
    assert len(sender.sent) == 1


def test_sms_down_is_503_and_uses_no_quota(sender, monkeypatch):
    def down(self, to, text):
        raise SmsDeliveryError("down")

    monkeypatch.setattr(sender, "send", down)
    reply = _post(REQUEST, {"phone": PHONE})
    assert reply.status_code == 503
    assert OtpRequest.objects.count() == 0


def test_verify_creates_the_account(sender):
    _post(REQUEST, {"phone": PHONE})
    reply = _post(VERIFY, _body(sent_code(sender)))
    assert reply.status_code == 200
    assert reply.json() == {
        "phone": "+923001234567",
        "account_type": AccountType.CUSTOMER.value,
        "new_account": True,
    }
    assert User.objects.count() == 1


def test_wrong_and_missing_code_look_identical(sender):
    missing = _post(VERIFY, _body("123456"))  # no code was ever sent
    _post(REQUEST, {"phone": PHONE})
    wrong = _post(VERIFY, _body(wrong_code(sent_code(sender))))
    assert missing.status_code == wrong.status_code == 400
    assert missing.json() == wrong.json() == {"error": "invalid_code"}


def test_five_wrong_codes_end_in_429_with_retry_after(sender):
    _post(REQUEST, {"phone": PHONE})
    bad = _body(wrong_code(sent_code(sender)))
    replies = [_post(VERIFY, bad) for _ in range(5)]
    assert [r.status_code for r in replies] == [400, 400, 400, 400, 429]
    assert 1 <= int(replies[-1]["Retry-After"]) <= 1800


def test_forwarded_header_cannot_dodge_the_block(sender):
    _post(REQUEST, {"phone": PHONE})
    bad = _body(wrong_code(sent_code(sender)))
    replies = [_post(VERIFY, bad, HTTP_X_FORWARDED_FOR=f"10.0.0.{n}") for n in range(5)]
    assert replies[-1].status_code == 429  # a fake header would have given 400


def test_suspended_account_is_403(sender):
    _post(REQUEST, {"phone": PHONE})
    _post(VERIFY, _body(sent_code(sender)))
    Account.objects.update(status=AccountStatus.SUSPENDED)
    _post(REQUEST, {"phone": PHONE})
    reply = _post(VERIFY, _body(sent_code(sender)))
    assert reply.status_code == 403
    assert reply.json() == {"error": "account_not_active"}


def test_missing_or_malformed_fields_are_400(sender):
    assert _post(VERIFY, {"phone": PHONE, "code": "123456"}).status_code == 400
    assert _post(VERIFY, _body("abc")).status_code == 400
    assert _post(REQUEST, {}).status_code == 400
