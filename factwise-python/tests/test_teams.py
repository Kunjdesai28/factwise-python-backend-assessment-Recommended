import json
import tempfile
import threading
from unittest import TestCase
from planner_api.services.team_service import TeamServiceImpl
from planner_api.services.user_service import UserServiceImpl
from planner_api.storage.file_storage import FileStorageManager
from planner_api.utils.exceptions import (
    DuplicateResourceException,
    ResourceNotFoundException,
    ValidationException,
)

class TestTeamService(TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.storage = FileStorageManager(db_dir=self.temp_dir.name)
        self.team_service = TeamServiceImpl(storage=self.storage)
        self.user_service = UserServiceImpl(storage=self.storage)

        admin_res = json.loads(
            self.user_service.create_user(
                json.dumps({"name": "admin_user", "display_name": "Admin User"})
            )
        )
        self.admin_id = admin_res["id"]

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def test_create_team_success(self) -> None:
        payload = json.dumps({
            "name": "Backend Team",
            "description": "Backend Development Team",
            "admin": self.admin_id,
        })
        res_str = self.team_service.create_team(payload)
        res = json.loads(res_str)

        self.assertIn("id", res)
        self.assertTrue(isinstance(res["id"], str))
        self.assertTrue(len(res["id"]) > 0)

        persisted = self.storage.get_by_id("teams", res["id"])
        self.assertIsNotNone(persisted)
        self.assertEqual(persisted["name"], "Backend Team")
        self.assertEqual(persisted["description"], "Backend Development Team")
        self.assertEqual(persisted["admin"], self.admin_id)
        self.assertEqual(persisted["users"], [])
        self.assertIn("creation_time", persisted)

    def test_create_team_missing_required_fields(self) -> None:
        with self.assertRaises(ValidationException):
            self.team_service.create_team(json.dumps({
                "description": "Desc",
                "admin": self.admin_id
            }))

        with self.assertRaises(ValidationException):
            self.team_service.create_team(json.dumps({
                "name": "Team",
                "admin": self.admin_id
            }))

        with self.assertRaises(ValidationException):
            self.team_service.create_team(json.dumps({
                "name": "Team",
                "description": "Desc"
            }))

    def test_create_team_invalid_json(self) -> None:
        with self.assertRaises(ValidationException):
            self.team_service.create_team("{invalid json")

        with self.assertRaises(ValidationException):
            self.team_service.create_team("")

        with self.assertRaises(ValidationException):
            self.team_service.create_team("   ")

    def test_create_team_blank_name_and_description(self) -> None:
        with self.assertRaises(ValidationException):
            self.team_service.create_team(json.dumps({
                "name": "   ",
                "description": "Desc",
                "admin": self.admin_id
            }))

        with self.assertRaises(ValidationException):
            self.team_service.create_team(json.dumps({
                "name": "Team",
                "description": "   ",
                "admin": self.admin_id
            }))

    def test_create_team_max_length_validation(self) -> None:
        valid_name = "t" * 64
        valid_desc = "d" * 128
        res = self.team_service.create_team(json.dumps({
            "name": valid_name,
            "description": valid_desc,
            "admin": self.admin_id
        }))
        self.assertIn("id", json.loads(res))

        too_long_name = "t" * 65
        with self.assertRaises(ValidationException):
            self.team_service.create_team(json.dumps({
                "name": too_long_name,
                "description": "Desc",
                "admin": self.admin_id
            }))

        too_long_desc = "d" * 129
        with self.assertRaises(ValidationException):
            self.team_service.create_team(json.dumps({
                "name": "Team Valid",
                "description": too_long_desc,
                "admin": self.admin_id
            }))

    def test_create_team_duplicate_name_rejection(self) -> None:
        payload = json.dumps({
            "name": "Unique Team",
            "description": "First description",
            "admin": self.admin_id
        })
        self.team_service.create_team(payload)

        duplicate_payload = json.dumps({
            "name": "Unique Team",
            "description": "Second description",
            "admin": self.admin_id
        })
        with self.assertRaises(DuplicateResourceException):
            self.team_service.create_team(duplicate_payload)

    def test_create_team_invalid_and_nonexistent_admin(self) -> None:
        with self.assertRaises(ValidationException):
            self.team_service.create_team(json.dumps({
                "name": "Team X",
                "description": "Desc",
                "admin": ""
            }))

        with self.assertRaises(ResourceNotFoundException):
            self.team_service.create_team(json.dumps({
                "name": "Team Y",
                "description": "Desc",
                "admin": "nonexistent-admin-id"
            }))

    def test_list_teams_success(self) -> None:
        self.team_service.create_team(json.dumps({
            "name": "Team A",
            "description": "Desc A",
            "admin": self.admin_id
        }))
        self.team_service.create_team(json.dumps({
            "name": "Team B",
            "description": "Desc B",
            "admin": self.admin_id
        }))

        listing = json.loads(self.team_service.list_teams())
        self.assertEqual(len(listing), 2)
        team_names = {t["name"] for t in listing}
        self.assertEqual(team_names, {"Team A", "Team B"})
        for t in listing:
            self.assertIn("name", t)
            self.assertIn("description", t)
            self.assertIn("creation_time", t)
            self.assertIn("admin", t)

    def test_list_teams_empty(self) -> None:
        listing = json.loads(self.team_service.list_teams())
        self.assertEqual(listing, [])

    def test_describe_team_success(self) -> None:
        create_res = json.loads(self.team_service.create_team(json.dumps({
            "name": "DevOps Team",
            "description": "Operations & CI/CD",
            "admin": self.admin_id
        })))
        team_id = create_res["id"]

        desc = json.loads(self.team_service.describe_team(json.dumps({"id": team_id})))
        self.assertEqual(desc["name"], "DevOps Team")
        self.assertEqual(desc["description"], "Operations & CI/CD")
        self.assertEqual(desc["admin"], self.admin_id)
        self.assertIn("creation_time", desc)

    def test_describe_team_nonexistent_id(self) -> None:
        with self.assertRaises(ResourceNotFoundException):
            self.team_service.describe_team(json.dumps({"id": "nonexistent-team"}))

    def test_update_team_success(self) -> None:
        create_res = json.loads(self.team_service.create_team(json.dumps({
            "name": "Old Team Name",
            "description": "Old Desc",
            "admin": self.admin_id
        })))
        team_id = create_res["id"]

        new_admin = json.loads(self.user_service.create_user(json.dumps({
            "name": "new_admin",
            "display_name": "New Admin"
        })))["id"]

        update_payload = json.dumps({
            "id": team_id,
            "team": {
                "name": "Updated Team Name",
                "description": "Updated Desc",
                "admin": new_admin
            }
        })
        res_str = self.team_service.update_team(update_payload)
        res = json.loads(res_str)
        self.assertEqual(res.get("status"), "SUCCESS")
        self.assertEqual(res.get("id"), team_id)

        desc = json.loads(self.team_service.describe_team(json.dumps({"id": team_id})))
        self.assertEqual(desc["name"], "Updated Team Name")
        self.assertEqual(desc["description"], "Updated Desc")
        self.assertEqual(desc["admin"], new_admin)

    def test_update_team_duplicate_name_rejection(self) -> None:
        self.team_service.create_team(json.dumps({
            "name": "First Team",
            "description": "Desc 1",
            "admin": self.admin_id
        }))
        res_2 = json.loads(self.team_service.create_team(json.dumps({
            "name": "Second Team",
            "description": "Desc 2",
            "admin": self.admin_id
        })))
        team_2_id = res_2["id"]

        update_payload = json.dumps({
            "id": team_2_id,
            "team": {"name": "First Team"}
        })
        with self.assertRaises(DuplicateResourceException):
            self.team_service.update_team(update_payload)

    def test_update_team_invalid_payload(self) -> None:
        with self.assertRaises(ValidationException):
            self.team_service.update_team(json.dumps({"id": "t1"}))

        with self.assertRaises(ValidationException):
            self.team_service.update_team(json.dumps({"id": "t1", "team": "not-an-object"}))

        with self.assertRaises(ResourceNotFoundException):
            self.team_service.update_team(json.dumps({
                "id": "missing-team-id",
                "team": {"name": "Valid Name"}
            }))

    def test_add_users_to_team_success(self) -> None:
        team_id = json.loads(self.team_service.create_team(json.dumps({
            "name": "Core Team",
            "description": "Core",
            "admin": self.admin_id
        })))["id"]

        u1 = json.loads(self.user_service.create_user(json.dumps({"name": "u1", "display_name": "U1"})))["id"]
        u2 = json.loads(self.user_service.create_user(json.dumps({"name": "u2", "display_name": "U2"})))["id"]

        res_str = self.team_service.add_users_to_team(json.dumps({
            "id": team_id,
            "users": [u1, u2]
        }))
        res = json.loads(res_str)
        self.assertEqual(res.get("status"), "SUCCESS")

        members = json.loads(self.team_service.list_team_users(json.dumps({"id": team_id})))
        self.assertEqual(len(members), 2)
        member_ids = {m["id"] for m in members}
        self.assertEqual(member_ids, {u1, u2})

    def test_add_users_duplicate_in_request(self) -> None:
        team_id = json.loads(self.team_service.create_team(json.dumps({
            "name": "Core Team",
            "description": "Core",
            "admin": self.admin_id
        })))["id"]

        u1 = json.loads(self.user_service.create_user(json.dumps({"name": "u1", "display_name": "U1"})))["id"]

        with self.assertRaises(ValidationException):
            self.team_service.add_users_to_team(json.dumps({
                "id": team_id,
                "users": [u1, u1]
            }))

    def test_add_users_already_member_rejection(self) -> None:
        team_id = json.loads(self.team_service.create_team(json.dumps({
            "name": "Core Team",
            "description": "Core",
            "admin": self.admin_id
        })))["id"]

        u1 = json.loads(self.user_service.create_user(json.dumps({"name": "u1", "display_name": "U1"})))["id"]
        self.team_service.add_users_to_team(json.dumps({"id": team_id, "users": [u1]}))

        with self.assertRaises(DuplicateResourceException):
            self.team_service.add_users_to_team(json.dumps({
                "id": team_id,
                "users": [u1]
            }))

    def test_add_users_nonexistent_user(self) -> None:
        team_id = json.loads(self.team_service.create_team(json.dumps({
            "name": "Core Team",
            "description": "Core",
            "admin": self.admin_id
        })))["id"]

        with self.assertRaises(ResourceNotFoundException):
            self.team_service.add_users_to_team(json.dumps({
                "id": team_id,
                "users": ["nonexistent-user-id"]
            }))

    def test_add_users_capacity_and_request_size_limits(self) -> None:
        team_id = json.loads(self.team_service.create_team(json.dumps({
            "name": "Large Team",
            "description": "Large",
            "admin": self.admin_id
        })))["id"]

        user_ids = []
        for i in range(51):
            uid = json.loads(self.user_service.create_user(json.dumps({
                "name": f"usr_{i}",
                "display_name": f"User {i}"
            })))["id"]
            user_ids.append(uid)

        with self.assertRaises(ValidationException):
            self.team_service.add_users_to_team(json.dumps({
                "id": team_id,
                "users": user_ids
            }))

        self.team_service.add_users_to_team(json.dumps({
            "id": team_id,
            "users": user_ids[:50]
        }))

        with self.assertRaises(ValidationException):
            self.team_service.add_users_to_team(json.dumps({
                "id": team_id,
                "users": [user_ids[50]]
            }))

    def test_remove_users_success(self) -> None:
        team_id = json.loads(self.team_service.create_team(json.dumps({
            "name": "Team Delta",
            "description": "Delta",
            "admin": self.admin_id
        })))["id"]

        u1 = json.loads(self.user_service.create_user(json.dumps({"name": "u1", "display_name": "U1"})))["id"]
        u2 = json.loads(self.user_service.create_user(json.dumps({"name": "u2", "display_name": "U2"})))["id"]

        self.team_service.add_users_to_team(json.dumps({"id": team_id, "users": [u1, u2]}))

        res_str = self.team_service.remove_users_from_team(json.dumps({
            "id": team_id,
            "users": [u1]
        }))
        res = json.loads(res_str)
        self.assertEqual(res.get("status"), "SUCCESS")

        remaining = json.loads(self.team_service.list_team_users(json.dumps({"id": team_id})))
        self.assertEqual(len(remaining), 1)
        self.assertEqual(remaining[0]["id"], u2)

    def test_remove_users_not_member(self) -> None:
        team_id = json.loads(self.team_service.create_team(json.dumps({
            "name": "Team Echo",
            "description": "Echo",
            "admin": self.admin_id
        })))["id"]

        u1 = json.loads(self.user_service.create_user(json.dumps({"name": "u1", "display_name": "U1"})))["id"]

        with self.assertRaises(ResourceNotFoundException):
            self.team_service.remove_users_from_team(json.dumps({
                "id": team_id,
                "users": [u1]
            }))

    def test_remove_users_request_size_limit(self) -> None:
        team_id = json.loads(self.team_service.create_team(json.dumps({
            "name": "Team Foxtrot",
            "description": "Foxtrot",
            "admin": self.admin_id
        })))["id"]

        dummy_list = [f"id_{i}" for i in range(51)]
        with self.assertRaises(ValidationException):
            self.team_service.remove_users_from_team(json.dumps({
                "id": team_id,
                "users": dummy_list
            }))

    def test_team_administrator_membership_behavior(self) -> None:
        team_id = json.loads(self.team_service.create_team(json.dumps({
            "name": "Admin Team",
            "description": "Testing Admin Membership",
            "admin": self.admin_id
        })))["id"]

        initial_users = json.loads(self.team_service.list_team_users(json.dumps({"id": team_id})))
        self.assertEqual(initial_users, [])

        self.team_service.add_users_to_team(json.dumps({
            "id": team_id,
            "users": [self.admin_id]
        }))

        updated_users = json.loads(self.team_service.list_team_users(json.dumps({"id": team_id})))
        self.assertEqual(len(updated_users), 1)
        self.assertEqual(updated_users[0]["id"], self.admin_id)

    def test_persistence_across_service_instances(self) -> None:
        team_id = json.loads(self.team_service.create_team(json.dumps({
            "name": "Persistent Team",
            "description": "Persistent Desc",
            "admin": self.admin_id
        })))["id"]

        new_instance = TeamServiceImpl(storage=self.storage)
        desc = json.loads(new_instance.describe_team(json.dumps({"id": team_id})))
        self.assertEqual(desc["name"], "Persistent Team")
        self.assertEqual(desc["admin"], self.admin_id)

    def test_integration_with_get_user_teams(self) -> None:
        member = json.loads(self.user_service.create_user(json.dumps({
            "name": "team_member",
            "display_name": "Team Member"
        })))["id"]

        t1 = json.loads(self.team_service.create_team(json.dumps({
            "name": "Administered Team",
            "description": "Administered by admin_id",
            "admin": self.admin_id
        })))["id"]

        t2 = json.loads(self.team_service.create_team(json.dumps({
            "name": "Joined Team",
            "description": "Member joined",
            "admin": self.admin_id
        })))["id"]

        self.team_service.add_users_to_team(json.dumps({
            "id": t2,
            "users": [member]
        }))

        admin_teams = json.loads(self.user_service.get_user_teams(json.dumps({"id": self.admin_id})))
        self.assertEqual(len(admin_teams), 2)
        admin_team_names = {t["name"] for t in admin_teams}
        self.assertEqual(admin_team_names, {"Administered Team", "Joined Team"})

        member_teams = json.loads(self.user_service.get_user_teams(json.dumps({"id": member})))
        self.assertEqual(len(member_teams), 1)
        self.assertEqual(member_teams[0]["name"], "Joined Team")

        self.team_service.remove_users_from_team(json.dumps({
            "id": t2,
            "users": [member]
        }))

        member_teams_after_removal = json.loads(
            self.user_service.get_user_teams(json.dumps({"id": member}))
        )
        self.assertEqual(len(member_teams_after_removal), 0)

    def test_concurrent_create_team_duplicate_name(self) -> None:
        num_threads = 10
        barrier = threading.Barrier(num_threads)
        success_count = 0
        duplicate_count = 0
        lock = threading.Lock()

        def worker() -> None:
            nonlocal success_count, duplicate_count
            barrier.wait()
            try:
                self.team_service.create_team(json.dumps({
                    "name": "Concurrent Team",
                    "description": "Desc",
                    "admin": self.admin_id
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

        all_teams = [t for t in self.storage.read_all("teams") if t.get("name") == "Concurrent Team"]
        self.assertEqual(len(all_teams), 1)

    def test_concurrent_add_users_beyond_capacity(self) -> None:
        team_id = json.loads(self.team_service.create_team(json.dumps({
            "name": "Capacity Team",
            "description": "Desc",
            "admin": self.admin_id
        })))["id"]

        initial_users = []
        for i in range(40):
            uid = json.loads(self.user_service.create_user(json.dumps({
                "name": f"init_u_{i}",
                "display_name": f"Init {i}"
            })))["id"]
            initial_users.append(uid)

        self.team_service.add_users_to_team(json.dumps({
            "id": team_id,
            "users": initial_users
        }))

        batch1 = []
        batch2 = []
        batch3 = []
        for i in range(5):
            b1_id = json.loads(self.user_service.create_user(json.dumps({
                "name": f"b1_u_{i}",
                "display_name": f"B1 {i}"
            })))["id"]
            batch1.append(b1_id)

            b2_id = json.loads(self.user_service.create_user(json.dumps({
                "name": f"b2_u_{i}",
                "display_name": f"B2 {i}"
            })))["id"]
            batch2.append(b2_id)

            b3_id = json.loads(self.user_service.create_user(json.dumps({
                "name": f"b3_u_{i}",
                "display_name": f"B3 {i}"
            })))["id"]
            batch3.append(b3_id)

        barrier = threading.Barrier(3)
        success_batches = 0
        capacity_failures = 0
        lock = threading.Lock()

        def worker(batch: list[str]) -> None:
            nonlocal success_batches, capacity_failures
            barrier.wait()
            try:
                self.team_service.add_users_to_team(json.dumps({
                    "id": team_id,
                    "users": batch
                }))
                with lock:
                    success_batches += 1
            except ValidationException:
                with lock:
                    capacity_failures += 1

        threads = [
            threading.Thread(target=worker, args=(batch1,)),
            threading.Thread(target=worker, args=(batch2,)),
            threading.Thread(target=worker, args=(batch3,)),
        ]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        self.assertEqual(success_batches, 2)
        self.assertEqual(capacity_failures, 1)

        members = json.loads(self.team_service.list_team_users(json.dumps({"id": team_id})))
        self.assertEqual(len(members), 50)

    def test_concurrent_add_same_user(self) -> None:
        team_id = json.loads(self.team_service.create_team(json.dumps({
            "name": "Same User Team",
            "description": "Desc",
            "admin": self.admin_id
        })))["id"]

        target_user = json.loads(self.user_service.create_user(json.dumps({
            "name": "target_user",
            "display_name": "Target"
        })))["id"]

        num_threads = 10
        barrier = threading.Barrier(num_threads)
        success_count = 0
        duplicate_count = 0
        lock = threading.Lock()

        def worker() -> None:
            nonlocal success_count, duplicate_count
            barrier.wait()
            try:
                self.team_service.add_users_to_team(json.dumps({
                    "id": team_id,
                    "users": [target_user]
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

        members = json.loads(self.team_service.list_team_users(json.dumps({"id": team_id})))
        self.assertEqual(len(members), 1)
        self.assertEqual(members[0]["id"], target_user)

    def test_concurrent_add_distinct_users_no_overwrites(self) -> None:
        team_id = json.loads(self.team_service.create_team(json.dumps({
            "name": "Distinct Users Team",
            "description": "Desc",
            "admin": self.admin_id
        })))["id"]

        user_ids = []
        for i in range(20):
            uid = json.loads(self.user_service.create_user(json.dumps({
                "name": f"distinct_u_{i}",
                "display_name": f"Distinct {i}"
            })))["id"]
            user_ids.append(uid)

        barrier = threading.Barrier(20)

        def worker(uid: str) -> None:
            barrier.wait()
            self.team_service.add_users_to_team(json.dumps({
                "id": team_id,
                "users": [uid]
            }))

        threads = [threading.Thread(target=worker, args=(uid,)) for uid in user_ids]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        members = json.loads(self.team_service.list_team_users(json.dumps({"id": team_id})))
        self.assertEqual(len(members), 20)
        found_ids = {m["id"] for m in members}
        self.assertEqual(found_ids, set(user_ids))

    def test_independent_storage_instances_share_same_lock(self) -> None:
        fsm1 = FileStorageManager(db_dir=self.temp_dir.name)
        fsm2 = FileStorageManager(db_dir=self.temp_dir.name)
        self.assertIs(fsm1.get_lock(), fsm2.get_lock())

    def test_default_constructed_services_share_same_lock(self) -> None:
        service_a = TeamServiceImpl()
        service_b = TeamServiceImpl()
        self.assertIs(service_a.storage.get_lock(), service_b.storage.get_lock())

    def test_concurrent_duplicate_team_creation_independent_service_instances(self) -> None:
        num_threads = 10
        barrier = threading.Barrier(num_threads)
        success_count = 0
        duplicate_count = 0
        lock = threading.Lock()

        def worker() -> None:
            nonlocal success_count, duplicate_count
            independent_service = TeamServiceImpl(FileStorageManager(db_dir=self.temp_dir.name))
            barrier.wait()
            try:
                independent_service.create_team(json.dumps({
                    "name": "Multi Instance Team",
                    "description": "Desc",
                    "admin": self.admin_id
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

        all_matching = [t for t in self.storage.read_all("teams") if t.get("name") == "Multi Instance Team"]
        self.assertEqual(len(all_matching), 1)

    def test_concurrent_membership_additions_independent_service_instances(self) -> None:
        team_id = json.loads(self.team_service.create_team(json.dumps({
            "name": "Multi Add Team",
            "description": "Desc",
            "admin": self.admin_id
        })))["id"]

        user_ids = []
        for i in range(10):
            uid = json.loads(self.user_service.create_user(json.dumps({
                "name": f"multi_u_{i}",
                "display_name": f"Multi {i}"
            })))["id"]
            user_ids.append(uid)

        barrier = threading.Barrier(10)

        def worker(uid: str) -> None:
            independent_service = TeamServiceImpl(FileStorageManager(db_dir=self.temp_dir.name))
            barrier.wait()
            independent_service.add_users_to_team(json.dumps({
                "id": team_id,
                "users": [uid]
            }))

        threads = [threading.Thread(target=worker, args=(uid,)) for uid in user_ids]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        members = json.loads(self.team_service.list_team_users(json.dumps({"id": team_id})))
        self.assertEqual(len(members), 10)
        found_ids = {m["id"] for m in members}
        self.assertEqual(found_ids, set(user_ids))

    def test_concurrent_capacity_limit_independent_service_instances(self) -> None:
        team_id = json.loads(self.team_service.create_team(json.dumps({
            "name": "Multi Capacity Team",
            "description": "Desc",
            "admin": self.admin_id
        })))["id"]

        initial_users = []
        for i in range(40):
            uid = json.loads(self.user_service.create_user(json.dumps({
                "name": f"cap_u_{i}",
                "display_name": f"Cap {i}"
            })))["id"]
            initial_users.append(uid)

        self.team_service.add_users_to_team(json.dumps({
            "id": team_id,
            "users": initial_users
        }))

        batch1 = []
        batch2 = []
        batch3 = []
        for i in range(5):
            b1 = json.loads(self.user_service.create_user(json.dumps({
                "name": f"mb1_{i}",
                "display_name": f"MB1 {i}"
            })))["id"]
            batch1.append(b1)

            b2 = json.loads(self.user_service.create_user(json.dumps({
                "name": f"mb2_{i}",
                "display_name": f"MB2 {i}"
            })))["id"]
            batch2.append(b2)

            b3 = json.loads(self.user_service.create_user(json.dumps({
                "name": f"mb3_{i}",
                "display_name": f"MB3 {i}"
            })))["id"]
            batch3.append(b3)

        barrier = threading.Barrier(3)
        success_batches = 0
        capacity_failures = 0
        lock = threading.Lock()

        def worker(batch: list[str]) -> None:
            nonlocal success_batches, capacity_failures
            independent_service = TeamServiceImpl(FileStorageManager(db_dir=self.temp_dir.name))
            barrier.wait()
            try:
                independent_service.add_users_to_team(json.dumps({
                    "id": team_id,
                    "users": batch
                }))
                with lock:
                    success_batches += 1
            except ValidationException:
                with lock:
                    capacity_failures += 1

        threads = [
            threading.Thread(target=worker, args=(batch1,)),
            threading.Thread(target=worker, args=(batch2,)),
            threading.Thread(target=worker, args=(batch3,)),
        ]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        self.assertEqual(success_batches, 2)
        self.assertEqual(capacity_failures, 1)

        members = json.loads(self.team_service.list_team_users(json.dumps({"id": team_id})))
        self.assertEqual(len(members), 50)

