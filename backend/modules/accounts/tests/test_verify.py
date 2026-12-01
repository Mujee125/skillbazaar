from datetime import timedelta

import pytest
from django.utils import timezone

from modules.accounts.models import OtpChallenge, OtpWindow
from modules.accounts.phone import InvalidPhone
from modules.accounts.services import (
    OtpBlocked,
    OtpInvalid,
    issue_otp,
    network_key,
    verify_otp,
)
from modules.accounts.tests.support import sent_code, wrong_code

pytestmark = pytest.mark.django_db

PHONE = "+923001234567"
IP_X = "203.0.113.5"  # attacker
IP_Y = "198.51.100.7"  # real owner


def _guess_wrong(code, ip):
    """One wrong guess; returns the error it raised."""
    with pytest.raises((OtpInvalid, OtpBlocked)) as info:
        verify_otp(PHONE, wrong_code(code), ip)
    return info.value


def _block_pair(sender, ip):
    """Five wrong guesses from `ip`: the pair (PHONE, ip) is blocked and the code is dead."""
    issue_otp(PHONE, "198.51.100.1")
    code = sent_code(sender)
    for _ in range(4):
        assert isinstance(_guess_wrong(code, ip), OtpInvalid)
    assert isinstance(_guess_wrong(code, ip), OtpBlocked)


def test_correct_code_works_once(sender):
    issue_otp(PHONE, "198.51.100.1")
    code = sent_code(sender)
    assert verify_otp(PHONE, code, IP_X) == PHONE
    with pytest.raises(OtpInvalid):
        verify_otp(PHONE, code, IP_X)
    assert not OtpChallenge.objects.filter(phone_number=PHONE).exists()


def test_wrong_code_is_counted_and_survives_the_error(sender):
    issue_otp(PHONE, "198.51.100.1")
    error = _guess_wrong(sent_code(sender), IP_X)
    assert isinstance(error, OtpInvalid)
    assert OtpChallenge.objects.get(phone_number=PHONE).attempts == 1
    assert OtpWindow.objects.get(phone_number=PHONE, ip_key=IP_X).failures == 1


def test_expired_code_is_not_counted(sender):
    issue_otp(PHONE, "198.51.100.1")
    code = sent_code(sender)
    OtpChallenge.objects.filter(phone_number=PHONE).update(
        expires_at=timezone.now() - timedelta(seconds=1)
    )
    assert isinstance(_guess_wrong(code, IP_X), OtpInvalid)
    assert not OtpWindow.objects.filter(failures__gt=0).exists()
    assert OtpChallenge.objects.get(phone_number=PHONE).attempts == 0


def test_missing_code_is_not_counted(sender):
    assert isinstance(_guess_wrong("123456", IP_X), OtpInvalid)
    assert not OtpWindow.objects.filter(failures__gt=0).exists()


def test_five_wrong_guesses_kill_the_code(sender):
    issue_otp(PHONE, "198.51.100.1")
    code = sent_code(sender)
    for n in range(1, 6):  # five different networks, so no pair is blocked
        assert isinstance(_guess_wrong(code, f"192.0.2.{n}"), OtpInvalid)
    assert not OtpChallenge.objects.filter(phone_number=PHONE).exists()
    with pytest.raises(OtpInvalid):
        verify_otp(PHONE, code, IP_Y)


def test_five_failures_over_new_codes_block_the_pair(sender):
    from modules.accounts.tests.support import age_challenge

    issue_otp(PHONE, "198.51.100.1")
    first = sent_code(sender)
    for _ in range(3):
        assert isinstance(_guess_wrong(first, IP_X), OtpInvalid)
    age_challenge(PHONE)  # the 60 s gap has passed
    issue_otp(PHONE, "198.51.100.1")
    second = sent_code(sender)
    assert isinstance(_guess_wrong(second, IP_X), OtpInvalid)  # 4th failure
    error = _guess_wrong(second, IP_X)  # 5th failure
    assert isinstance(error, OtpBlocked)
    assert 1 <= error.retry_after <= 1800


def test_block_hits_only_the_attacker_pair(sender):
    _block_pair(sender, IP_X)
    issue_otp(PHONE, "198.51.100.1")  # the owner asks for a new code
    code = sent_code(sender)
    with pytest.raises(OtpBlocked):
        verify_otp(PHONE, code, IP_X)  # attacker stays blocked, even with the right code
    assert OtpChallenge.objects.filter(phone_number=PHONE).exists()
    assert verify_otp(PHONE, code, IP_Y) == PHONE  # owner on another network gets in


def test_block_ends_with_the_window(sender):
    _block_pair(sender, IP_X)
    OtpWindow.objects.filter(phone_number=PHONE, ip_key=IP_X).update(
        window_started_at=timezone.now() - timedelta(minutes=31)
    )
    issue_otp(PHONE, "198.51.100.1")
    assert verify_otp(PHONE, sent_code(sender), IP_X) == PHONE


def test_success_does_not_clear_failures(sender):
    issue_otp(PHONE, "198.51.100.1")
    code = sent_code(sender)
    _guess_wrong(code, IP_X)
    _guess_wrong(code, IP_X)
    assert verify_otp(PHONE, code, IP_X) == PHONE
    assert OtpWindow.objects.get(phone_number=PHONE, ip_key=IP_X).failures == 2


def test_invalid_phone_touches_nothing(sender):
    with pytest.raises(InvalidPhone):
        verify_otp("abc", "123456", IP_X)
    assert OtpWindow.objects.count() == 0


def test_ipv6_shares_one_key_per_64_and_mapped_ipv4_matches():
    assert network_key("2001:db8:1:2::1") == network_key("2001:db8:1:2:ffff::9")
    assert network_key("2001:db8:1:2::1") != network_key("2001:db8:1:3::1")
    assert network_key("::ffff:203.0.113.5") == network_key("203.0.113.5") == "203.0.113.5"


def test_bad_ip_raises_value_error():
    with pytest.raises(ValueError):
        network_key("not-an-ip")
