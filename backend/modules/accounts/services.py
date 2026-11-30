import hashlib
import hmac
import math
import secrets
from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from modules.notifications.ports import get_sms_sender

from .models import OtpChallenge
from .phone import normalize_phone

OTP_LIFETIME = timedelta(minutes=5)
RESEND_INTERVAL = timedelta(seconds=60)


class OtpTooSoon(Exception):
    def __init__(self, retry_after):
        super().__init__(f"Wait {retry_after} seconds before asking for a new code")
        self.retry_after = retry_after


def hash_code(phone_number, code):
    """Keyed hash. Never store or log the plain code."""
    key = settings.SECRET_KEY.encode()
    return hmac.new(key, f"{phone_number}:{code}".encode(), hashlib.sha256).hexdigest()


def issue_otp(raw_phone):
    """Make a new code for this phone and SMS it. Raises InvalidPhone, OtpTooSoon, SmsDeliveryError."""
    phone = normalize_phone(raw_phone)
    now = timezone.now()
    code = f"{secrets.randbelow(1_000_000):06d}"
    fields = {
        "code_hash": hash_code(phone, code),
        "issued_at": now,
        "expires_at": now + OTP_LIFETIME,
        "attempts": 0,
    }
    with transaction.atomic():
        challenge, created = OtpChallenge.objects.select_for_update().get_or_create(
            phone_number=phone, defaults=fields
        )
        if not created:
            wait = challenge.issued_at + RESEND_INTERVAL - now
            if wait > timedelta(0):
                raise OtpTooSoon(math.ceil(wait.total_seconds()))
            for name, value in fields.items():
                setattr(challenge, name, value)
            challenge.save()
        get_sms_sender().send(
            phone, f"Your Skillbazaar code is {code}. It expires in 5 minutes."
        )
