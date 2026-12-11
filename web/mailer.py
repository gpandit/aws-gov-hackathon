"""Send the payment confirmation email.

Set SMTP_HOST (plus SMTP_PORT, SMTP_USER, SMTP_PASS, MAIL_FROM) in web/.env to send real email, for example with a Gmail app
password or a Mailtrap inbox. Without SMTP_HOST nothing is sent; the message is written to web/outbox/ so the demo still shows it.
"""
import os
import secrets
import smtplib
import time
from email.message import EmailMessage
from pathlib import Path
OUTBOX = Path(__file__).parent / "outbox"
def send(to, subject, text):
    """Return "sent", "outbox" (not configured, saved to a file) or "failed"."""
    host = os.environ.get("SMTP_HOST")
    sender = os.environ.get("MAIL_FROM") or os.environ.get("SMTP_USER") or "no-reply@govease.local"
    msg = EmailMessage()
    msg["From"], msg["To"], msg["Subject"] = sender, to, subject
    msg.set_content(text)
    if not host:
        OUTBOX.mkdir(exist_ok=True)
        (OUTBOX / f"{int(time.time())}-{secrets.token_hex(3)}-{to.replace('/', '_')}.eml").write_bytes(bytes(msg))
        return "outbox"
    try:
        port = int(os.environ.get("SMTP_PORT", "587"))
        with (smtplib.SMTP_SSL(host, port, timeout=10) if port == 465 else smtplib.SMTP(host, port, timeout=10)) as s:
            if port != 465:
                s.starttls()
            if os.environ.get("SMTP_USER"):
                s.login(os.environ["SMTP_USER"], os.environ.get("SMTP_PASS", ""))
            s.send_message(msg)
        return "sent"
    except (OSError, smtplib.SMTPException):
        return "failed"
