import logging

logger = logging.getLogger(__name__)


class ConsoleNotificationProvider:
    """Development provider that logs notifications instead of contacting real services."""

    def send(self, channel: str, recipient: str, message: str) -> None:
        logger.info("MOCK %s notification to %s: %s", channel.upper(), recipient, message)
