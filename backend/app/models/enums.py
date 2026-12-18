import enum


class UserRole(str, enum.Enum):
    OWNER = "OWNER"
    STAFF = "STAFF"


class TokenStatus(str, enum.Enum):
    WAITING = "WAITING"
    ON_THE_WAY = "ON_THE_WAY"
    ARRIVED = "ARRIVED"
    CALLED = "CALLED"
    GRACE_PERIOD = "GRACE_PERIOD"
    SERVING = "SERVING"
    COMPLETED = "COMPLETED"
    NO_SHOW = "NO_SHOW"
    CANCELLED = "CANCELLED"


ACTIVE_TOKEN_STATUSES = {
    TokenStatus.WAITING,
    TokenStatus.ON_THE_WAY,
    TokenStatus.ARRIVED,
    TokenStatus.CALLED,
    TokenStatus.GRACE_PERIOD,
    TokenStatus.SERVING,
}

WAITING_POOL_STATUSES = {
    TokenStatus.WAITING,
    TokenStatus.ON_THE_WAY,
    TokenStatus.ARRIVED,
}


class NotificationChannel(str, enum.Enum):
    WEBSOCKET = "WEBSOCKET"
    BROWSER = "BROWSER"
    SMS = "SMS"
    EMAIL = "EMAIL"
    WHATSAPP = "WHATSAPP"


class NotificationEventType(str, enum.Enum):
    ETA_STAGE = "ETA_STAGE"
    TOKEN_CALLED = "TOKEN_CALLED"
    GRACE_STARTED = "GRACE_STARTED"
    QUEUE_PAUSED = "QUEUE_PAUSED"


class NotificationStatus(str, enum.Enum):
    SENT = "SENT"
    FAILED = "FAILED"
