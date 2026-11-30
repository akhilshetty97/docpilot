from datetime import date
from decimal import Decimal

from pydantic import BaseModel, Field


class DepositSlipCheck(BaseModel):
    check_number: str = Field(
        description="Check number as written in the check row."
    )
    check_amount: Decimal = Field(
        gt=0,
        decimal_places=2,
        description="Amount of this check in dollars, digits only, no $ or commas, e.g. 1450.00.",
    )
    check_date: date | None = Field(
        default=None,
        description="Date written on the check row, if present. Null if the slip has no check date.",
    )


class DepositSlip(BaseModel):
    deposit_date: date = Field(description="Deposit date of the slip.")
    deposit_total: Decimal = Field(
        ge=0,
        decimal_places=2,
        description="Final total deposit as printed on the slip.",
    )
    deposit_slip_checks: list[DepositSlipCheck] = Field(
        description="One entry per check row, in the order listed on the slip. Skip blank rows."
    )