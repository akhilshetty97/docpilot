from langgraph.graph import END, START, MessagesState, StateGraph

from src.utils.nodes import inspect_pdf, read_text_layer, read_with_vision, validate_llm_output, reread_with_second_model, human_review
from src.utils.states import DepositSlipState
from src.utils.edges import route_by_pdf_type, route_after_validation

# Build workflow
agent_builder = StateGraph(DepositSlipState)

# Add nodes
agent_builder.add_node("inspect_pdf", inspect_pdf)
agent_builder.add_node("read_text_layer", read_text_layer)
agent_builder.add_node("read_with_vision", read_with_vision)
agent_builder.add_node("validate_llm_output", validate_llm_output)
agent_builder.add_node("human_review", human_review)
agent_builder.add_node("reread_with_second_model", reread_with_second_model)

agent_builder.add_edge(START, "inspect_pdf")
agent_builder.add_conditional_edges("inspect_pdf", route_by_pdf_type)

agent_builder.add_edge("read_text_layer", "validate_llm_output")
agent_builder.add_edge("read_with_vision", "validate_llm_output")

agent_builder.add_conditional_edges("validate_llm_output",route_after_validation)



# Compile the agent
agent = agent_builder.compile()
