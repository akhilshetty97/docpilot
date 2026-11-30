from langchain_core.language_models import BaseChatModel

from src.services.pdf import extract_pdf_text, pdf_to_base64
from src.utils.objects import DepositSlip
from src.utils.prompts import (
    TEXT_EXTRACTION_SYSTEM_PROMPT,
    TEXT_EXTRACTION_USER_PROMPT,
    VISION_EXTRACTION_SYSTEM_PROMPT,
    VISION_EXTRACTION_USER_PROMPT,
)


def read_text_with_model(model: BaseChatModel, file_path: str) -> DepositSlip:
    """Extract the PDF's text layer and have a model parse it into a DepositSlip."""
    slip_text = extract_pdf_text(file_path)
    messages = [
        {"role": "system", "content": TEXT_EXTRACTION_SYSTEM_PROMPT},
        {"role": "user", "content": TEXT_EXTRACTION_USER_PROMPT.format(slip_text=slip_text)},
    ]
    return model.with_structured_output(DepositSlip).invoke(messages)


def read_pdf_with_model(model: BaseChatModel, file_path: str) -> DepositSlip:
    """Send the whole PDF to a multimodal model in one call and parse it into a DepositSlip."""
    content = [
        {"type": "text", "text": VISION_EXTRACTION_USER_PROMPT},
        {
            "type": "file",
            "base64": pdf_to_base64(file_path),
            "mime_type": "application/pdf",
            "filename": "deposit_slip.pdf",
        },
    ]
    messages = [
        {"role": "system", "content": VISION_EXTRACTION_SYSTEM_PROMPT},
        {"role": "user", "content": content},
    ]
    return model.with_structured_output(DepositSlip).invoke(messages)
