from langchain.messages import AnyMessage
from typing import TypedDict, Annotated
from langgraph.graph import MessagesState

class FileState(MessagesState):
    llm_calls: int
    file_path: str
    deposit_slip_id: str
    needs_vision_llm: bool