"""Notification helper - pushes to a self-hosted ntfy topic and/or emails a
self-hosted SMTP relay (e.g. Mailpit), logs either way."""

from __future__ import annotations

import logging
import smtplib
from email.mime.text import MIMEText

import httpx

from better_bot.settings import MailSettings, NtfySettings

log = logging.getLogger(__name__)


def send(subject: str, body: str, tags: str = "", priority: str = "default", click: str = "") -> None:
    log.info(f"Notification: {subject}")
    _send_ntfy(subject, body, tags, priority, click)
    _send_mail(subject, body)


# ntfy's default server-side message-size-limit is 4096 bytes - a Playwright
# `expect(...).to_be_enabled()` timeout error includes the full page
# accessibility-tree dump (easily tens of KB), which blows past that and
# gets the whole push rejected with 400 Bad Request. Truncate only the ntfy
# copy; the emailed body (_send_mail) is unaffected and keeps the full text.
_NTFY_BODY_LIMIT = 3_000


def _send_ntfy(subject: str, body: str, tags: str, priority: str, click: str) -> None:
    settings = NtfySettings()
    if not (settings.ntfy_url and settings.ntfy_topic and settings.ntfy_token):
        log.debug("NTFY_URL/NTFY_TOPIC/NTFY_TOKEN not set - skipping push, logged only")
        return

    if len(body) > _NTFY_BODY_LIMIT:
        body = body[:_NTFY_BODY_LIMIT] + "\n… (truncated, see pod logs/email for full error)"

    headers = {
        "Authorization": f"Bearer {settings.ntfy_token}",
        "Title": subject,
        "Priority": priority,
    }
    if tags:
        headers["Tags"] = tags
    if click:
        headers["Click"] = click

    try:
        resp = httpx.post(
            f"{settings.ntfy_url.rstrip('/')}/{settings.ntfy_topic}",
            content=body.encode("utf-8"),
            headers=headers,
            timeout=10.0,
        )
        resp.raise_for_status()
    except Exception as exc:
        log.warning(f"ntfy push failed: {exc}")


def _send_mail(subject: str, body: str) -> None:
    settings = MailSettings()
    if not (settings.smtp_host and settings.mail_from and settings.mail_to):
        log.debug("SMTP_HOST/MAIL_FROM/MAIL_TO not set - skipping email, logged only")
        return

    msg = MIMEText(body)
    msg["Subject"] = subject
    msg["From"] = settings.mail_from
    msg["To"] = settings.mail_to

    try:
        with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=10) as server:
            server.send_message(msg)
    except Exception as exc:
        log.warning(f"email send failed: {exc}")
