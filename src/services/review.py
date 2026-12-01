from src.utils.objects import DepositSlip


def compare_reads(first: DepositSlip | None, second: DepositSlip | None) -> list[dict]:
    """List every field where the two reads disagree. Empty if there is no second read."""
    if first is None or second is None:
        return []

    disagreements = []
    for field in ("deposit_date", "deposit_total"):
        first_value, second_value = getattr(first, field), getattr(second, field)
        if first_value != second_value:
            disagreements.append({"field": field, "first_read": str(first_value), "second_read": str(second_value)})

    # Match check rows by check number; a row found in only one read is a disagreement too.
    first_checks = {check.check_number: check for check in first.deposit_slip_checks}
    second_checks = {check.check_number: check for check in second.deposit_slip_checks}
    for check_number in sorted(first_checks.keys() | second_checks.keys()):
        first_check, second_check = first_checks.get(check_number), second_checks.get(check_number)
        first_amount = str(first_check.check_amount) if first_check else None
        second_amount = str(second_check.check_amount) if second_check else None
        if first_amount != second_amount:
            disagreements.append({
                "field": f"check {check_number} amount",
                "first_read": first_amount,
                "second_read": second_amount,
            })
    return disagreements


def build_review_package(state: dict) -> dict:
    """Everything the reviewer needs, as plain JSON. Pure: no database or LLM calls."""
    first_read = state.get("deposit_slip")
    second_read = state.get("second_read")
    return {
        "deposit_slip_id": state["deposit_slip_id"],
        "file_path": state["file_path"],
        "first_read": first_read.model_dump(mode="json") if first_read else None,
        "second_read": second_read.model_dump(mode="json") if second_read else None,
        "disagreements": compare_reads(first_read, second_read),
        "validation_errors": state.get("validation_errors", []),
        "validation_warnings": state.get("validation_warnings", []),
    }
