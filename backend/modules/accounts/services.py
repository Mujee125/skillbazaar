import hashlib
import hmac
import ipaddress
import logging
import math
import secrets
from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from modules.notifications.ports import get_sms_sender

from .models import OtpChallenge, OtpWindow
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


MAX_CODE_ATTEMPTS = 5
FAILURE_WINDOW = timedelta(minutes=30)
MAX_WINDOW_FAILURES = 5

logger = logging.getLogger("accounts.otp")


class OtpBlocked(Exception):
    """Too many wrong codes from this network for this phone."""

    def __init__(self, retry_after):
        super().__init__(f"Blocked, retry in {retry_after} s")
        self.retry_after = retry_after


class OtpInvalid(Exception):
    """Wrong, expired or missing code (the caller cannot tell which)."""


def network_key(client_ip):
    """Key for a network: the IPv4 address, or the /64 block for IPv6. Raises ValueError."""
    ip = ipaddress.ip_address(str(client_ip).strip())
    if ip.version == 6 and ip.ipv4_mapped:
        ip = ip.ipv4_mapped
    if ip.version == 6:
        return str(ipaddress.ip_network(f"{ip}/64", strict=False))
    return str(ip)


def _blocked_seconds(window, now):
    if window.failures < MAX_WINDOW_FAILURES:
        return 0
    left = (window.window_started_at + FAILURE_WINDOW - now).total_seconds()
    return max(math.ceil(left), 0)


def _count_failure(window, now):
    if window.failures == 0 or now >= window.window_started_at + FAILURE_WINDOW:
        window.failures = 1
        window.window_started_at = now
    else:
        window.failures += 1
    window.save()


def verify_otp(raw_phone, code, client_ip):
    """Check a code. Returns the phone. Raises InvalidPhone, ValueError (bad IP), OtpBlocked, OtpInvalid."""
    phone = normalize_phone(raw_phone)
    ip_key = network_key(client_ip)
    now = timezone.now()
    outcome, retry_after = "invalid", 0
    with transaction.atomic():
        # Lock order everywhere: notebook row first, then code row.
        window, _ = OtpWindow.objects.select_for_update().get_or_create(
            phone_number=phone,
            ip_key=ip_key,
            defaults={"window_started_at": now, "failures": 0},
        )
        retry_after = _blocked_seconds(window, now)
        if retry_after:
            outcome = "blocked"
        else:
            challenge = (
                OtpChallenge.objects.select_for_update()
                .filter(phone_number=phone)
                .first()
            )
            if challenge is None or challenge.expires_at <= now:
                outcome = "invalid"  # cannot succeed, so not counted
            elif hmac.compare_digest(
                challenge.code_hash, hash_code(phone, str(code).strip())
            ):
                challenge.delete()
                outcome = "ok"
            else:
                _count_failure(window, now)
                challenge.attempts += 1
                if challenge.attempts >= MAX_CODE_ATTEMPTS:
                    challenge.delete()
                else:
                    challenge.save(update_fields=["attempts"])
                retry_after = _blocked_seconds(window, now)
                if retry_after:
                    outcome = "blocked"
                    logger.warning(
                        "OTP pair blocked: phone ending %s, network %s",
                        phone[-4:],
                        ip_key,
                    )
    # Raise only after the transaction has committed, or the count would roll back.
    if outcome == "ok":
        return phone
    if outcome == "blocked":
        raise OtpBlocked(retry_after)
    raise OtpInvalid("Wrong or expired code")
