from typing import Protocol

from django.conf import settings
from django.utils.module_loading import import_string


class SmsDeliveryError(Exception):
    """Raised by an adapter when the provider could not send the message."""


class SmsSender(Protocol):
    def send(self, to: str, text: str) -> None: ...


def get_sms_sender() -> SmsSender:
    """Build the adapter named in settings.SMS_SENDER."""
    return import_string(settings.SMS_SENDER)()
