import json
import os
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parent.parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from project_board_base import ProjectBoardBase
from planner_api.storage.file_storage import BaseStorageManager, FileStorageManager
from planner_api.utils.exceptions import (
    DuplicateResourceException,
    InvalidOperationException,
    ResourceNotFoundException,
    ValidationException,
)
from planner_api.utils.validators import (
    parse_json_request,
    validate_id,
    validate_max_length,
    validate_non_empty_string,
    validate_required_fields,
    validate_task_status,
)

class ProjectBoardServiceImpl(ProjectBoardBase):
    def __init__(
        self,
        storage: BaseStorageManager | None = None,
        out_dir: Path | str | None = None,
    ) -> None:
        if storage is not None:
            self.storage = storage
        else:
            self.storage = FileStorageManager()

        if out_dir is not None:
            self.out_dir = Path(out_dir).resolve()
        else:
            try:
                from django.conf import settings
                self.out_dir = Path(settings.OUT_DIR).resolve()
            except Exception:
                self.out_dir = (ROOT_DIR / "out").resolve()

        self.out_dir.mkdir(parents=True, exist_ok=True)

    def create_board(self, request: str):
        data = parse_json_request(request)
        validate_required_fields(data, ["name", "description", "team_id"])

        name = data["name"]
        description = data["description"]
        team_id = data["team_id"]

        validate_non_empty_string("name", name)
        validate_max_length("name", name, 64)

        validate_non_empty_string("description", description)
        validate_max_length("description", description, 128)

        validate_id("team_id", team_id)

        creation_time = data.get("creation_time")
        if creation_time is not None:
            validate_non_empty_string("creation_time", creation_time)
        else:
            creation_time = datetime.now(timezone.utc).isoformat()

        with self.storage.get_lock():
            team = self.storage.get_by_id("teams", team_id)
            if team is None:
                raise ResourceNotFoundException(f"Team with ID '{team_id}' not found.")

            existing_boards = self.storage.read_all("boards")
            for b in existing_boards:
                if b.get("team_id") == team_id and b.get("name") == name:
                    raise DuplicateResourceException(
                        f"Board with name '{name}' already exists for team '{team_id}'."
                    )

            board_id = str(uuid.uuid4())
            record = {
                "id": board_id,
                "name": name,
                "description": description,
                "team_id": team_id,
                "creation_time": creation_time,
                "status": "OPEN",
            }

            self.storage.add_record("boards", record)
            return json.dumps({"id": board_id})

    def close_board(self, request: str) -> str:
        data = parse_json_request(request)
        validate_required_fields(data, ["id"])
        validate_id("id", data["id"])

        board_id = data["id"]

        with self.storage.get_lock():
            board = self.storage.get_by_id("boards", board_id)
            if board is None:
                raise ResourceNotFoundException(f"Board with ID '{board_id}' not found.")

            if board.get("status") == "CLOSED":
                raise InvalidOperationException(f"Board with ID '{board_id}' is already closed.")

            board_tasks = self.storage.find_by_field("tasks", "board_id", board_id)
            incomplete_tasks = [t for t in board_tasks if t.get("status") != "COMPLETE"]
            if incomplete_tasks:
                raise InvalidOperationException(
                    f"Cannot close board '{board_id}'. Found {len(incomplete_tasks)} incomplete task(s)."
                )

            end_time = datetime.now(timezone.utc).isoformat()
            self.storage.update_record("boards", board_id, {
                "status": "CLOSED",
                "end_time": end_time,
            })
            return json.dumps({"status": "SUCCESS", "id": board_id})

    def add_task(self, request: str) -> str:
        data = parse_json_request(request)
        validate_required_fields(data, ["title", "description", "user_id"])

        title = data["title"]
        description = data["description"]
        user_id = data["user_id"]
        board_id = data.get("board_id") or data.get("board")

        if not board_id:
            raise ValidationException("Field 'board_id' is required.")

        validate_non_empty_string("title", title)
        validate_max_length("title", title, 64)

        validate_non_empty_string("description", description)
        validate_max_length("description", description, 128)

        validate_id("user_id", user_id)
        validate_id("board_id", board_id)

        creation_time = data.get("creation_time")
        if creation_time is not None:
            validate_non_empty_string("creation_time", creation_time)
        else:
            creation_time = datetime.now(timezone.utc).isoformat()

        with self.storage.get_lock():
            board = self.storage.get_by_id("boards", board_id)
            if board is None:
                raise ResourceNotFoundException(f"Board with ID '{board_id}' not found.")

            if board.get("status") != "OPEN":
                raise InvalidOperationException(f"Cannot add task to closed board '{board_id}'.")

            user = self.storage.get_by_id("users", user_id)
            if user is None:
                raise ResourceNotFoundException(f"User with ID '{user_id}' not found.")

            board_tasks = self.storage.find_by_field("tasks", "board_id", board_id)
            for t in board_tasks:
                if t.get("title") == title:
                    raise DuplicateResourceException(
                        f"Task with title '{title}' already exists on board '{board_id}'."
                    )

            task_id = str(uuid.uuid4())
            record = {
                "id": task_id,
                "title": title,
                "description": description,
                "user_id": user_id,
                "board_id": board_id,
                "creation_time": creation_time,
                "status": "OPEN",
            }

            self.storage.add_record("tasks", record)
            return json.dumps({"id": task_id})

    def update_task_status(self, request: str):
        data = parse_json_request(request)
        validate_required_fields(data, ["id", "status"])

        task_id = data["id"]
        status = data["status"]

        validate_id("id", task_id)
        validate_task_status(status)

        with self.storage.get_lock():
            task = self.storage.get_by_id("tasks", task_id)
            if task is None:
                raise ResourceNotFoundException(f"Task with ID '{task_id}' not found.")

            board = self.storage.get_by_id("boards", task["board_id"])
            if board is not None and board.get("status") == "CLOSED":
                raise InvalidOperationException(
                    f"Cannot update task '{task_id}' on closed board '{task['board_id']}'."
                )

            self.storage.update_record("tasks", task_id, {"status": status})
            return json.dumps({"status": "SUCCESS", "id": task_id})

    def list_boards(self, request: str) -> str:
        data = parse_json_request(request)
        validate_required_fields(data, ["id"])
        validate_id("id", data["id"])

        team_id = data["id"]

        with self.storage.get_lock():
            team = self.storage.get_by_id("teams", team_id)
            if team is None:
                raise ResourceNotFoundException(f"Team with ID '{team_id}' not found.")

            boards = self.storage.find_by_field("boards", "team_id", team_id)
            open_boards = [
                {"id": b["id"], "name": b["name"]}
                for b in boards
                if b.get("status") == "OPEN"
            ]
            return json.dumps(open_boards)

    def export_board(self, request: str) -> str:
        data = parse_json_request(request)
        validate_required_fields(data, ["id"])
        validate_id("id", data["id"])

        board_id = data["id"]

        with self.storage.get_lock():
            board = self.storage.get_by_id("boards", board_id)
            if board is None:
                raise ResourceNotFoundException(f"Board with ID '{board_id}' not found.")

            team = self.storage.get_by_id("teams", board["team_id"])
            team_name = team["name"] if team else "Unknown Team"

            tasks = self.storage.find_by_field("tasks", "board_id", board_id)

            open_tasks = [t for t in tasks if t.get("status") == "OPEN"]
            in_progress_tasks = [t for t in tasks if t.get("status") == "IN_PROGRESS"]
            complete_tasks = [t for t in tasks if t.get("status") == "COMPLETE"]

            def format_task_entry(task_dict: dict[str, Any]) -> str:
                uid = task_dict.get("user_id", "")
                assigned_user = self.storage.get_by_id("users", uid)
                user_label = (
                    f"{assigned_user['display_name']} (@{assigned_user['name']})"
                    if assigned_user
                    else uid
                )
                return (
                    f"  - [{task_dict.get('id')}] {task_dict.get('title')}\n"
                    f"    Description: {task_dict.get('description')}\n"
                    f"    Assigned To: {user_label}\n"
                    f"    Created: {task_dict.get('creation_time')}\n"
                )

            lines = [
                "=" * 60,
                f"PROJECT BOARD: {board['name'].upper()}",
                "=" * 60,
                f"Board ID:     {board['id']}",
                f"Description:  {board['description']}",
                f"Team:         {team_name} ({board['team_id']})",
                f"Status:       {board['status']}",
                f"Created At:   {board['creation_time']}",
            ]

            if "end_time" in board:
                lines.append(f"Closed At:    {board['end_time']}")

            lines.extend([
                "-" * 60,
                "TASK SUMMARY",
                "-" * 60,
                f"Total Tasks:  {len(tasks)}",
                f"  * OPEN:        {len(open_tasks)}",
                f"  * IN_PROGRESS: {len(in_progress_tasks)}",
                f"  * COMPLETE:    {len(complete_tasks)}",
                "-" * 60,
                "OPEN TASKS",
                "-" * 60,
            ])

            if open_tasks:
                for t in open_tasks:
                    lines.append(format_task_entry(t))
            else:
                lines.append("  (No tasks)\n")

            lines.extend([
                "-" * 60,
                "IN PROGRESS TASKS",
                "-" * 60,
            ])

            if in_progress_tasks:
                for t in in_progress_tasks:
                    lines.append(format_task_entry(t))
            else:
                lines.append("  (No tasks)\n")

            lines.extend([
                "-" * 60,
                "COMPLETE TASKS",
                "-" * 60,
            ])

            if complete_tasks:
                for t in complete_tasks:
                    lines.append(format_task_entry(t))
            else:
                lines.append("  (No tasks)\n")

            lines.append("=" * 60)
            content = "\n".join(lines)

            file_name = f"board_{board_id}.txt"
            file_path = self.out_dir / file_name

            with open(file_path, "w", encoding="utf-8") as f:
                f.write(content)

            return json.dumps({"out_file": file_name})

