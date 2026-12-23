"""Telegram, WhatsApp, and database-persisted console notification helpers."""

from __future__ import annotations

import logging
from typing import Any, Optional

import httpx

from backend.config import get_settings
from backend.db import db

logger = logging.getLogger("hostel_complaints.notifications")


def send_telegram_message(chat_id: str, text: str) -> bool:
    """Send a Telegram message via Bot API, or log to console if unconfigured."""
    cfg = get_settings()
    if not cfg.telegram_bot_token or not chat_id:
        logger.info("[TELEGRAM - CONSOLE FALLBACK] to=%s | %s", chat_id or "unset", text)
        print(f"[TELEGRAM - CONSOLE FALLBACK] to={chat_id or 'unset'} | {text}")
        return False

    url = f"https://api.telegram.org/bot{cfg.telegram_bot_token}/sendMessage"
    try:
        with httpx.Client(timeout=8.0) as client:
            resp = client.post(url, json={"chat_id": chat_id, "text": text})
            resp.raise_for_status()
        return True
    except Exception as exc:
        logger.warning("Telegram delivery failed (%s); logged instead: %s", exc, text)
        print(f"[TELEGRAM - DELIVERY ERROR: {exc}] to={chat_id} | {text}")
        return False


def send_whatsapp_message(phone: str, text: str) -> bool:
    """Send a WhatsApp message via Cloud API / webhook, or log to console if unconfigured."""
    cfg = get_settings()
    if not cfg.whatsapp_api_token or not phone:
        logger.info("[WHATSAPP - CONSOLE FALLBACK] to=%s | %s", phone or "unset", text)
        print(f"[WHATSAPP - CONSOLE FALLBACK] to={phone or 'unset'} | {text}")
        return False

    api_url = cfg.whatsapp_api_url
    if not api_url and cfg.whatsapp_phone_number_id:
        api_url = (
            f"https://graph.facebook.com/v19.0/"
            f"{cfg.whatsapp_phone_number_id}/messages"
        )
    if not api_url:
        logger.info("[WHATSAPP - CONSOLE FALLBACK] missing URL | to=%s | %s", phone, text)
        print(f"[WHATSAPP - CONSOLE FALLBACK] missing URL | to={phone} | {text}")
        return False

    headers = {
        "Authorization": f"Bearer {cfg.whatsapp_api_token}",
        "Content-Type": "application/json",
    }
    payload = {
        "messaging_product": "whatsapp",
        "to": phone,
        "type": "text",
        "text": {"body": text},
    }
    try:
        with httpx.Client(timeout=8.0) as client:
            resp = client.post(api_url, headers=headers, json=payload)
            resp.raise_for_status()
        return True
    except Exception as exc:
        logger.warning("WhatsApp delivery failed (%s); logged instead: %s", exc, text)
        print(f"[WHATSAPP - DELIVERY ERROR: {exc}] to={phone} | {text}")
        return False


def _record_notification(
    user_id: Optional[int],
    complaint_id: Optional[int],
    channel: str,
    recipient: str,
    title: str,
    message: str,
    delivered: bool = True,
) -> int:
    return db.execute(
        """
        INSERT INTO notifications
            (user_id, complaint_id, channel, recipient, title, message, delivered, is_read)
        VALUES (%s, %s, %s, %s, %s, %s, %s, 0)
        """,
        (user_id, complaint_id, channel, recipient, title, message, int(delivered)),
    )


def notify_user(
    user: Optional[dict[str, Any]],
    complaint_id: Optional[int],
    title: str,
    message: str,
    fallback_recipient: str = "console",
) -> dict[str, Any]:
    """Dispatch notification to user's Telegram/WhatsApp (with console fallback) and persist."""
    cfg = get_settings()
    full_text = f"{title}\n{message}"
    user_id = int(user["id"]) if user and user.get("id") else None
    recipient_label = (
        user.get("email") if user and user.get("email") else fallback_recipient
    )
    channel_used = "console"
    delivered = True

    chat_id = (user or {}).get("telegram_chat_id")
    phone = (user or {}).get("phone")

    if not chat_id and user and user.get("role") == "warden":
        chat_id = cfg.telegram_warden_chat_id or None
    if not phone and user and user.get("role") == "warden":
        phone = cfg.whatsapp_warden_phone or None

    if cfg.telegram_bot_token and chat_id:
        delivered = send_telegram_message(chat_id, full_text)
        channel_used = "telegram"
    elif cfg.whatsapp_api_token and phone:
        delivered = send_whatsapp_message(phone, full_text)
        channel_used = "whatsapp"
    else:
        print(f"[NOTIFICATION:{channel_used}] ({recipient_label}) {title}: {message}")

    notif_id = _record_notification(
        user_id=user_id,
        complaint_id=complaint_id,
        channel=channel_used,
        recipient=str(recipient_label),
        title=title,
        message=message,
        delivered=delivered,
    )
    return {
        "notification_id": notif_id,
        "channel": channel_used,
        "recipient": recipient_label,
        "delivered": delivered,
    }


def notify_student(
    student_id: int, complaint_id: int, title: str, message: str
) -> dict[str, Any]:
    student = db.fetch_one(
        "SELECT id, name, email, role, phone, telegram_chat_id FROM users WHERE id = %s",
        (student_id,),
    )
    return notify_user(
        student,
        complaint_id=complaint_id,
        title=title,
        message=message,
        fallback_recipient=f"student:{student_id}",
    )


def notify_warden(complaint_id: int, title: str, message: str) -> list[dict[str, Any]]:
    wardens = db.fetch_all(
        "SELECT id, name, email, role, phone, telegram_chat_id FROM users WHERE role = 'warden'"
    )
    if not wardens:
        cfg = get_settings()
        pseudo_warden = {
            "id": None,
            "email": "warden@hostel.local",
            "role": "warden",
            "phone": cfg.whatsapp_warden_phone,
            "telegram_chat_id": cfg.telegram_warden_chat_id,
        }
        return [
            notify_user(
                pseudo_warden,
                complaint_id=complaint_id,
                title=title,
                message=message,
                fallback_recipient="warden",
            )
        ]
    return [
        notify_user(
            w,
            complaint_id=complaint_id,
            title=title,
            message=message,
            fallback_recipient=w["email"],
        )
        for w in wardens
    ]
