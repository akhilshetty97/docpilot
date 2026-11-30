import pymupdf
from src.utils.states import FileState
from src.services.pdf import page_needs_vision

def inspect_pdf(state: FileState) -> dict:
    """Use multimodal LLM (vision LLM) for the whole file if any page has any image in it."""
    with pymupdf.open(state["file_path"]) as doc:
        for page in doc:
            if page_needs_vision(page):
                return {"needs_vision_llm": True}
    return {"needs_vision_llm": False}