import logging

from modules.notifications.adapters.fake import FakeSmsSender
from modules.notifications.ports import get_sms_sender


class RecordingSender:
    sent = []

    def send(self, to, text):
        self.sent.append((to, text))


def test_default_sender_is_the_fake():
    assert isinstance(get_sms_sender(), FakeSmsSender)


def test_fake_sender_writes_the_message_to_the_log(caplog):
    with caplog.at_level(logging.INFO, logger="sms.fake"):
        FakeSmsSender().send("+923001234567", "Your code is 123456")
    assert "+923001234567" in caplog.text
    assert "123456" in caplog.text


def test_setting_swaps_the_sender_without_touching_callers(settings):
    RecordingSender.sent.clear()
    settings.SMS_SENDER = "modules.notifications.tests.test_sms.RecordingSender"
    get_sms_sender().send("+923001234567", "hi")
    assert RecordingSender.sent == [("+923001234567", "hi")]
