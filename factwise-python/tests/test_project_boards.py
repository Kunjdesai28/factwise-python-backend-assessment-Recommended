import json
import tempfile
import threading
from pathlib import Path
from unittest import TestCase
from planner_api.services.project_board_service import ProjectBoardServiceImpl
from planner_api.services.team_service import TeamServiceImpl
from planner_api.services.user_service import UserServiceImpl
from planner_api.storage.file_storage import FileStorageManager
from planner_api.utils.exceptions import (
    DuplicateResourceException,
    InvalidOperationException,
    ResourceNotFoundException,
    ValidationException,
)

class TestProjectBoardService(TestCase):
    def setUp(self) -> None:
        self.db_temp_dir = tempfile.TemporaryDirectory()
        self.out_temp_dir = tempfile.TemporaryDirectory()

        self.storage = FileStorageManager(db_dir=self.db_temp_dir.name)
        self.user_service = UserServiceImpl(storage=self.storage)
        self.team_service = TeamServiceImpl(storage=self.storage)
        self.board_service = ProjectBoardServiceImpl(
            storage=self.storage, out_dir=self.out_temp_dir.name
        )

        user_res = json.loads(self.user_service.create_user(json.dumps({
            "name": "board_admin",
            "display_name": "Board Admin"
        })))
        self.user_id = user_res["id"]

        team_res = json.loads(self.team_service.create_team(json.dumps({
            "name": "Alpha Team",
            "description": "Team Alpha",
            "admin": self.user_id
        })))
        self.team_id = team_res["id"]

    def tearDown(self) -> None:
        self.db_temp_dir.cleanup()
        self.out_temp_dir.cleanup()

    def test_create_board_success(self) -> None:
        payload = json.dumps({
            "name": "Sprint 1",
            "description": "Sprint 1 Delivery Board",
            "team_id": self.team_id,
            "creation_time": "2026-02-01T10:00:00",
        })
        res = json.loads(self.board_service.create_board(payload))
        self.assertIn("id", res)
        board_id = res["id"]

        persisted = self.storage.get_by_id("boards", board_id)
        self.assertIsNotNone(persisted)
        self.assertEqual(persisted["name"], "Sprint 1")
        self.assertEqual(persisted["description"], "Sprint 1 Delivery Board")
        self.assertEqual(persisted["team_id"], self.team_id)
        self.assertEqual(persisted["status"], "OPEN")
        self.assertEqual(persisted["creation_time"], "2026-02-01T10:00:00")

    def test_create_board_missing_fields(self) -> None:
        with self.assertRaises(ValidationException):
            self.board_service.create_board(json.dumps({
                "description": "Desc",
                "team_id": self.team_id
            }))

        with self.assertRaises(ValidationException):
            self.board_service.create_board(json.dumps({
                "name": "Sprint",
                "team_id": self.team_id
            }))

        with self.assertRaises(ValidationException):
            self.board_service.create_board(json.dumps({
                "name": "Sprint",
                "description": "Desc"
            }))

    def test_create_board_invalid_json(self) -> None:
        with self.assertRaises(ValidationException):
            self.board_service.create_board("{invalid json")

        with self.assertRaises(ValidationException):
            self.board_service.create_board("")

    def test_create_board_blank_strings(self) -> None:
        with self.assertRaises(ValidationException):
            self.board_service.create_board(json.dumps({
                "name": "   ",
                "description": "Desc",
                "team_id": self.team_id
            }))

        with self.assertRaises(ValidationException):
            self.board_service.create_board(json.dumps({
                "name": "Sprint",
                "description": "   ",
                "team_id": self.team_id
            }))

    def test_create_board_max_length(self) -> None:
        valid_name = "b" * 64
        valid_desc = "d" * 128
        res = json.loads(self.board_service.create_board(json.dumps({
            "name": valid_name,
            "description": valid_desc,
            "team_id": self.team_id
        })))
        self.assertIn("id", res)

        too_long_name = "b" * 65
        with self.assertRaises(ValidationException):
            self.board_service.create_board(json.dumps({
                "name": too_long_name,
                "description": "Desc",
                "team_id": self.team_id
            }))

        too_long_desc = "d" * 129
        with self.assertRaises(ValidationException):
            self.board_service.create_board(json.dumps({
                "name": "Sprint",
                "description": too_long_desc,
                "team_id": self.team_id
            }))

    def test_create_board_duplicate_name_within_same_team(self) -> None:
        payload = json.dumps({
            "name": "Q1 Roadmap",
            "description": "Desc 1",
            "team_id": self.team_id
        })
        self.board_service.create_board(payload)

        duplicate_payload = json.dumps({
            "name": "Q1 Roadmap",
            "description": "Desc 2",
            "team_id": self.team_id
        })
        with self.assertRaises(DuplicateResourceException):
            self.board_service.create_board(duplicate_payload)

    def test_create_board_same_name_different_teams_allowed(self) -> None:
        team_2_res = json.loads(self.team_service.create_team(json.dumps({
            "name": "Beta Team",
            "description": "Team Beta",
            "admin": self.user_id
        })))
        team_2_id = team_2_res["id"]

        b1 = json.loads(self.board_service.create_board(json.dumps({
            "name": "General Board",
            "description": "Desc 1",
            "team_id": self.team_id
        })))
        b2 = json.loads(self.board_service.create_board(json.dumps({
            "name": "General Board",
            "description": "Desc 2",
            "team_id": team_2_id
        })))
        self.assertNotEqual(b1["id"], b2["id"])

    def test_create_board_nonexistent_team(self) -> None:
        with self.assertRaises(ResourceNotFoundException):
            self.board_service.create_board(json.dumps({
                "name": "Ghost Board",
                "description": "Desc",
                "team_id": "nonexistent-team-id"
            }))

    def test_close_board_success_with_all_complete_tasks(self) -> None:
        board_res = json.loads(self.board_service.create_board(json.dumps({
            "name": "Sprint Complete",
            "description": "Desc",
            "team_id": self.team_id
        })))
        board_id = board_res["id"]

        t1 = json.loads(self.board_service.add_task(json.dumps({
            "title": "Task 1",
            "description": "Desc 1",
            "user_id": self.user_id,
            "board_id": board_id
        })))["id"]
        t2 = json.loads(self.board_service.add_task(json.dumps({
            "title": "Task 2",
            "description": "Desc 2",
            "user_id": self.user_id,
            "board_id": board_id
        })))["id"]

        self.board_service.update_task_status(json.dumps({"id": t1, "status": "COMPLETE"}))
        self.board_service.update_task_status(json.dumps({"id": t2, "status": "COMPLETE"}))

        close_res = json.loads(self.board_service.close_board(json.dumps({"id": board_id})))
        self.assertEqual(close_res.get("status"), "SUCCESS")
        self.assertEqual(close_res.get("id"), board_id)

        persisted = self.storage.get_by_id("boards", board_id)
        self.assertEqual(persisted["status"], "CLOSED")
        self.assertIn("end_time", persisted)

    def test_close_board_empty_board_success(self) -> None:
        board_res = json.loads(self.board_service.create_board(json.dumps({
            "name": "Empty Board",
            "description": "Desc",
            "team_id": self.team_id
        })))
        board_id = board_res["id"]

        close_res = json.loads(self.board_service.close_board(json.dumps({"id": board_id})))
        self.assertEqual(close_res.get("status"), "SUCCESS")

        persisted = self.storage.get_by_id("boards", board_id)
        self.assertEqual(persisted["status"], "CLOSED")

    def test_close_board_with_incomplete_tasks_fails(self) -> None:
        board_res = json.loads(self.board_service.create_board(json.dumps({
            "name": "Active Sprint",
            "description": "Desc",
            "team_id": self.team_id
        })))
        board_id = board_res["id"]

        self.board_service.add_task(json.dumps({
            "title": "Incomplete Task",
            "description": "Desc",
            "user_id": self.user_id,
            "board_id": board_id
        }))

        with self.assertRaises(InvalidOperationException):
            self.board_service.close_board(json.dumps({"id": board_id}))

    def test_close_board_already_closed_fails(self) -> None:
        board_res = json.loads(self.board_service.create_board(json.dumps({
            "name": "Already Closed",
            "description": "Desc",
            "team_id": self.team_id
        })))
        board_id = board_res["id"]

        self.board_service.close_board(json.dumps({"id": board_id}))

        with self.assertRaises(InvalidOperationException):
            self.board_service.close_board(json.dumps({"id": board_id}))

    def test_close_board_nonexistent_id(self) -> None:
        with self.assertRaises(ResourceNotFoundException):
            self.board_service.close_board(json.dumps({"id": "missing-board-id"}))

    def test_add_task_success(self) -> None:
        board_res = json.loads(self.board_service.create_board(json.dumps({
            "name": "Task Board",
            "description": "Desc",
            "team_id": self.team_id
        })))
        board_id = board_res["id"]

        payload = json.dumps({
            "title": "Build Auth",
            "description": "Implement authentication endpoints",
            "user_id": self.user_id,
            "board_id": board_id,
            "creation_time": "2026-02-02T12:00:00"
        })
        task_res = json.loads(self.board_service.add_task(payload))
        self.assertIn("id", task_res)
        task_id = task_res["id"]

        persisted = self.storage.get_by_id("tasks", task_id)
        self.assertIsNotNone(persisted)
        self.assertEqual(persisted["title"], "Build Auth")
        self.assertEqual(persisted["description"], "Implement authentication endpoints")
        self.assertEqual(persisted["user_id"], self.user_id)
        self.assertEqual(persisted["board_id"], board_id)
        self.assertEqual(persisted["status"], "OPEN")
        self.assertEqual(persisted["creation_time"], "2026-02-02T12:00:00")

    def test_add_task_missing_fields(self) -> None:
        board_res = json.loads(self.board_service.create_board(json.dumps({
            "name": "Task Board",
            "description": "Desc",
            "team_id": self.team_id
        })))
        board_id = board_res["id"]

        with self.assertRaises(ValidationException):
            self.board_service.add_task(json.dumps({
                "description": "Desc",
                "user_id": self.user_id,
                "board_id": board_id
            }))

        with self.assertRaises(ValidationException):
            self.board_service.add_task(json.dumps({
                "title": "Title",
                "user_id": self.user_id,
                "board_id": board_id
            }))

        with self.assertRaises(ValidationException):
            self.board_service.add_task(json.dumps({
                "title": "Title",
                "description": "Desc",
                "board_id": board_id
            }))

        with self.assertRaises(ValidationException):
            self.board_service.add_task(json.dumps({
                "title": "Title",
                "description": "Desc",
                "user_id": self.user_id
            }))

    def test_add_task_max_length(self) -> None:
        board_res = json.loads(self.board_service.create_board(json.dumps({
            "name": "Task Board",
            "description": "Desc",
            "team_id": self.team_id
        })))
        board_id = board_res["id"]

        valid_title = "t" * 64
        valid_desc = "d" * 128
        res = json.loads(self.board_service.add_task(json.dumps({
            "title": valid_title,
            "description": valid_desc,
            "user_id": self.user_id,
            "board_id": board_id
        })))
        self.assertIn("id", res)

        too_long_title = "t" * 65
        with self.assertRaises(ValidationException):
            self.board_service.add_task(json.dumps({
                "title": too_long_title,
                "description": "Desc",
                "user_id": self.user_id,
                "board_id": board_id
            }))

        too_long_desc = "d" * 129
        with self.assertRaises(ValidationException):
            self.board_service.add_task(json.dumps({
                "title": "Task",
                "description": too_long_desc,
                "user_id": self.user_id,
                "board_id": board_id
            }))

    def test_add_task_to_closed_board_fails(self) -> None:
        board_res = json.loads(self.board_service.create_board(json.dumps({
            "name": "Closed Board",
            "description": "Desc",
            "team_id": self.team_id
        })))
        board_id = board_res["id"]
        self.board_service.close_board(json.dumps({"id": board_id}))

        with self.assertRaises(InvalidOperationException):
            self.board_service.add_task(json.dumps({
                "title": "Late Task",
                "description": "Desc",
                "user_id": self.user_id,
                "board_id": board_id
            }))

    def test_add_task_nonexistent_board(self) -> None:
        with self.assertRaises(ResourceNotFoundException):
            self.board_service.add_task(json.dumps({
                "title": "Orphan Task",
                "description": "Desc",
                "user_id": self.user_id,
                "board_id": "nonexistent-board-id"
            }))

    def test_add_task_nonexistent_user(self) -> None:
        board_res = json.loads(self.board_service.create_board(json.dumps({
            "name": "Task Board",
            "description": "Desc",
            "team_id": self.team_id
        })))
        board_id = board_res["id"]

        with self.assertRaises(ResourceNotFoundException):
            self.board_service.add_task(json.dumps({
                "title": "Task",
                "description": "Desc",
                "user_id": "nonexistent-user-id",
                "board_id": board_id
            }))

    def test_add_task_duplicate_title_on_same_board(self) -> None:
        board_res = json.loads(self.board_service.create_board(json.dumps({
            "name": "Task Board",
            "description": "Desc",
            "team_id": self.team_id
        })))
        board_id = board_res["id"]

        self.board_service.add_task(json.dumps({
            "title": "Unique Task Title",
            "description": "Desc 1",
            "user_id": self.user_id,
            "board_id": board_id
        }))

        with self.assertRaises(DuplicateResourceException):
            self.board_service.add_task(json.dumps({
                "title": "Unique Task Title",
                "description": "Desc 2",
                "user_id": self.user_id,
                "board_id": board_id
            }))

    def test_add_task_same_title_on_different_boards_allowed(self) -> None:
        b1 = json.loads(self.board_service.create_board(json.dumps({
            "name": "Board 1",
            "description": "Desc",
            "team_id": self.team_id
        })))["id"]
        b2 = json.loads(self.board_service.create_board(json.dumps({
            "name": "Board 2",
            "description": "Desc",
            "team_id": self.team_id
        })))["id"]

        t1 = json.loads(self.board_service.add_task(json.dumps({
            "title": "Design Mockups",
            "description": "Desc 1",
            "user_id": self.user_id,
            "board_id": b1
        })))["id"]
        t2 = json.loads(self.board_service.add_task(json.dumps({
            "title": "Design Mockups",
            "description": "Desc 2",
            "user_id": self.user_id,
            "board_id": b2
        })))["id"]

        self.assertNotEqual(t1, t2)

    def test_update_task_status_success(self) -> None:
        board_res = json.loads(self.board_service.create_board(json.dumps({
            "name": "Board",
            "description": "Desc",
            "team_id": self.team_id
        })))
        board_id = board_res["id"]

        task_id = json.loads(self.board_service.add_task(json.dumps({
            "title": "Task",
            "description": "Desc",
            "user_id": self.user_id,
            "board_id": board_id
        })))["id"]

        res_in_prog = json.loads(self.board_service.update_task_status(json.dumps({
            "id": task_id,
            "status": "IN_PROGRESS"
        })))
        self.assertEqual(res_in_prog.get("status"), "SUCCESS")
        self.assertEqual(self.storage.get_by_id("tasks", task_id)["status"], "IN_PROGRESS")

        res_complete = json.loads(self.board_service.update_task_status(json.dumps({
            "id": task_id,
            "status": "COMPLETE"
        })))
        self.assertEqual(res_complete.get("status"), "SUCCESS")
        self.assertEqual(self.storage.get_by_id("tasks", task_id)["status"], "COMPLETE")

    def test_update_task_status_invalid_status(self) -> None:
        board_res = json.loads(self.board_service.create_board(json.dumps({
            "name": "Board",
            "description": "Desc",
            "team_id": self.team_id
        })))
        board_id = board_res["id"]

        task_id = json.loads(self.board_service.add_task(json.dumps({
            "title": "Task",
            "description": "Desc",
            "user_id": self.user_id,
            "board_id": board_id
        })))["id"]

        for invalid in ("DONE", "FINISHED", "open", "PENDING", ""):
            with self.assertRaises(ValidationException):
                self.board_service.update_task_status(json.dumps({
                    "id": task_id,
                    "status": invalid
                }))

    def test_update_task_status_nonexistent_task(self) -> None:
        with self.assertRaises(ResourceNotFoundException):
            self.board_service.update_task_status(json.dumps({
                "id": "missing-task-id",
                "status": "COMPLETE"
            }))

    def test_update_task_status_on_closed_board_fails(self) -> None:
        board_res = json.loads(self.board_service.create_board(json.dumps({
            "name": "Board",
            "description": "Desc",
            "team_id": self.team_id
        })))
        board_id = board_res["id"]

        task_id = json.loads(self.board_service.add_task(json.dumps({
            "title": "Task",
            "description": "Desc",
            "user_id": self.user_id,
            "board_id": board_id
        })))["id"]

        self.board_service.update_task_status(json.dumps({"id": task_id, "status": "COMPLETE"}))
        self.board_service.close_board(json.dumps({"id": board_id}))

        with self.assertRaises(InvalidOperationException):
            self.board_service.update_task_status(json.dumps({
                "id": task_id,
                "status": "IN_PROGRESS"
            }))

    def test_list_boards_only_open_boards_returned(self) -> None:
        b1 = json.loads(self.board_service.create_board(json.dumps({
            "name": "Sprint 1",
            "description": "Desc",
            "team_id": self.team_id
        })))["id"]
        b2 = json.loads(self.board_service.create_board(json.dumps({
            "name": "Sprint 2",
            "description": "Desc",
            "team_id": self.team_id
        })))["id"]
        b3 = json.loads(self.board_service.create_board(json.dumps({
            "name": "Sprint 3",
            "description": "Desc",
            "team_id": self.team_id
        })))["id"]

        self.board_service.close_board(json.dumps({"id": b2}))

        boards = json.loads(self.board_service.list_boards(json.dumps({"id": self.team_id})))
        self.assertEqual(len(boards), 2)
        open_ids = {b["id"] for b in boards}
        self.assertEqual(open_ids, {b1, b3})

        for b in boards:
            self.assertIn("id", b)
            self.assertIn("name", b)

    def test_list_boards_nonexistent_team(self) -> None:
        with self.assertRaises(ResourceNotFoundException):
            self.board_service.list_boards(json.dumps({"id": "nonexistent-team"}))

    def test_export_board_success_and_file_content(self) -> None:
        board_res = json.loads(self.board_service.create_board(json.dumps({
            "name": "Q1 Launch Board",
            "description": "Final Launch Prep",
            "team_id": self.team_id,
            "creation_time": "2026-03-01T08:00:00"
        })))
        board_id = board_res["id"]

        t1 = json.loads(self.board_service.add_task(json.dumps({
            "title": "Setup DNS",
            "description": "Configure domain DNS",
            "user_id": self.user_id,
            "board_id": board_id
        })))["id"]

        t2 = json.loads(self.board_service.add_task(json.dumps({
            "title": "Security Audit",
            "description": "Penetration testing and scan",
            "user_id": self.user_id,
            "board_id": board_id
        })))["id"]

        t3 = json.loads(self.board_service.add_task(json.dumps({
            "title": "CI Deployment",
            "description": "Automated pipeline setup",
            "user_id": self.user_id,
            "board_id": board_id
        })))["id"]

        self.board_service.update_task_status(json.dumps({"id": t2, "status": "IN_PROGRESS"}))
        self.board_service.update_task_status(json.dumps({"id": t3, "status": "COMPLETE"}))

        export_res = json.loads(self.board_service.export_board(json.dumps({"id": board_id})))
        self.assertIn("out_file", export_res)
        file_name = export_res["out_file"]
        self.assertEqual(file_name, f"board_{board_id}.txt")

        exported_path = Path(self.out_temp_dir.name) / file_name
        self.assertTrue(exported_path.exists())

        content = exported_path.read_text(encoding="utf-8")
        self.assertIn("Q1 LAUNCH BOARD", content)
        self.assertIn(board_id, content)
        self.assertIn("Alpha Team", content)
        self.assertIn("TASK SUMMARY", content)
        self.assertIn("Total Tasks:  3", content)
        self.assertIn("* OPEN:        1", content)
        self.assertIn("* IN_PROGRESS: 1", content)
        self.assertIn("* COMPLETE:    1", content)
        self.assertIn("Setup DNS", content)
        self.assertIn("Security Audit", content)
        self.assertIn("CI Deployment", content)
        self.assertIn("Board Admin", content)

    def test_export_board_nonexistent_id(self) -> None:
        with self.assertRaises(ResourceNotFoundException):
            self.board_service.export_board(json.dumps({"id": "nonexistent-board"}))

    def test_concurrent_create_board_duplicate_name_independent_instances(self) -> None:
        num_threads = 10
        barrier = threading.Barrier(num_threads)
        success_count = 0
        duplicate_count = 0
        lock = threading.Lock()

        def worker() -> None:
            nonlocal success_count, duplicate_count
            independent_service = ProjectBoardServiceImpl(
                FileStorageManager(db_dir=self.db_temp_dir.name),
                out_dir=self.out_temp_dir.name,
            )
            barrier.wait()
            try:
                independent_service.create_board(json.dumps({
                    "name": "Concurrent Board",
                    "description": "Desc",
                    "team_id": self.team_id
                }))
                with lock:
                    success_count += 1
            except DuplicateResourceException:
                with lock:
                    duplicate_count += 1

        threads = [threading.Thread(target=worker) for _ in range(num_threads)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        self.assertEqual(success_count, 1)
        self.assertEqual(duplicate_count, num_threads - 1)

        boards = [
            b for b in self.storage.read_all("boards")
            if b.get("team_id") == self.team_id and b.get("name") == "Concurrent Board"
        ]
        self.assertEqual(len(boards), 1)

    def test_concurrent_add_task_duplicate_title_independent_instances(self) -> None:
        board_id = json.loads(self.board_service.create_board(json.dumps({
            "name": "Task Concurrency Board",
            "description": "Desc",
            "team_id": self.team_id
        })))["id"]

        num_threads = 10
        barrier = threading.Barrier(num_threads)
        success_count = 0
        duplicate_count = 0
        lock = threading.Lock()

        def worker() -> None:
            nonlocal success_count, duplicate_count
            independent_service = ProjectBoardServiceImpl(
                FileStorageManager(db_dir=self.db_temp_dir.name),
                out_dir=self.out_temp_dir.name,
            )
            barrier.wait()
            try:
                independent_service.add_task(json.dumps({
                    "title": "Concurrent Task Title",
                    "description": "Desc",
                    "user_id": self.user_id,
                    "board_id": board_id
                }))
                with lock:
                    success_count += 1
            except DuplicateResourceException:
                with lock:
                    duplicate_count += 1

        threads = [threading.Thread(target=worker) for _ in range(num_threads)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        self.assertEqual(success_count, 1)
        self.assertEqual(duplicate_count, num_threads - 1)

        tasks = [
            t for t in self.storage.read_all("tasks")
            if t.get("board_id") == board_id and t.get("title") == "Concurrent Task Title"
        ]
        self.assertEqual(len(tasks), 1)

    def test_concurrent_close_board_independent_instances(self) -> None:
        board_id = json.loads(self.board_service.create_board(json.dumps({
            "name": "Close Race Board",
            "description": "Desc",
            "team_id": self.team_id
        })))["id"]

        num_threads = 5
        barrier = threading.Barrier(num_threads)
        success_count = 0
        invalid_op_count = 0
        lock = threading.Lock()

        def worker() -> None:
            nonlocal success_count, invalid_op_count
            independent_service = ProjectBoardServiceImpl(
                FileStorageManager(db_dir=self.db_temp_dir.name),
                out_dir=self.out_temp_dir.name,
            )
            barrier.wait()
            try:
                independent_service.close_board(json.dumps({"id": board_id}))
                with lock:
                    success_count += 1
            except InvalidOperationException:
                with lock:
                    invalid_op_count += 1

        threads = [threading.Thread(target=worker) for _ in range(num_threads)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        self.assertEqual(success_count, 1)
        self.assertEqual(invalid_op_count, num_threads - 1)

    def test_persistence_across_service_instances(self) -> None:
        b_id = json.loads(self.board_service.create_board(json.dumps({
            "name": "Persistent Board",
            "description": "Desc",
            "team_id": self.team_id
        })))["id"]

        new_instance = ProjectBoardServiceImpl(
            storage=self.storage, out_dir=self.out_temp_dir.name
        )
        boards = json.loads(new_instance.list_boards(json.dumps({"id": self.team_id})))
        self.assertTrue(any(b["id"] == b_id for b in boards))

