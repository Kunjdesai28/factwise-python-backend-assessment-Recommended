import json
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parent.parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from user_base import UserBase
from planner_api.storage.file_storage import BaseStorageManager, FileStorageManager
from planner_api.utils.exceptions import (
    DuplicateResourceException,
    ResourceNotFoundException,
    ValidationException,
)
from planner_api.utils.validators import (
    parse_json_request,
    validate_id,
    validate_max_length,
    validate_non_empty_string,
    validate_required_fields,
)

class UserServiceImpl(UserBase):
    def __init__(self, storage: BaseStorageManager | None = None) -> None:
        if storage is not None:
            self.storage = storage
        else:
            self.storage = FileStorageManager()

    def create_user(self, request: str) -> str:
        data = parse_json_request(request)
        validate_required_fields(data, ["name", "display_name"])

        name = data["name"]
        display_name = data["display_name"]

        validate_non_empty_string("name", name)
        validate_max_length("name", name, 64)

        validate_non_empty_string("display_name", display_name)
        validate_max_length("display_name", display_name, 64)

        with self.storage.get_lock():
            existing_users = self.storage.read_all("users")
            for u in existing_users:
                if u.get("name") == name:
                    raise DuplicateResourceException(f"User with name '{name}' already exists.")

            user_id = str(uuid.uuid4())
            creation_time = datetime.now(timezone.utc).isoformat()

            record = {
                "id": user_id,
                "name": name,
                "display_name": display_name,
                "creation_time": creation_time,
            }

            self.storage.add_record("users", record)
            return json.dumps({"id": user_id})

    def list_users(self) -> str:
        users = self.storage.read_all("users")
        response = [
            {
                "name": u["name"],
                "display_name": u["display_name"],
                "creation_time": u["creation_time"],
            }
            for u in users
        ]
        return json.dumps(response)

    def describe_user(self, request: str) -> str:
        data = parse_json_request(request)
        validate_required_fields(data, ["id"])
        validate_id("id", data["id"])

        user = self.storage.get_by_id("users", data["id"])
        if user is None:
            raise ResourceNotFoundException(f"User with ID '{data['id']}' not found.")

        response = {
            "name": user["name"],
            "description": user.get("display_name", ""),
            "creation_time": user["creation_time"],
        }
        return json.dumps(response)

    def update_user(self, request: str) -> str:
        data = parse_json_request(request)
        validate_required_fields(data, ["id", "user"])
        validate_id("id", data["id"])

        user_obj = data["user"]
        if not isinstance(user_obj, dict):
            raise ValidationException("Field 'user' must be an object.")

        with self.storage.get_lock():
            existing_user = self.storage.get_by_id("users", data["id"])
            if existing_user is None:
                raise ResourceNotFoundException(f"User with ID '{data['id']}' not found.")

            updated_fields: dict[str, Any] = {}

            if "name" in user_obj:
                new_name = user_obj["name"]
                validate_non_empty_string("name", new_name)
                validate_max_length("name", new_name, 64)
                if new_name != existing_user["name"]:
                    raise ValidationException("User name cannot be updated.")

            if "display_name" in user_obj:
                new_display_name = user_obj["display_name"]
                validate_non_empty_string("display_name", new_display_name)
                validate_max_length("display_name", new_display_name, 128)
                updated_fields["display_name"] = new_display_name

            if updated_fields:
                self.storage.update_record("users", data["id"], updated_fields)

            return json.dumps({"status": "SUCCESS", "id": data["id"]})

    def get_user_teams(self, request: str) -> str:
        data = parse_json_request(request)
        validate_required_fields(data, ["id"])
        validate_id("id", data["id"])

        user_id = data["id"]
        user = self.storage.get_by_id("users", user_id)
        if user is None:
            raise ResourceNotFoundException(f"User with ID '{user_id}' not found.")

        teams = self.storage.read_all("teams")
        user_teams = [
            {
                "name": t["name"],
                "description": t.get("description", ""),
                "creation_time": t.get("creation_time", ""),
            }
            for t in teams
            if t.get("admin") == user_id
            or user_id in t.get("users", [])
            or user_id in t.get("members", [])
        ]
        return json.dumps(user_teams)

