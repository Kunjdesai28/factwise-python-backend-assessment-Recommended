from unittest import TestCase
from planner_api.utils.exceptions import ValidationException
from planner_api.utils.validators import (
    parse_json_request,
    validate_id,
    validate_max_length,
    validate_non_empty_string,
    validate_required_fields,
    validate_string_type,
    validate_task_status,
)

class TestValidators(TestCase):
    def test_parse_json_request_success(self) -> None:
        payload = '{"name": "john", "count": 2}'
        data = parse_json_request(payload)
        self.assertEqual(data, {"name": "john", "count": 2})

    def test_parse_json_request_invalid_json(self) -> None:
        with self.assertRaises(ValidationException):
            parse_json_request("{broken")

    def test_parse_json_request_non_string(self) -> None:
        with self.assertRaises(ValidationException):
            parse_json_request(123)

    def test_parse_json_request_empty_string(self) -> None:
        with self.assertRaises(ValidationException):
            parse_json_request("   ")

    def test_parse_json_request_non_dict(self) -> None:
        with self.assertRaises(ValidationException):
            parse_json_request('["item1", "item2"]')

    def test_validate_required_fields_success(self) -> None:
        data = {"id": "1", "name": "Team A"}
        validate_required_fields(data, ["id", "name"])

    def test_validate_required_fields_missing(self) -> None:
        data = {"id": "1"}
        with self.assertRaises(ValidationException):
            validate_required_fields(data, ["id", "name"])

    def test_validate_required_fields_none(self) -> None:
        data = {"id": "1", "name": None}
        with self.assertRaises(ValidationException):
            validate_required_fields(data, ["id", "name"])

    def test_validate_string_type(self) -> None:
        validate_string_type("title", "Valid")
        with self.assertRaises(ValidationException):
            validate_string_type("title", 123)

    def test_validate_non_empty_string(self) -> None:
        validate_non_empty_string("title", "Valid")
        with self.assertRaises(ValidationException):
            validate_non_empty_string("title", "   ")

    def test_validate_max_length(self) -> None:
        validate_max_length("title", "Short", 10)
        with self.assertRaises(ValidationException):
            validate_max_length("title", "This is too long", 5)

    def test_validate_id(self) -> None:
        validate_id("user_id", "u_123")
        with self.assertRaises(ValidationException):
            validate_id("user_id", "")

    def test_validate_task_status(self) -> None:
        for status in ("OPEN", "IN_PROGRESS", "COMPLETE"):
            validate_task_status(status)

        for invalid_status in ("PENDING", "DONE", "", "open"):
            with self.assertRaises(ValidationException):
                validate_task_status(invalid_status)

