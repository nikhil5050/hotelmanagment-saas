"""Outgoing email over SMTP (works with Gmail: smtp.gmail.com:587 + an App Password).

Sending runs in a FastAPI background task so the HTTP response time is the same whether or not
the email address exists (no account enumeration) and a slow SMTP server never blocks the user.
"""
import logging
import smtplib
import ssl
from email.message import EmailMessage

from app.core.config import settings

log = logging.getLogger("app.email")


def smtp_configured() -> bool:
    return bool(settings.SMTP_HOST and settings.SMTP_USER and settings.SMTP_PASSWORD)


def send_email(to: str, subject: str, text: str, html: str | None = None) -> bool:
    """Returns True if handed to the SMTP server. Never raises (errors are logged, not shown to users)."""
    if not smtp_configured():
        log.warning("SMTP not configured - email to %s not sent", to)
        return False
    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = settings.SMTP_FROM or settings.SMTP_USER
    msg["To"] = to
    msg.set_content(text)
    if html:
        msg.add_alternative(html, subtype="html")
    try:
        if settings.SMTP_PORT == 465:
            with smtplib.SMTP_SSL(settings.SMTP_HOST, settings.SMTP_PORT, timeout=15, context=ssl.create_default_context()) as s:
                s.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
                s.send_message(msg)
        else:
            with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=15) as s:
                s.starttls(context=ssl.create_default_context())
                s.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
                s.send_message(msg)
        return True
    except Exception:
        log.exception("Failed to send email to %s", to)
        return False


def send_password_reset(to: str, name: str, link: str) -> bool:
    minutes = settings.PASSWORD_RESET_MINUTES
    text = (f"Hi {name},\n\nWe received a request to reset your TableTurn password.\n"
            f"Open this link within {minutes} minutes to choose a new password:\n\n{link}\n\n"
            "If you did not ask for this, you can ignore this email - your password will not change.\n")
    html = (f"<p>Hi {name},</p><p>We received a request to reset your TableTurn password.</p>"
            f'<p><a href="{link}" style="background:#0f766e;color:#fff;padding:10px 18px;border-radius:8px;text-decoration:none">Reset password</a></p>'
            f"<p>This link works for {minutes} minutes. If the button does not work, paste this into your browser:<br>{link}</p>"
            "<p>If you did not ask for this, ignore this email - your password will not change.</p>")
    return send_email(to, "Reset your TableTurn password", text, html)
