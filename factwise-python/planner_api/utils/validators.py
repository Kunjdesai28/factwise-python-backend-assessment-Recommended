import json
from typing import Any, Mapping, Sequence
from .exceptions import ValidationException

VALID_TASK_STATUSES = frozenset({"OPEN", "IN_PROGRESS", "COMPLETE"})

def parse_json_request(request: str) -> dict[str, Any]:
    if not isinstance(request, str):
        raise ValidationException("Request must be a string.")
    if request.strip() == "":
        raise ValidationException("Request cannot be empty.")
    try:
        data = json.loads(request)
    except Exception as exc:
        raise ValidationException(f"Invalid JSON format: {exc}") from exc
    if not isinstance(data, dict):
        raise ValidationException("Parsed JSON must be an object.")
    return data

def validate_required_fields(data: Mapping[str, Any], required_fields: Sequence[str]) -> None:
    for field in required_fields:
        if field not in data or data[field] is None:
            raise ValidationException(f"Missing required field: '{field}'.")

def validate_string_type(field_name: str, value: Any) -> None:
    if not isinstance(value, str):
        raise ValidationException(f"Field '{field_name}' must be a string.")

def validate_non_empty_string(field_name: str, value: Any) -> None:
    validate_string_type(field_name, value)
    if value.strip() == "":
        raise ValidationException(f"Field '{field_name}' cannot be empty or blank.")

def validate_max_length(field_name: str, value: str, max_length: int) -> None:
    validate_string_type(field_name, value)
    if len(value) > max_length:
        raise ValidationException(
            f"Field '{field_name}' exceeds maximum allowed length of {max_length} characters."
        )

def validate_id(field_name: str, value: Any) -> None:
    validate_non_empty_string(field_name, value)

def validate_task_status(status: str) -> None:
    validate_non_empty_string("status", status)
    if status not in VALID_TASK_STATUSES:
        allowed = ", ".join(sorted(VALID_TASK_STATUSES))
        raise ValidationException(f"Invalid status '{status}'. Allowed statuses: {allowed}.")

