from decimal import Decimal

import pymupdf
from src.utils.states import DepositSlipState
from src.services.extraction import read_pdf_with_model, read_text_with_model
from src.services.pdf import page_needs_vision
from src.utils.models import llm, recovery_llm, vision_llm

def inspect_pdf(state: DepositSlipState) -> dict:
    """Use multimodal LLM (vision LLM) for the whole file if any page has any image in it."""
    with pymupdf.open(state["file_path"]) as doc:
        for page in doc:
            if page_needs_vision(page):
                return {"needs_vision_llm": True}
    return {"needs_vision_llm": False}

def read_text_layer(state: DepositSlipState) -> dict:
    deposit_slip = read_text_with_model(llm, state["file_path"])
    return {
        "deposit_slip": deposit_slip,
        "llm_calls": state.get("llm_calls", 0) + 1,
    }


def read_with_vision(state: DepositSlipState) -> dict:
    # Send the whole PDF in one call so front and back are read together.
    deposit_slip = read_pdf_with_model(vision_llm, state["file_path"])
    return {
        "deposit_slip": deposit_slip,
        "llm_calls": state.get("llm_calls", 0) + 1,
    }


def reread_with_second_model(state: DepositSlipState) -> dict:
    """Blind second read with a different model. It never sees the first read, the total or the gap."""
    second_read = read_pdf_with_model(recovery_llm, state["file_path"])
    return {
        "second_read": second_read,
        "recovery_attempts": state.get("recovery_attempts", 0) + 1,
        "llm_calls": state.get("llm_calls", 0) + 1,
    }

MIN_CHECK_NUMBER_LENGTH = 3

def validate_llm_output(state: DepositSlipState) -> dict:
    """Check the extracted slip. Errors make it invalid; warnings only flag it for the reviewer."""
    deposit_slip = state.get("deposit_slip")
    if deposit_slip is None:
        return {"is_valid": False, "validation_errors": ["No deposit slip was extracted."], "validation_warnings": []}

    deposit_total = deposit_slip.deposit_total
    deposit_slip_checks = deposit_slip.deposit_slip_checks

    validation_errors = []
    validation_warnings = []

    if not deposit_slip_checks:
        validation_errors.append("No checks were extracted.")

    check_total = Decimal("0")
    for index, check in enumerate(deposit_slip_checks, start=1):
        check_total += check.check_amount
        if len(check.check_number.strip()) < MIN_CHECK_NUMBER_LENGTH:
            validation_warnings.append(
                f"Check {index}: check number '{check.check_number}' is shorter than {MIN_CHECK_NUMBER_LENGTH} characters."
            )

    if check_total != deposit_total:
        validation_errors.append(
            f"Sum of checks ({check_total}) differs from deposit total ({deposit_total}) "
            f"by {abs(deposit_total - check_total)}."
        )

    return {
        "is_valid": not validation_errors,
        "validation_errors": validation_errors,
        "validation_warnings": validation_warnings,
    }

def human_review(state: DepositSlipState) -> dict:
    pass