import pytest

from modules.accounts.tests import support


@pytest.fixture
def sender(settings):
    """Replace the SMS adapter with one that records messages."""
    support.RecordingSender.sent = []
    settings.SMS_SENDER = support.SENDER_PATH
    return support.RecordingSender
