import pymupdf

MIN_CHARS = 20

def page_needs_vision(page: pymupdf.Page) -> bool:
    """A page needs vision if it's an image without enough embedded text."""
    has_enough_text = len(page.get_text().strip()) >= MIN_CHARS
    has_image = bool(page.get_images())
    return has_image and not has_enough_text