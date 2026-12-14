from datetime import date, datetime, timezone

from sqlalchemy import Boolean, Date, DateTime, Float, Index, Integer, String, UniqueConstraint, false, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class MarketObservation(Base):
    __tablename__ = "market_observations"
    __table_args__ = (
        UniqueConstraint(
            "observation_date", "state", "district", "market", "commodity", "variety",
            name="uq_market_observation_identity",
        ),
        Index("ix_observation_state_commodity_date", "state", "commodity", "observation_date"),
        Index("ix_observation_market_commodity_date", "market", "commodity", "observation_date"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    observation_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    state: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    district: Mapped[str] = mapped_column(String(100), nullable=False, default="Unknown", server_default="Unknown")
    market: Mapped[str] = mapped_column(String(150), nullable=False, index=True)
    commodity: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    variety: Mapped[str] = mapped_column(String(120), nullable=False, default="Other", server_default="Other")
    min_price: Mapped[float] = mapped_column(Float, nullable=False)
    max_price: Mapped[float] = mapped_column(Float, nullable=False)
    modal_price: Mapped[float] = mapped_column(Float, nullable=False)
    arrival_tonnes: Mapped[float | None] = mapped_column(Float, nullable=True)
    source: Mapped[str] = mapped_column(String(80), nullable=False, default="manual_csv", server_default="manual_csv")
    is_synthetic: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default=false())
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), server_default=func.now())
