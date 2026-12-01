from langchain.messages import AnyMessage
from typing import TypedDict, Annotated
from langgraph.graph import MessagesState

from src.utils.objects import DepositSlip, ReviewDecision

class DepositSlipState(MessagesState):
    llm_calls: int
    file_path: str
    deposit_slip_id: str
    needs_vision_llm: bool
    deposit_slip: DepositSlip | None
    is_valid: bool
    validation_errors: list[str]
    validation_warnings: list[str]
    second_read: DepositSlip | None
    recovery_attempts: int
    review_decision: ReviewDecision | None
