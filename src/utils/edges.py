from typing import Literal
from langgraph.graph import StateGraph, START, END
from src.utils.states import DepositSlipState

def route_by_pdf_type(state: DepositSlipState) -> Literal["read_text_layer", "read_with_vision"]:
    """Decide if should extract text through llm or through extraction"""

    needs_vision_llm = state["needs_vision_llm"]
    return "read_with_vision" if needs_vision_llm else "read_text_layer"

def route_after_validation(state: DepositSlipState) -> Literal["human_review", "reread_with_second_model"]:
    if state.get("is_valid"):
        return "human_review"
    return "reread_with_second_model"