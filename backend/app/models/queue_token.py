import uuid
from datetime import date, datetime
from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.enums import TokenStatus


class QueueToken(Base):
    __tablename__ = "queue_tokens"
    __table_args__ = (
        UniqueConstraint(
            "business_id",
            "service_id",
            "service_date",
            "token_number",
            name="uq_daily_service_token_number",
        ),
        Index(
            "ix_queue_tokens_call_next",
            "business_id",
            "status",
            "priority_level",
            "created_at",
        ),
        Index("ix_queue_tokens_grace_expiry", "status", "grace_expires_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    business_id: Mapped[int] = mapped_column(
        ForeignKey("businesses.id", ondelete="CASCADE"),
        nullable=False,
    )
    service_id: Mapped[int] = mapped_column(
        ForeignKey("services.id", ondelete="RESTRICT"),
        nullable=False,
    )
    counter_id: Mapped[int | None] = mapped_column(
        ForeignKey("counters.id", ondelete="SET NULL"),
        nullable=True,
    )
    service_date: Mapped[date] = mapped_column(Date, nullable=False)
    token_number: Mapped[str] = mapped_column(String(20), nullable=False)
    public_tracking_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        unique=True,
        index=True,
        default=uuid.uuid4,
        nullable=False,
    )
    customer_name: Mapped[str] = mapped_column(String(120), nullable=False)
    customer_phone: Mapped[str | None] = mapped_column(String(30), nullable=True)
    customer_meta: Mapped[dict] = mapped_column(
        JSONB,
        nullable=False,
        server_default=text("'{}'::jsonb"),
        default=dict,
    )
    status: Mapped[TokenStatus] = mapped_column(
        Enum(TokenStatus, name="token_status"),
        nullable=False,
        default=TokenStatus.WAITING,
    )
    priority_level: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    rejoin_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    origin_token_id: Mapped[int | None] = mapped_column(
        ForeignKey("queue_tokens.id", ondelete="SET NULL"),
        nullable=True,
    )
    is_walk_in: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    called_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    grace_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    business = relationship("Business", back_populates="tokens")
    service = relationship("Service", back_populates="tokens")
    counter = relationship("Counter", back_populates="tokens")
    events = relationship("QueueEvent", back_populates="token", cascade="all, delete-orphan")
    notifications = relationship(
        "NotificationLog",
        back_populates="token",
        cascade="all, delete-orphan",
    )
    eta_predictions = relationship(
        "EtaPrediction",
        back_populates="token",
        cascade="all, delete-orphan",
    )
