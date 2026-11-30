import uuid
from datetime import date, datetime
from decimal import Decimal
from enum import StrEnum
from typing import Any

from sqlalchemy import (
    Date,
    DateTime,
    Enum,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.db.database import Base

# Money columns use Numeric(12, 2) -> Decimal, never float (per PRD).
# Files (original PDF, crops) live on disk; only their paths are stored here.
Money = Numeric(12, 2)


class SlipStatus(StrEnum):
    PROCESSING = "processing"      # agent is running
    NEEDS_REVIEW = "needs_review"  # review package ready, waiting for a human
    APPROVED = "approved"
    REJECTED = "rejected"
    FAILED = "failed"              # pipeline error


class DepositSlip(Base):
    """One uploaded slip. Final fields are filled only when a human approves."""

    __tablename__ = "deposit_slips"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    status: Mapped[SlipStatus] = mapped_column(
        Enum(SlipStatus, native_enum=False, length=20, values_callable=lambda e: [m.value for m in e]), default=SlipStatus.PROCESSING, index=True
    )

    file_path: Mapped[str] = mapped_column(String(512))
    file_hash: Mapped[str] = mapped_column(String(64), unique=True)  # sha256 hex; blocks duplicate uploads

    # Agent's draft before review: both reads, flags, reasons, crop paths, balance result, trace id
    agent_output: Mapped[dict[str, Any] | None] = mapped_column(JSONB)

    # Final, human-approved values (null until approved)
    deposit_date: Mapped[date | None] = mapped_column(Date)
    account_last4: Mapped[str | None] = mapped_column(String(4))
    deposit_total: Mapped[Decimal | None] = mapped_column(Money)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    checks: Mapped[list["DepositSlipCheck"]] = relationship(
        back_populates="slip", cascade="all, delete-orphan", order_by="DepositSlipCheck.row_index"
    )
    edits: Mapped[list["DepositSlipEdit"]] = relationship(
        back_populates="slip", cascade="all, delete-orphan", order_by="DepositSlipEdit.edited_at"
    )


class DepositSlipCheck(Base):
    """One approved check row. Written when the slip is approved."""

    __tablename__ = "deposit_slip_checks"
    __table_args__ = (UniqueConstraint("slip_id", "row_index"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    slip_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("deposit_slips.id", ondelete="CASCADE"), index=True
    )
    row_index: Mapped[int] = mapped_column(Integer)  # 1..N from the template
    check_number: Mapped[str | None] = mapped_column(String(50))  # may hold bank transit no. on some slips
    amount: Mapped[Decimal] = mapped_column(Money)  # NOT NULL
    check_date: Mapped[date | None] = mapped_column(Date)
    crop_path: Mapped[str | None] = mapped_column(String(512))

    slip: Mapped[DepositSlip] = relationship(back_populates="checks")


class DepositSlipEdit(Base):
    """One field the reviewer changed. Source for reviewer edit rate and flag precision/recall."""

    __tablename__ = "deposit_slip_edits"

    id: Mapped[int] = mapped_column(primary_key=True)
    slip_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("deposit_slips.id", ondelete="CASCADE"), index=True
    )
    field: Mapped[str] = mapped_column(String(50))  # "deposit_total", "check.amount", "check.check_number", ...
    row_index: Mapped[int | None] = mapped_column(Integer)  # set for check fields
    old_value: Mapped[str | None] = mapped_column(Text)  # what the agent produced
    new_value: Mapped[str | None] = mapped_column(Text)  # what the reviewer saved
    was_flagged: Mapped[bool]  # was it ⚠️ in the agent output
    edited_by: Mapped[str | None] = mapped_column(String(100))
    edited_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    slip: Mapped[DepositSlip] = relationship(back_populates="edits")
