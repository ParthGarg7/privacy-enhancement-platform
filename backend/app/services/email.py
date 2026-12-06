"""
Outbound email (stdlib smtplib only — no extra dependency).

Used by Mode 2's "send release to an email address" feature: a data-preparation user can
email the already-transformed/pseudonymised release CSV straight to a recipient instead of
downloading it and attaching it themselves.

Requires real SMTP_* settings in `.env` (see `.env.example`). With no SMTP_HOST configured,
`send_email` raises EmailNotConfigured — callers turn that into a clear 400, rather than this
silently pretending to deliver mail.
"""
from __future__ import annotations

import smtplib
import ssl
from email.message import EmailMessage
from pathlib import Path

from app.core.config import settings


class EmailNotConfigured(RuntimeError):
    """Raised when SMTP_* has not been filled in with real values in .env."""


def send_email(
    to_email: str,
    subject: str,
    body: str,
    attachment_path: Path | None = None,
    attachment_filename: str | None = None,
) -> None:
    """Send a plain-text email, optionally with one file attached, via SMTP STARTTLS."""
    if not settings.smtp_configured:
        raise EmailNotConfigured(
            "Email is not configured on this server. Set SMTP_HOST, SMTP_FROM_EMAIL "
            "(and SMTP_USERNAME/SMTP_PASSWORD if your provider needs auth) in backend/.env."
        )

    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = f"{settings.SMTP_FROM_NAME} <{settings.SMTP_FROM_EMAIL}>"
    msg["To"] = to_email
    msg.set_content(body)

    if attachment_path is not None:
        data = attachment_path.read_bytes()
        msg.add_attachment(
            data,
            maintype="text",
            subtype="csv",
            filename=attachment_filename or attachment_path.name,
        )

    context = ssl.create_default_context()
    with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=10) as server:
        if settings.SMTP_USE_TLS:
            server.starttls(context=context)
        if settings.SMTP_USERNAME:
            server.login(settings.SMTP_USERNAME, settings.SMTP_PASSWORD)
        server.send_message(msg)
