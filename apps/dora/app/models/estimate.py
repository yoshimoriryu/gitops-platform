from datetime import datetime
from sqlalchemy import DateTime, Float, ForeignKey, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base


class Estimate(Base):
    __tablename__ = "estimates"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    creator_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id"), nullable=False)
    project_name: Mapped[str] = mapped_column(String, nullable=False)
    client_name: Mapped[str] = mapped_column(String, nullable=False)
    status: Mapped[str] = mapped_column(String, default="draft")  # draft | submitted | approved | rejected
    subtotal_idr: Mapped[int] = mapped_column(Integer, default=0)
    total_idr: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), onupdate=func.now())

    line_items: Mapped[list["EstimateLineItem"]] = relationship(
        "EstimateLineItem", back_populates="estimate", cascade="all, delete-orphan", lazy="selectin"
    )
    applied_multipliers: Mapped[list["EstimateMultiplier"]] = relationship(
        "EstimateMultiplier", back_populates="estimate", cascade="all, delete-orphan", lazy="selectin"
    )


class EstimateLineItem(Base):
    __tablename__ = "estimate_line_items"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    estimate_id: Mapped[int] = mapped_column(Integer, ForeignKey("estimates.id"), nullable=False)
    role_name: Mapped[str] = mapped_column(String, nullable=False)
    seniority: Mapped[str] = mapped_column(String, nullable=False)
    hours: Mapped[int] = mapped_column(Integer, nullable=False)
    rate_snapshot: Mapped[int] = mapped_column(Integer, nullable=False)
    subtotal_idr: Mapped[int] = mapped_column(Integer, nullable=False)

    estimate: Mapped["Estimate"] = relationship("Estimate", back_populates="line_items")


class EstimateMultiplier(Base):
    __tablename__ = "estimate_multipliers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    estimate_id: Mapped[int] = mapped_column(Integer, ForeignKey("estimates.id"), nullable=False)
    multiplier_id: Mapped[int] = mapped_column(Integer, ForeignKey("multipliers.id"), nullable=False)
    factor_snapshot: Mapped[float] = mapped_column(Float, nullable=False)

    estimate: Mapped["Estimate"] = relationship("Estimate", back_populates="applied_multipliers")
