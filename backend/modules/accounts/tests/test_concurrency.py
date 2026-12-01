"""Real parallel tests: they can only pass if the row locks work."""
import threading
from concurrent.futures import ThreadPoolExecutor

import pytest
from django.db import connections

from modules.accounts.models import OtpChallenge, OtpWindow
from modules.accounts.services import OtpInvalid, OtpTooSoon, issue_otp, verify_otp
from modules.accounts.tests.support import age_challenge, sent_code, wrong_code

pytestmark = pytest.mark.django_db(transaction=True)

PHONE = "+923001234567"
IP_X = "203.0.113.5"
THREADS = 4


def _run_together(job):
    """Run `job` in THREADS threads that all start at the same moment."""
    barrier = threading.Barrier(THREADS)

    def worker():
        try:
            barrier.wait(timeout=10)
            return job()
        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=THREADS) as pool:
        futures = [pool.submit(worker) for _ in range(THREADS)]
        return [f.result(timeout=30) for f in futures]


def test_simultaneous_code_requests_send_one_sms(sender):
    issue_otp(PHONE, "198.51.100.1")
    age_challenge(PHONE)  # the 60 s gap has passed, so one new code is allowed

    def request():
        try:
            issue_otp(PHONE, "198.51.100.1")
            return "sent"
        except OtpTooSoon:
            return "refused"

    results = _run_together(request)
    assert results.count("sent") == 1
    assert results.count("refused") == 3
    assert len(sender.sent) == 2  # the first code plus exactly one new one


def test_simultaneous_wrong_guesses_are_all_counted(sender):
    issue_otp(PHONE, "198.51.100.1")
    code = sent_code(sender)

    def guess():
        try:
            verify_otp(PHONE, wrong_code(code), IP_X)
        except OtpInvalid:
            return "invalid"

    results = _run_together(guess)
    assert results == ["invalid"] * THREADS
    assert OtpChallenge.objects.get(phone_number=PHONE).attempts == THREADS
    assert OtpWindow.objects.get(phone_number=PHONE, ip_key=IP_X).failures == THREADS
