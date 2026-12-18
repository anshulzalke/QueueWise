from abc import ABC, abstractmethod
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import (
    Business,
    NotificationChannel,
    NotificationEventType,
    NotificationLog,
    NotificationStatus,
    QueueToken,
    TokenStatus,
)
from app.realtime.manager import ws_manager


class NotificationProvider(ABC):
    """Clean provider interface for MVP WebSocket alerts and future SMS/Email/WhatsApp."""

    channel: NotificationChannel

    @abstractmethod
    async def send(
        self,
        token: QueueToken,
        event_type: NotificationEventType,
        title: str,
        message: str,
        stage_minutes: int | None = None,
    ) -> bool:
        raise NotImplementedError


class WebSocketNotificationProvider(NotificationProvider):
    channel = NotificationChannel.WEBSOCKET

    async def send(
        self,
        token: QueueToken,
        event_type: NotificationEventType,
        title: str,
        message: str,
        stage_minutes: int | None = None,
    ) -> bool:
        room = f"track:{token.public_tracking_id}"
        await ws_manager.broadcast(
            room,
            {
                "event": "notification.alert",
                "data": {
                    "event_type": event_type.value,
                    "stage_minutes": stage_minutes,
                    "title": title,
                    "message": message,
                    "token_number": token.token_number,
                    "sent_at": datetime.now(timezone.utc).isoformat(),
                },
            },
        )
        return True


class SMSNotificationProvider(NotificationProvider):
    """Future SMS integration stub implementing NotificationProvider."""

    channel = NotificationChannel.SMS

    async def send(
        self,
        token: QueueToken,
        event_type: NotificationEventType,
        title: str,
        message: str,
        stage_minutes: int | None = None,
    ) -> bool:
        return False


class EmailNotificationProvider(NotificationProvider):
    """Future Email integration stub implementing NotificationProvider."""

    channel = NotificationChannel.EMAIL

    async def send(
        self,
        token: QueueToken,
        event_type: NotificationEventType,
        title: str,
        message: str,
        stage_minutes: int | None = None,
    ) -> bool:
        return False


class WhatsAppNotificationProvider(NotificationProvider):
    """Future WhatsApp integration stub implementing NotificationProvider."""

    channel = NotificationChannel.WHATSAPP

    async def send(
        self,
        token: QueueToken,
        event_type: NotificationEventType,
        title: str,
        message: str,
        stage_minutes: int | None = None,
    ) -> bool:
        return False


DEFAULT_PROVIDER: NotificationProvider = WebSocketNotificationProvider()


async def dispatch_eta_stage_alerts(
    db: AsyncSession,
    business: Business,
    predictions: list[tuple[QueueToken, int]],
    provider: NotificationProvider = DEFAULT_PROVIDER,
) -> int:
    """
    Evaluate updated ETAs against business.alert_intervals_json and send at most one alert
    per (token_id, channel, ETA_STAGE, stage_minutes) using notification_logs deduplication.
    """
    if business.is_paused or not business.alert_intervals_json:
        return 0

    intervals = sorted({int(x) for x in business.alert_intervals_json if int(x) > 0}, reverse=True)
    if not intervals:
        return 0

    sent_count = 0
    for token, predicted_minutes in predictions:
        if token.status not in {TokenStatus.WAITING, TokenStatus.ON_THE_WAY}:
            continue

        # Pick the tightest crossed stage (e.g. if predicted=4 and intervals=[30,15,5], stage=5)
        crossed = [stage for stage in intervals if predicted_minutes <= stage]
        if not crossed:
            continue
        target_stage = min(crossed)

        existing = await db.execute(
            select(NotificationLog.id).where(
                NotificationLog.token_id == token.id,
                NotificationLog.channel == provider.channel,
                NotificationLog.event_type == NotificationEventType.ETA_STAGE,
                NotificationLog.stage_minutes == target_stage,
            )
        )
        if existing.scalar_one_or_none() is not None:
            continue

        log_entry = NotificationLog(
            token_id=token.id,
            channel=provider.channel,
            event_type=NotificationEventType.ETA_STAGE,
            stage_minutes=target_stage,
            status=NotificationStatus.SENT,
        )
        try:
            async with db.begin_nested():
                db.add(log_entry)
                await db.flush()
            await db.commit()
        except IntegrityError:
            continue

        await provider.send(
            token=token,
            event_type=NotificationEventType.ETA_STAGE,
            title=f"Turn approaching (~{predicted_minutes} min)",
            message=(
                f"Token {token.token_number} is within your {target_stage}-minute alert window "
                f"(estimated {predicted_minutes} min remaining). Please prepare to head to {business.name}."
            ),
            stage_minutes=target_stage,
        )
        sent_count += 1

    return sent_count


async def send_token_event_notification(
    db: AsyncSession,
    token: QueueToken,
    event_type: NotificationEventType,
    title: str,
    message: str,
    provider: NotificationProvider = DEFAULT_PROVIDER,
) -> None:
    db.add(
        NotificationLog(
            token_id=token.id,
            channel=provider.channel,
            event_type=event_type,
            stage_minutes=None,
            status=NotificationStatus.SENT,
        )
    )
    await db.commit()
    await provider.send(
        token=token,
        event_type=event_type,
        title=title,
        message=message,
        stage_minutes=None,
    )
