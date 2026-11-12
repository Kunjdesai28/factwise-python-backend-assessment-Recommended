import json
import tempfile
import threading
from pathlib import Path
from unittest import TestCase
from planner_api.storage.file_storage import FileStorageManager, SUPPORTED_COLLECTIONS
from planner_api.utils.exceptions import ResourceNotFoundException, StorageException

class TestFileStorageManager(TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.storage = FileStorageManager(db_dir=self.temp_dir.name)

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def test_initial_json_file_creation(self) -> None:
        db_path = Path(self.temp_dir.name)
        for collection in SUPPORTED_COLLECTIONS:
            target_file = db_path / f"{collection}.json"
            self.assertTrue(target_file.exists())
            with open(target_file, "r", encoding="utf-8") as f:
                data = json.load(f)
            self.assertEqual(data, [])

    def test_read_empty_storage(self) -> None:
        records = self.storage.read_all("users")
        self.assertEqual(records, [])

    def test_write_and_read_records(self) -> None:
        record = {"id": "u1", "name": "alice", "display_name": "Alice"}
        added = self.storage.add_record("users", record)
        self.assertEqual(added["id"], "u1")

        records = self.storage.read_all("users")
        self.assertEqual(len(records), 1)
        self.assertEqual(records[0]["name"], "alice")

        found = self.storage.get_by_id("users", "u1")
        self.assertIsNotNone(found)
        self.assertEqual(found["display_name"], "Alice")

    def test_find_by_field(self) -> None:
        self.storage.add_record("teams", {"id": "t1", "name": "alpha", "admin": "u1"})
        self.storage.add_record("teams", {"id": "t2", "name": "beta", "admin": "u1"})
        self.storage.add_record("teams", {"id": "t3", "name": "gamma", "admin": "u2"})

        results = self.storage.find_by_field("teams", "admin", "u1")
        self.assertEqual(len(results), 2)
        names = {r["name"] for r in results}
        self.assertEqual(names, {"alpha", "beta"})

    def test_update_record(self) -> None:
        self.storage.add_record("boards", {"id": "b1", "name": "Board 1", "status": "OPEN"})
        updated = self.storage.update_record("boards", "b1", {"status": "CLOSED"})
        self.assertEqual(updated["status"], "CLOSED")

        fetched = self.storage.get_by_id("boards", "b1")
        self.assertEqual(fetched["status"], "CLOSED")

    def test_update_record_not_found(self) -> None:
        with self.assertRaises(ResourceNotFoundException):
            self.storage.update_record("boards", "non-existent", {"status": "CLOSED"})

    def test_delete_record(self) -> None:
        self.storage.add_record("tasks", {"id": "tk1", "title": "Task 1"})
        deleted = self.storage.delete_record("tasks", "tk1")
        self.assertTrue(deleted)
        self.assertIsNone(self.storage.get_by_id("tasks", "tk1"))

        deleted_again = self.storage.delete_record("tasks", "tk1")
        self.assertFalse(deleted_again)

    def test_handling_malformed_json(self) -> None:
        users_file = Path(self.temp_dir.name) / "users.json"
        with open(users_file, "w", encoding="utf-8") as f:
            f.write("{ invalid json")

        with self.assertRaises(StorageException):
            self.storage.read_all("users")

    def test_handling_non_list_json(self) -> None:
        users_file = Path(self.temp_dir.name) / "users.json"
        with open(users_file, "w", encoding="utf-8") as f:
            f.write(json.dumps({"key": "value"}))

        with self.assertRaises(StorageException):
            self.storage.read_all("users")

    def test_unsupported_collection(self) -> None:
        with self.assertRaises(StorageException):
            self.storage.read_all("invalid_collection")

    def test_atomic_write_no_temp_leftovers(self) -> None:
        self.storage.write_all("users", [{"id": "u1", "name": "user1"}])
        temp_files = list(Path(self.temp_dir.name).glob("tmp*"))
        self.assertEqual(len(temp_files), 0)

    def test_concurrent_write_safety(self) -> None:
        num_threads = 10
        writes_per_thread = 20

        def worker(thread_idx: int) -> None:
            for i in range(writes_per_thread):
                record = {
                    "id": f"t_{thread_idx}_{i}",
                    "thread": thread_idx,
                    "index": i,
                }
                self.storage.add_record("tasks", record)

        threads = [
            threading.Thread(target=worker, args=(t_id,))
            for t_id in range(num_threads)
        ]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        all_tasks = self.storage.read_all("tasks")
        self.assertEqual(len(all_tasks), num_threads * writes_per_thread)
        unique_ids = {r["id"] for r in all_tasks}
        self.assertEqual(len(unique_ids), num_threads * writes_per_thread)

