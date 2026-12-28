"""SMTP transport. HTML content is escaped; credentials never reach API responses."""

import html
import smtplib
import ssl
from email.message import EmailMessage
from email.utils import formataddr, parseaddr

from backend.app.core.config import settings


def send_email(recipient: str, subject: str, body: str, *, link: str | None = None):
    if not settings.SMTP_ENABLED:
        raise RuntimeError("SMTP is disabled")
    if not settings.SMTP_ALLOW_DEMO_RECIPIENTS and recipient.lower().endswith(
        "@example.com"
    ):
        raise RuntimeError("Demo email destinations disabled")
    if settings.SMTP_USERNAME and settings.SMTP_SECURITY == "none":
        raise RuntimeError("SMTP authentication requires TLS")
    message = EmailMessage()
    message["From"] = formataddr(parseaddr(settings.SMTP_FROM))
    message["To"] = recipient
    message["Subject"] = "SmartLib AI | " + subject
    message.set_content(body + ("\n\n" + link if link else ""))
    html_body = html.escape(body).replace("\n", "<br>")
    button = (
        ""
        if not link
        else (
            f'<p><a style="background:#2344aa;color:white;padding:12px 20px;'
            f'border-radius:8px;text-decoration:none" href="{html.escape(link, quote=True)}">Continue securely</a></p>'
        )
    )
    message.add_alternative(
        f"""<!doctype html><html><body style="background:#eff2f7;font-family:Arial;
        padding:30px;color:#16233c"><div style="max-width:600px;margin:auto;background:white;border-radius:14px;overflow:hidden">
        <div style="background:#14264b;color:white;padding:25px;font-size:23px">SmartLib AI</div>
        <div style="padding:25px"><h2>{html.escape(subject)}</h2><p>{html_body}</p>{button}
        <hr style="border:0;border-top:1px solid #e0e5ed"><small>University Library · Automated notification</small>
        </div></div></body></html>""",
        subtype="html",
    )
    context = ssl.create_default_context()
    factory = smtplib.SMTP_SSL if settings.SMTP_SECURITY == "ssl" else smtplib.SMTP
    kwargs = {"timeout": 12}
    if settings.SMTP_SECURITY == "ssl":
        kwargs["context"] = context
    with factory(settings.SMTP_HOST, settings.SMTP_PORT, **kwargs) as client:
        if settings.SMTP_SECURITY == "starttls":
            client.starttls(context=context)
        if settings.SMTP_USERNAME:
            client.login(
                settings.SMTP_USERNAME, settings.SMTP_PASSWORD.get_secret_value()
            )
        refused = client.send_message(message)
        if refused:
            raise RuntimeError("Recipient refused")
