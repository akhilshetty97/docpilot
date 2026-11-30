from langgraph.graph import END, START, MessagesState, StateGraph

from src.utils.nodes import inspect_pdf
from src.utils.states import FileState

# Build workflow
agent_builder = StateGraph(FileState)

# Add nodes
agent_builder.add_node("inspect_pdf", inspect_pdf)

agent_builder.add_edge(START, "inspect_pdf")
agent_builder.add_edge("inspect_pdf", END)

# Compile the agent
agent = agent_builder.compile()
