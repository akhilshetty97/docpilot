from datetime import UTC, datetime

from sqlalchemy import delete, insert, update

from src.db import models as db
from src.db.database import SessionLocal
from src.utils.objects import DepositSlip


def mark_needs_review(deposit_slip_id: str, review_package: dict) -> None:
    """Save the agent's draft and set the slip to needs_review. One UPDATE; safe to run twice."""
    with SessionLocal() as session, session.begin():
        result = session.execute(
            update(db.DepositSlip)
            .where(db.DepositSlip.id == deposit_slip_id)
            .values(status=db.SlipStatus.NEEDS_REVIEW, agent_output=review_package)
        )
        if result.rowcount == 0:
            raise ValueError(f"No deposit slip with id {deposit_slip_id}")


def diff_slips(agent_slip: DepositSlip, final_slip: DepositSlip, flagged_fields: set[str]) -> list[dict]:
    """Every field the reviewer changed, comparing check rows by position (row 1, 2, ...)."""
    edits = []

    for field in ("deposit_date", "deposit_total"):
        old, new = getattr(agent_slip, field), getattr(final_slip, field)
        if old != new:
            edits.append({"field": field, "row_index": None, "old_value": str(old), "new_value": str(new),
                          "was_flagged": field in flagged_fields})

    agent_checks, final_checks = agent_slip.deposit_slip_checks, final_slip.deposit_slip_checks
    for row_index in range(1, max(len(agent_checks), len(final_checks)) + 1):
        old_check = agent_checks[row_index - 1] if row_index <= len(agent_checks) else None
        new_check = final_checks[row_index - 1] if row_index <= len(final_checks) else None
        # A check is flagged if the two reads disagreed on it (keyed by the agent's check number).
        was_flagged = old_check is not None and f"check {old_check.check_number} amount" in flagged_fields
        for field in ("check_number", "check_amount", "check_date"):
            old = getattr(old_check, field) if old_check else None
            new = getattr(new_check, field) if new_check else None
            if old != new:
                edits.append({"field": f"check.{field}", "row_index": row_index,
                              "old_value": None if old is None else str(old),
                              "new_value": None if new is None else str(new),
                              "was_flagged": was_flagged})
    return edits


def apply_review_decision(
    deposit_slip_id: str,
    agent_slip: DepositSlip | None,
    final_slip: DepositSlip,
    flagged_fields: set[str],
    reviewer: str | None,
) -> None:
    """Write the approved values, check rows and edit log in one transaction. Safe to run twice.

    """
    check_rows = [
        {
            "slip_id": deposit_slip_id,
            "row_index": row_index,
            "check_number": check.check_number,
            "amount": check.check_amount,
            "check_date": check.check_date,
        }
        for row_index, check in enumerate(final_slip.deposit_slip_checks, start=1)
    ]
    edit_rows = [
        {"slip_id": deposit_slip_id, "edited_by": reviewer, **edit}
        for edit in (diff_slips(agent_slip, final_slip, flagged_fields) if agent_slip else [])
    ]

    with SessionLocal() as session, session.begin():
        result = session.execute(
            update(db.DepositSlip)
            .where(db.DepositSlip.id == deposit_slip_id)
            .values(
                deposit_date=final_slip.deposit_date,
                deposit_total=final_slip.deposit_total,
                status=db.SlipStatus.APPROVED,
                reviewed_at=datetime.now(UTC),
            )
        )
        if result.rowcount == 0:
            raise ValueError(f"No deposit slip with id {deposit_slip_id}")

        # Replace, don't append: a re-run must not duplicate rows.
        session.execute(delete(db.DepositSlipCheck).where(db.DepositSlipCheck.slip_id == deposit_slip_id))
        session.execute(delete(db.DepositSlipEdit).where(db.DepositSlipEdit.slip_id == deposit_slip_id))

        if check_rows:
            session.execute(insert(db.DepositSlipCheck).values(check_rows))
        if edit_rows:
            session.execute(insert(db.DepositSlipEdit).values(edit_rows))
