import logging

logger = logging.getLogger("sms.fake")


class FakeSmsSender:
    """Dev only. Logs the message, sends nothing. Never use in production."""

    def send(self, to: str, text: str) -> None:
        logger.warning("FAKE SMS (dev only) to %s: %s", to, text)
