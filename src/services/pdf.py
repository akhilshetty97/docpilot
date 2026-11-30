import base64
from pathlib import Path

import pymupdf

MIN_CHARS = 20

def page_needs_vision(page: pymupdf.Page) -> bool:
    """A page needs vision if it's an image without enough embedded text."""
    has_enough_text = len(page.get_text().strip()) >= MIN_CHARS
    has_image = bool(page.get_images())
    return has_image and not has_enough_text

def extract_pdf_text(file_path: str) -> str:
    """Return the embedded text of every page, with a marker line before each page."""
    with pymupdf.open(file_path) as doc:
        pages = [
            f"--- page {page.number + 1} ---\n{page.get_text(sort=True).strip()}"
            for page in doc
        ]
    return "\n\n".join(pages)



def pdf_to_base64(file_path: str) -> str:
    """Read a PDF and return its bytes base64-encoded, for a multimodal LLM message."""
    return base64.b64encode(Path(file_path).read_bytes()).decode("ascii")
