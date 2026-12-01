from langgraph.graph import END, START, MessagesState, StateGraph

from src.utils.nodes import inspect_pdf, read_text_layer, read_with_vision, validate_llm_output, reread_with_second_model, human_review, save_draft, apply_review
from src.utils.states import DepositSlipState
from src.utils.edges import route_by_pdf_type, route_after_validation

def build_graph(checkpointer=None):
    """Build the deposit slip graph. Pass a checkpointer to make runs pausable and resumable."""
    builder = StateGraph(DepositSlipState)

    builder.add_node("inspect_pdf", inspect_pdf)
    builder.add_node("read_text_layer", read_text_layer)
    builder.add_node("read_with_vision", read_with_vision)
    builder.add_node("validate_llm_output", validate_llm_output)
    builder.add_node("reread_with_second_model", reread_with_second_model)
    builder.add_node("human_review", human_review)
    builder.add_node("save_draft", save_draft)
    builder.add_node("apply_review", apply_review)

    builder.add_edge(START, "inspect_pdf")
    builder.add_conditional_edges("inspect_pdf", route_by_pdf_type)
    builder.add_edge("read_text_layer", "validate_llm_output")
    builder.add_edge("read_with_vision", "validate_llm_output")
    builder.add_conditional_edges("validate_llm_output", route_after_validation)
    builder.add_edge("reread_with_second_model", "save_draft")
    builder.add_edge("save_draft", "human_review")
    builder.add_edge("human_review", "apply_review")
    builder.add_edge("apply_review", END)

    return builder.compile(checkpointer=checkpointer)

agent = build_graph()