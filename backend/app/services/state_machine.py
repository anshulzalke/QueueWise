from datetime import datetime, timezone

from fastapi import HTTPException, status

from app.models import QueueEvent, QueueToken, TokenStatus

ALLOWED_TRANSITIONS: dict[TokenStatus, set[TokenStatus]] = {
    TokenStatus.WAITING: {
        TokenStatus.ON_THE_WAY,
        TokenStatus.ARRIVED,
        TokenStatus.CALLED,
        TokenStatus.CANCELLED,
    },
    TokenStatus.ON_THE_WAY: {
        TokenStatus.ARRIVED,
        TokenStatus.CALLED,
        TokenStatus.CANCELLED,
    },
    TokenStatus.ARRIVED: {
        TokenStatus.CALLED,
        TokenStatus.SERVING,
        TokenStatus.CANCELLED,
    },
    TokenStatus.CALLED: {
        TokenStatus.ARRIVED,
        TokenStatus.GRACE_PERIOD,
        TokenStatus.SERVING,
        TokenStatus.NO_SHOW,
        TokenStatus.WAITING,
        TokenStatus.CANCELLED,
    },
    TokenStatus.GRACE_PERIOD: {
        TokenStatus.ARRIVED,
        TokenStatus.SERVING,
        TokenStatus.NO_SHOW,
        TokenStatus.CANCELLED,
    },
    TokenStatus.SERVING: {
        TokenStatus.COMPLETED,
        TokenStatus.CANCELLED,
    },
    TokenStatus.COMPLETED: set(),
    TokenStatus.NO_SHOW: set(),
    TokenStatus.CANCELLED: set(),
}


def validate_transition(from_status: TokenStatus, to_status: TokenStatus) -> None:
    """Enforce valid server-side token state machine transitions."""
    allowed = ALLOWED_TRANSITIONS.get(from_status, set())
    if to_status not in allowed:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Invalid token transition from {from_status.value} to {to_status.value}",
        )


def apply_status_transition(
    token: QueueToken,
    to_status: TokenStatus,
    actor_user_id: int | None = None,
    note: str | None = None,
    expected_version: int | None = None,
) -> QueueEvent:
    """Validate version + transition, mutate token timestamps/version, and return an audit event."""
    if expected_version is not None and token.version != expected_version:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Token was modified concurrently. Please refresh and try again.",
        )

    from_status = token.status
    validate_transition(from_status, to_status)

    now = datetime.now(timezone.utc)
    token.status = to_status
    token.version += 1
    token.updated_at = now

    if to_status == TokenStatus.CALLED:
        token.called_at = now
    elif to_status == TokenStatus.SERVING:
        if token.started_at is None:
            token.started_at = now
        token.grace_expires_at = None
    elif to_status == TokenStatus.COMPLETED:
        if token.started_at is None:
            token.started_at = now
        token.completed_at = now
        token.grace_expires_at = None
    elif to_status in {
        TokenStatus.ARRIVED,
        TokenStatus.CANCELLED,
        TokenStatus.NO_SHOW,
        TokenStatus.WAITING,
    }:
        token.grace_expires_at = None

    return QueueEvent(
        token_id=token.id,
        actor_user_id=actor_user_id,
        from_status=from_status,
        to_status=to_status,
        note=note,
    )
