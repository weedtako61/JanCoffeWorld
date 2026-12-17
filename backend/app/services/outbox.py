from __future__ import annotations

import asyncio
import smtplib
from email.message import EmailMessage
from datetime import datetime, timedelta, timezone
from typing import Any

import httpx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.database import SessionLocal
from app.models import Outbox


async def enqueue(
    session: AsyncSession,
    channel: str,
    recipient: str,
    *,
    subject: str = "",
    payload: dict[str, Any] | None = None,
) -> Outbox:
    message = Outbox(
        channel=channel,
        recipient=recipient,
        subject=subject,
        payload=payload or {},
    )
    session.add(message)
    return message


def _send_email(recipient: str, subject: str, body: str, attachment_path=None) -> None:
    if not settings.smtp_host or not settings.smtp_from:
        raise RuntimeError("SMTP не настроен")
    message = EmailMessage()
    message["From"] = settings.smtp_from
    message["To"] = recipient
    message["Subject"] = subject
    message.set_content(body)
    if attachment_path is not None:
        message.add_attachment(
            attachment_path.read_bytes(),
            maintype="application",
            subtype="pdf",
            filename=attachment_path.name,
        )
    with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=15) as smtp:
        if settings.smtp_starttls:
            smtp.starttls()
        if settings.smtp_user:
            smtp.login(settings.smtp_user, settings.smtp_password)
        smtp.send_message(message)


async def deliver_message(message: Outbox) -> None:
    if message.channel == "email":
        attachment_path = None
        attachments = message.payload.get("attachments", [])
        if attachments:
            from pathlib import Path
            if len(attachments) > 3:
                raise RuntimeError("Слишком много вложений")
            relative = Path(str(attachments[0].get("path", "")))
            root = settings.media_dir.resolve()
            attachment_path = (root / relative).resolve()
            if root not in attachment_path.parents or not attachment_path.is_file():
                raise RuntimeError("Вложение письма не найдено")
        await asyncio.to_thread(
            _send_email,
            message.recipient,
            message.subject,
            str(message.payload.get("text", "")),
            attachment_path,
        )
        return
    if message.channel == "telegram":
        if not settings.telegram_bot_token:
            raise RuntimeError("Telegram Bot API не настроен")
        url = f"https://api.telegram.org/bot{settings.telegram_bot_token}/sendMessage"
        async with httpx.AsyncClient(timeout=12) as client:
            response = await client.post(
                url,
                json={"chat_id": message.recipient, "text": message.payload.get("text", "")},
            )
            response.raise_for_status()
        return
    raise RuntimeError(f"Неизвестный канал outbox: {message.channel}")


async def process_outbox_batch(limit: int = 25) -> int:
    processed = 0
    async with SessionLocal() as session:
        now = datetime.now(timezone.utc)
        result = await session.execute(
            select(Outbox)
            .where(
                Outbox.sent_at.is_(None),
                Outbox.available_at <= now,
                Outbox.attempts < 8,
            )
            .order_by(Outbox.id)
            .limit(limit)
        )
        messages = list(result.scalars())
        for message in messages:
            try:
                await deliver_message(message)
                message.sent_at = datetime.now(timezone.utc)
                message.last_error = None
            except Exception as exc:  # delivery must not stop the worker
                message.attempts += 1
                delay = min(3600, 2 ** min(message.attempts, 10))
                message.available_at = now + timedelta(seconds=delay)
                message.last_error = str(exc)[:1000]
            processed += 1
        await session.commit()
    return processed
