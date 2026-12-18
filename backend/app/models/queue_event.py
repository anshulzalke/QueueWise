from datetime import datetime
from sqlalchemy import DateTime, Enum, ForeignKey, Index, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.enums import TokenStatus


class QueueEvent(Base):
    __tablename__ = "queue_events"
    __table_args__ = (
        Index("ix_queue_events_token_created", "token_id", "created_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    token_id: Mapped[int] = mapped_column(
        ForeignKey("queue_tokens.id", ondelete="CASCADE"),
        nullable=False,
    )
    actor_user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    from_status: Mapped[TokenStatus | None] = mapped_column(
        Enum(TokenStatus, name="token_status", create_type=False),
        nullable=True,
    )
    to_status: Mapped[TokenStatus] = mapped_column(
        Enum(TokenStatus, name="token_status", create_type=False),
        nullable=False,
    )
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    token = relationship("QueueToken", back_populates="events")
