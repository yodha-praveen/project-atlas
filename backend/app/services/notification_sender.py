from email.message import EmailMessage
import json
import logging
import smtplib
from typing import Protocol
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from app.core.config import settings

logger = logging.getLogger(__name__)


class NotificationDeliveryError(Exception):
    pass


class NotificationSender(Protocol):
    def send_email(self, to_email: str, subject: str, body: str) -> None:
        ...

    def send_discord(self, webhook_url: str, content: str) -> None:
        ...


class StdlibNotificationSender:
    def send_email(self, to_email: str, subject: str, body: str) -> None:
        self.send_rich_email(to_email, subject, body, None)

    def send_rich_email(
        self,
        to_email: str,
        subject: str,
        text_body: str,
        html_body: str | None = None,
    ) -> None:
        if not settings.smtp_host.strip():
            raise NotificationDeliveryError("SMTP is not configured")

        message = EmailMessage()
        message["Subject"] = subject
        message["From"] = settings.smtp_from.strip() or settings.smtp_user.strip()
        message["To"] = to_email
        message.set_content(text_body)
        if html_body:
            message.add_alternative(html_body, subtype="html")

        try:
            with smtplib.SMTP(settings.smtp_host.strip(), settings.smtp_port, timeout=15) as server:
                server.starttls()
                if settings.smtp_user.strip():
                    server.login(settings.smtp_user.strip(), settings.smtp_password)
                server.send_message(message)
        except (smtplib.SMTPException, OSError) as error:
            logger.warning("Email delivery failed: %s", type(error).__name__)
            raise NotificationDeliveryError("Email delivery failed") from None

    def send_discord(self, webhook_url: str, content: str) -> None:
        self.send_discord_embeds(webhook_url, content, None)

    def send_discord_embeds(
        self,
        webhook_url: str,
        content: str,
        embeds: list[dict] | None = None,
    ) -> None:
        body: dict = {"content": content[:2000]}
        if embeds:
            body["embeds"] = embeds[:10]
        payload = json.dumps(body).encode("utf-8")
        request = Request(
            webhook_url,
            data=payload,
            method="POST",
            headers={
                "Content-Type": "application/json",
                "User-Agent": "ProjectAtlas/0.1",
            },
        )
        try:
            with urlopen(request, timeout=15) as response:
                response.read()
        except (HTTPError, URLError, TimeoutError, OSError) as error:
            logger.warning("Discord webhook delivery failed: %s", type(error).__name__)
            raise NotificationDeliveryError("Discord delivery failed") from None
