import json
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parent.parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from team_base import TeamBase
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

class TeamServiceImpl(TeamBase):
    def __init__(self, storage: BaseStorageManager | None = None) -> None:
        if storage is not None:
            self.storage = storage
        else:
            self.storage = FileStorageManager()

    def create_team(self, request: str) -> str:
        data = parse_json_request(request)
        validate_required_fields(data, ["name", "description", "admin"])

        name = data["name"]
        description = data["description"]
        admin = data["admin"]

        validate_non_empty_string("name", name)
        validate_max_length("name", name, 64)

        validate_non_empty_string("description", description)
        validate_max_length("description", description, 128)

        validate_id("admin", admin)

        with self.storage.get_lock():
            admin_user = self.storage.get_by_id("users", admin)
            if admin_user is None:
                raise ResourceNotFoundException(f"Admin user with ID '{admin}' not found.")

            existing_teams = self.storage.read_all("teams")
            for t in existing_teams:
                if t.get("name") == name:
                    raise DuplicateResourceException(f"Team with name '{name}' already exists.")

            team_id = str(uuid.uuid4())
            creation_time = datetime.now(timezone.utc).isoformat()

            record = {
                "id": team_id,
                "name": name,
                "description": description,
                "creation_time": creation_time,
                "admin": admin,
                "users": [],
            }

            self.storage.add_record("teams", record)
            return json.dumps({"id": team_id})

    def list_teams(self) -> str:
        teams = self.storage.read_all("teams")
        response = [
            {
                "name": t["name"],
                "description": t.get("description", ""),
                "creation_time": t.get("creation_time", ""),
                "admin": t.get("admin", ""),
            }
            for t in teams
        ]
        return json.dumps(response)

    def describe_team(self, request: str) -> str:
        data = parse_json_request(request)
        validate_required_fields(data, ["id"])
        validate_id("id", data["id"])

        team = self.storage.get_by_id("teams", data["id"])
        if team is None:
            raise ResourceNotFoundException(f"Team with ID '{data['id']}' not found.")

        response = {
            "name": team["name"],
            "description": team.get("description", ""),
            "creation_time": team.get("creation_time", ""),
            "admin": team.get("admin", ""),
        }
        return json.dumps(response)

    def update_team(self, request: str) -> str:
        data = parse_json_request(request)
        validate_required_fields(data, ["id", "team"])
        validate_id("id", data["id"])

        team_obj = data["team"]
        if not isinstance(team_obj, dict):
            raise ValidationException("Field 'team' must be an object.")

        with self.storage.get_lock():
            existing_team = self.storage.get_by_id("teams", data["id"])
            if existing_team is None:
                raise ResourceNotFoundException(f"Team with ID '{data['id']}' not found.")

            updated_fields: dict[str, Any] = {}

            if "name" in team_obj:
                new_name = team_obj["name"]
                validate_non_empty_string("name", new_name)
                validate_max_length("name", new_name, 64)
                if new_name != existing_team["name"]:
                    existing_teams = self.storage.read_all("teams")
                    for t in existing_teams:
                        if t.get("id") != data["id"] and t.get("name") == new_name:
                            raise DuplicateResourceException(f"Team with name '{new_name}' already exists.")
                updated_fields["name"] = new_name

            if "description" in team_obj:
                new_desc = team_obj["description"]
                validate_non_empty_string("description", new_desc)
                validate_max_length("description", new_desc, 128)
                updated_fields["description"] = new_desc

            if "admin" in team_obj:
                new_admin = team_obj["admin"]
                validate_id("admin", new_admin)
                admin_user = self.storage.get_by_id("users", new_admin)
                if admin_user is None:
                    raise ResourceNotFoundException(f"Admin user with ID '{new_admin}' not found.")
                updated_fields["admin"] = new_admin

            if updated_fields:
                self.storage.update_record("teams", data["id"], updated_fields)

            return json.dumps({"status": "SUCCESS", "id": data["id"]})

    def add_users_to_team(self, request: str):
        data = parse_json_request(request)
        validate_required_fields(data, ["id", "users"])
        validate_id("id", data["id"])

        users_list = data["users"]
        if not isinstance(users_list, list):
            raise ValidationException("Field 'users' must be a list.")

        if len(users_list) > 50:
            raise ValidationException("Cannot add more than 50 users in a single request.")

        seen_in_request = set()
        for uid in users_list:
            validate_id("user_id", uid)
            if uid in seen_in_request:
                raise ValidationException(f"Duplicate user ID '{uid}' in request.")
            seen_in_request.add(uid)

        with self.storage.get_lock():
            team = self.storage.get_by_id("teams", data["id"])
            if team is None:
                raise ResourceNotFoundException(f"Team with ID '{data['id']}' not found.")

            current_users = list(team.get("users", []))

            if len(current_users) + len(users_list) > 50:
                raise ValidationException("Team member capacity cannot exceed 50 users.")

            for uid in users_list:
                if uid in current_users:
                    raise DuplicateResourceException(
                        f"User with ID '{uid}' is already a member of team '{data['id']}'."
                    )
                if self.storage.get_by_id("users", uid) is None:
                    raise ResourceNotFoundException(f"User with ID '{uid}' not found.")

            current_users.extend(users_list)
            self.storage.update_record("teams", data["id"], {"users": current_users})
            return json.dumps({"status": "SUCCESS", "id": data["id"]})

    def remove_users_from_team(self, request: str):
        data = parse_json_request(request)
        validate_required_fields(data, ["id", "users"])
        validate_id("id", data["id"])

        users_list = data["users"]
        if not isinstance(users_list, list):
            raise ValidationException("Field 'users' must be a list.")

        if len(users_list) > 50:
            raise ValidationException("Cannot remove more than 50 users in a single request.")

        seen_in_request = set()
        for uid in users_list:
            validate_id("user_id", uid)
            if uid in seen_in_request:
                raise ValidationException(f"Duplicate user ID '{uid}' in request.")
            seen_in_request.add(uid)

        with self.storage.get_lock():
            team = self.storage.get_by_id("teams", data["id"])
            if team is None:
                raise ResourceNotFoundException(f"Team with ID '{data['id']}' not found.")

            current_users = list(team.get("users", []))

            for uid in users_list:
                if uid not in current_users:
                    raise ResourceNotFoundException(
                        f"User with ID '{uid}' is not a member of team '{data['id']}'."
                    )

            to_remove = set(users_list)
            updated_users = [u for u in current_users if u not in to_remove]
            self.storage.update_record("teams", data["id"], {"users": updated_users})
            return json.dumps({"status": "SUCCESS", "id": data["id"]})

    def list_team_users(self, request: str):
        data = parse_json_request(request)
        validate_required_fields(data, ["id"])
        validate_id("id", data["id"])

        team = self.storage.get_by_id("teams", data["id"])
        if team is None:
            raise ResourceNotFoundException(f"Team with ID '{data['id']}' not found.")

        member_ids = team.get("users", [])
        result = []
        for uid in member_ids:
            user = self.storage.get_by_id("users", uid)
            if user is not None:
                result.append({
                    "id": user["id"],
                    "name": user["name"],
                    "display_name": user.get("display_name", ""),
                })

        return json.dumps(result)
