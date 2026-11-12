import json
import tempfile
from unittest import TestCase
from planner_api.services.user_service import UserServiceImpl
from planner_api.storage.file_storage import FileStorageManager
from planner_api.utils.exceptions import (
    DuplicateResourceException,
    ResourceNotFoundException,
    ValidationException,
)

class TestUserService(TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.storage = FileStorageManager(db_dir=self.temp_dir.name)
        self.service = UserServiceImpl(storage=self.storage)

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def test_create_user_success(self) -> None:
        payload = json.dumps({"name": "john_doe", "display_name": "John Doe"})
        response_str = self.service.create_user(payload)
        response = json.loads(response_str)

        self.assertIn("id", response)
        self.assertTrue(isinstance(response["id"], str))
        self.assertTrue(len(response["id"]) > 0)

        persisted = self.storage.get_by_id("users", response["id"])
        self.assertIsNotNone(persisted)
        self.assertEqual(persisted["name"], "john_doe")
        self.assertEqual(persisted["display_name"], "John Doe")
        self.assertIn("creation_time", persisted)

    def test_create_user_does_not_persist_undocumented_description(self) -> None:
        payload = json.dumps({
            "name": "sam_user",
            "display_name": "Sam Display",
            "description": "Custom Description"
        })
        res = json.loads(self.service.create_user(payload))
        user_id = res["id"]

        persisted = self.storage.get_by_id("users", user_id)
        self.assertNotIn("description", persisted)
        self.assertEqual(persisted["display_name"], "Sam Display")

        desc = json.loads(self.service.describe_user(json.dumps({"id": user_id})))
        self.assertEqual(desc["description"], "Sam Display")

    def test_create_user_missing_required_fields(self) -> None:
        with self.assertRaises(ValidationException):
            self.service.create_user(json.dumps({"name": "alice"}))

        with self.assertRaises(ValidationException):
            self.service.create_user(json.dumps({"display_name": "Alice"}))

        with self.assertRaises(ValidationException):
            self.service.create_user(json.dumps({}))

    def test_create_user_invalid_json_input(self) -> None:
        with self.assertRaises(ValidationException):
            self.service.create_user("{invalid json")

        with self.assertRaises(ValidationException):
            self.service.create_user("")

        with self.assertRaises(ValidationException):
            self.service.create_user("   ")

    def test_create_user_blank_name_and_display_name(self) -> None:
        with self.assertRaises(ValidationException):
            self.service.create_user(json.dumps({"name": "   ", "display_name": "Valid"}))

        with self.assertRaises(ValidationException):
            self.service.create_user(json.dumps({"name": "valid", "display_name": "   "}))

    def test_create_user_max_length_validation(self) -> None:
        valid_name = "a" * 64
        valid_display = "b" * 64
        res = self.service.create_user(json.dumps({"name": valid_name, "display_name": valid_display}))
        self.assertIn("id", json.loads(res))

        too_long_name = "a" * 65
        with self.assertRaises(ValidationException):
            self.service.create_user(json.dumps({"name": too_long_name, "display_name": "Valid"}))

        too_long_display = "b" * 65
        with self.assertRaises(ValidationException):
            self.service.create_user(json.dumps({"name": "another_valid", "display_name": too_long_display}))

    def test_create_user_duplicate_username_rejection(self) -> None:
        payload = json.dumps({"name": "unique_user", "display_name": "First User"})
        self.service.create_user(payload)

        duplicate_payload = json.dumps({"name": "unique_user", "display_name": "Second User"})
        with self.assertRaises(DuplicateResourceException):
            self.service.create_user(duplicate_payload)

    def test_list_users_success(self) -> None:
        self.service.create_user(json.dumps({"name": "user_one", "display_name": "User One"}))
        self.service.create_user(json.dumps({"name": "user_two", "display_name": "User Two"}))

        listing_str = self.service.list_users()
        users = json.loads(listing_str)

        self.assertEqual(len(users), 2)
        names = {u["name"] for u in users}
        self.assertEqual(names, {"user_one", "user_two"})
        for u in users:
            self.assertIn("name", u)
            self.assertIn("display_name", u)
            self.assertIn("creation_time", u)

    def test_list_users_empty(self) -> None:
        listing_str = self.service.list_users()
        users = json.loads(listing_str)
        self.assertEqual(users, [])

    def test_describe_user_success(self) -> None:
        create_res = json.loads(
            self.service.create_user(json.dumps({"name": "bob", "display_name": "Bob Builder"}))
        )
        user_id = create_res["id"]

        desc_str = self.service.describe_user(json.dumps({"id": user_id}))
        desc = json.loads(desc_str)

        self.assertEqual(desc["name"], "bob")
        self.assertEqual(desc["description"], "Bob Builder")
        self.assertIn("creation_time", desc)

    def test_describe_user_nonexistent_id(self) -> None:
        with self.assertRaises(ResourceNotFoundException):
            self.service.describe_user(json.dumps({"id": "non-existent-user-id"}))

    def test_describe_user_missing_id(self) -> None:
        with self.assertRaises(ValidationException):
            self.service.describe_user(json.dumps({}))

    def test_update_user_display_name_success(self) -> None:
        create_res = json.loads(
            self.service.create_user(json.dumps({"name": "charlie", "display_name": "Charlie Original"}))
        )
        user_id = create_res["id"]

        update_payload = json.dumps({
            "id": user_id,
            "user": {
                "name": "charlie",
                "display_name": "Charlie Updated"
            }
        })
        res_str = self.service.update_user(update_payload)
        res = json.loads(res_str)
        self.assertEqual(res.get("status"), "SUCCESS")
        self.assertEqual(res.get("id"), user_id)

        desc = json.loads(self.service.describe_user(json.dumps({"id": user_id})))
        self.assertEqual(desc["name"], "charlie")
        self.assertEqual(desc["description"], "Charlie Updated")

    def test_update_user_display_name_up_to_128_chars(self) -> None:
        create_res = json.loads(
            self.service.create_user(json.dumps({"name": "dave", "display_name": "Dave"}))
        )
        user_id = create_res["id"]

        long_display_name = "x" * 128
        self.service.update_user(json.dumps({
            "id": user_id,
            "user": {"name": "dave", "display_name": long_display_name}
        }))

        desc = json.loads(self.service.describe_user(json.dumps({"id": user_id})))
        self.assertEqual(desc["description"], long_display_name)

        too_long_display = "x" * 129
        with self.assertRaises(ValidationException):
            self.service.update_user(json.dumps({
                "id": user_id,
                "user": {"name": "dave", "display_name": too_long_display}
            }))

    def test_update_user_immutable_username_attempt(self) -> None:
        create_res = json.loads(
            self.service.create_user(json.dumps({"name": "eve", "display_name": "Eve"}))
        )
        user_id = create_res["id"]

        update_payload = json.dumps({
            "id": user_id,
            "user": {
                "name": "eve_modified",
                "display_name": "Eve Updated"
            }
        })
        with self.assertRaises(ValidationException):
            self.service.update_user(update_payload)

    def test_update_user_nonexistent_id(self) -> None:
        with self.assertRaises(ResourceNotFoundException):
            self.service.update_user(json.dumps({
                "id": "missing-id",
                "user": {"name": "some_name", "display_name": "Some Name"}
            }))

    def test_get_user_teams_administered_and_member(self) -> None:
        create_res = json.loads(
            self.service.create_user(json.dumps({"name": "frank", "display_name": "Frank"}))
        )
        user_id = create_res["id"]

        self.storage.add_record("teams", {
            "id": "team_1",
            "name": "Alpha Team",
            "description": "Alpha team description",
            "creation_time": "2026-01-01T00:00:00",
            "admin": user_id,
            "users": []
        })

        self.storage.add_record("teams", {
            "id": "team_2",
            "name": "Beta Team",
            "description": "Beta team description",
            "creation_time": "2026-01-02T00:00:00",
            "admin": "someone_else",
            "users": [user_id, "other_user"]
        })

        self.storage.add_record("teams", {
            "id": "team_3",
            "name": "Gamma Team",
            "description": "Gamma team description",
            "creation_time": "2026-01-03T00:00:00",
            "admin": "someone_else",
            "users": ["other_user"]
        })

        teams_res_str = self.service.get_user_teams(json.dumps({"id": user_id}))
        user_teams = json.loads(teams_res_str)

        self.assertEqual(len(user_teams), 2)
        team_names = {t["name"] for t in user_teams}
        self.assertEqual(team_names, {"Alpha Team", "Beta Team"})

        for t in user_teams:
            self.assertIn("name", t)
            self.assertIn("description", t)
            self.assertIn("creation_time", t)

    def test_get_user_teams_nonexistent_user(self) -> None:
        with self.assertRaises(ResourceNotFoundException):
            self.service.get_user_teams(json.dumps({"id": "missing-user-id"}))

    def test_persistence_across_service_instances(self) -> None:
        res = json.loads(self.service.create_user(json.dumps({"name": "grace", "display_name": "Grace"})))
        user_id = res["id"]

        new_service_instance = UserServiceImpl(storage=self.storage)
        desc = json.loads(new_service_instance.describe_user(json.dumps({"id": user_id})))
        self.assertEqual(desc["name"], "grace")
        self.assertEqual(desc["description"], "Grace")

