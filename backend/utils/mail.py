import os
import smtplib
from email.message import EmailMessage

from flask import current_app


def send_mail(to, subject, body):
    """Send via SMTP when SMTP_HOST is set; otherwise print the email to the server
    console so password reset can be tried locally without a mail server."""
    host = os.environ.get("SMTP_HOST")
    if not host:
        print("\n--- EMAIL (SMTP not configured; shown here instead) ---\nTo: %s\nSubject: %s\n\n%s\n---\n" % (to, subject, body))
        return
    msg = EmailMessage()
    msg["From"] = os.environ.get("MAIL_FROM", os.environ.get("SMTP_USER", "no-reply@localhost"))
    msg["To"], msg["Subject"] = to, subject
    msg.set_content(body)
    try:
        with smtplib.SMTP(host, int(os.environ.get("SMTP_PORT", 587)), timeout=10) as smtp:
            smtp.starttls()
            if os.environ.get("SMTP_USER"):
                smtp.login(os.environ["SMTP_USER"], os.environ.get("SMTP_PASSWORD", ""))
            smtp.send_message(msg)
    except Exception:
        current_app.logger.exception("Could not send email to %s", to)
