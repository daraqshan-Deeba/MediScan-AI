"""Notification alerts (Telegram Bot API / SMTP) and APScheduler helper (FR-17)."""

from __future__ import annotations

import os
import smtplib
from email.message import EmailMessage
from typing import Callable, Tuple

import httpx


def send_telegram_alert(message: str, chat_id: str | None = None) -> Tuple[bool, str]:
    """Send a reminder or expiry alert via Telegram Bot API."""
    token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
    target_chat = (chat_id or os.getenv("TELEGRAM_CHAT_ID", "")).strip()
    if not token or not target_chat:
        return False, "Telegram is not configured (set TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID in .env)."

    url = f"https://api.telegram.org/bot{token}/sendMessage"
    try:
        with httpx.Client(timeout=8.0) as client:
            resp = client.post(url, json={"chat_id": target_chat, "text": message})
        if resp.status_code == 200:
            return True, "Telegram alert sent."
        return False, f"Telegram API returned status {resp.status_code}."
    except Exception as exc:
        return False, f"Failed to send Telegram alert: {type(exc).__name__}"


def send_email_alert(subject: str, body: str, recipient: str | None = None) -> Tuple[bool, str]:
    """Send a reminder alert via SMTP."""
    host = os.getenv("SMTP_HOST", "").strip()
    port = int(os.getenv("SMTP_PORT", "587") or 587)
    user = os.getenv("SMTP_USER", "").strip()
    password = os.getenv("SMTP_PASSWORD", "").strip()
    sender = os.getenv("SMTP_FROM", user).strip()
    to_addr = (recipient or user).strip()

    if not host or not user or not password or not to_addr:
        return False, "Email SMTP is not configured in .env."

    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = sender
    msg["To"] = to_addr
    msg.set_content(body)

    try:
        with smtplib.SMTP(host, port, timeout=10) as server:
            server.starttls()
            server.login(user, password)
            server.send_message(msg)
        return True, "Email alert sent."
    except Exception as exc:
        return False, f"Failed to send email alert: {type(exc).__name__}"


def send_alert(channel: str, subject: str, message: str, target: str | None = None) -> Tuple[bool, str]:
    """Dispatch an alert to Telegram, email, or in-app log."""
    ch = channel.lower().strip()
    if ch == "telegram":
        return send_telegram_alert(message, chat_id=target)
    if ch == "email":
        return send_email_alert(subject, message, recipient=target)
    return True, "In-app reminder recorded."


def create_background_scheduler() -> object | None:
    """Create an APScheduler BackgroundScheduler if apscheduler is installed."""
    try:
        from apscheduler.schedulers.background import BackgroundScheduler

        scheduler = BackgroundScheduler()
        scheduler.start()
        return scheduler
    except Exception:
        return None


def schedule_daily_job(
    scheduler: object,
    job_id: str,
    hour: int,
    minute: int,
    func: Callable[..., None],
    args: tuple = (),
) -> bool:
    """Register or replace a daily cron reminder job."""
    if scheduler is None:
        return False
    try:
        scheduler.add_job(
            func,
            trigger="cron",
            hour=hour,
            minute=minute,
            id=job_id,
            replace_existing=True,
            args=list(args),
        )
        return True
    except Exception:
        return False
