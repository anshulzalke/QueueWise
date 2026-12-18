from datetime import datetime
from sqlalchemy import DateTime, ForeignKey, Index, Integer, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class EtaPrediction(Base):
    __tablename__ = "eta_predictions"
    __table_args__ = (
        Index("ix_eta_predictions_token_created", "token_id", "created_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    token_id: Mapped[int] = mapped_column(
        ForeignKey("queue_tokens.id", ondelete="CASCADE"),
        nullable=False,
    )
    predicted_wait_minutes: Mapped[int] = mapped_column(Integer, nullable=False)
    active_counters: Mapped[int] = mapped_column(Integer, nullable=False)
    queue_ahead_count: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    token = relationship("QueueToken", back_populates="eta_predictions")
