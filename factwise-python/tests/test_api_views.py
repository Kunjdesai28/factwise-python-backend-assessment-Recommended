import json
import tempfile
from pathlib import Path
from django.test import Client, SimpleTestCase
from django.test.utils import override_settings

class TestApiViews(SimpleTestCase):
    def setUp(self) -> None:
        self.db_temp_dir = tempfile.TemporaryDirectory()
        self.out_temp_dir = tempfile.TemporaryDirectory()

        self.override = override_settings(
            DB_DIR=Path(self.db_temp_dir.name),
            OUT_DIR=Path(self.out_temp_dir.name),
        )
        self.override.enable()
        self.client = Client()

    def tearDown(self) -> None:
        self.override.disable()
        self.db_temp_dir.cleanup()
        self.out_temp_dir.cleanup()

    def test_health_check(self) -> None:
        resp = self.client.get("/api/health/")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json(), {"status": "ok"})

    def test_create_user_endpoint_success(self) -> None:
        payload = json.dumps({"name": "api_user", "display_name": "API User"})
        resp = self.client.post("/api/users/create/", data=payload, content_type="application/json")
        self.assertEqual(resp.status_code, 201)
        data = resp.json()
        self.assertIn("id", data)

    def test_create_user_endpoint_method_not_allowed(self) -> None:
        resp = self.client.get("/api/users/create/")
        self.assertEqual(resp.status_code, 405)

    def test_create_user_endpoint_invalid_json(self) -> None:
        resp = self.client.post("/api/users/create/", data="{bad json", content_type="application/json")
        self.assertEqual(resp.status_code, 400)
        self.assertIn("error", resp.json())

    def test_create_user_endpoint_duplicate_conflict(self) -> None:
        payload = json.dumps({"name": "dup_user", "display_name": "Dup User"})
        resp1 = self.client.post("/api/users/create/", data=payload, content_type="application/json")
        self.assertEqual(resp1.status_code, 201)

        resp2 = self.client.post("/api/users/create/", data=payload, content_type="application/json")
        self.assertEqual(resp2.status_code, 409)

    def test_list_users_endpoint(self) -> None:
        self.client.post(
            "/api/users/create/",
            data=json.dumps({"name": "u1", "display_name": "U1"}),
            content_type="application/json"
        )
        resp = self.client.get("/api/users/")
        self.assertEqual(resp.status_code, 200)
        users = resp.json()
        self.assertEqual(len(users), 1)
        self.assertEqual(users[0]["name"], "u1")

    def test_describe_user_endpoint(self) -> None:
        create_res = self.client.post(
            "/api/users/create/",
            data=json.dumps({"name": "describe_u", "display_name": "Describe Me"}),
            content_type="application/json"
        ).json()
        user_id = create_res["id"]

        resp = self.client.post(
            "/api/users/describe/",
            data=json.dumps({"id": user_id}),
            content_type="application/json"
        )
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data["name"], "describe_u")
        self.assertEqual(data["description"], "Describe Me")

    def test_describe_user_not_found(self) -> None:
        resp = self.client.post(
            "/api/users/describe/",
            data=json.dumps({"id": "nonexistent"}),
            content_type="application/json"
        )
        self.assertEqual(resp.status_code, 404)

    def test_update_user_endpoint(self) -> None:
        create_res = self.client.post(
            "/api/users/create/",
            data=json.dumps({"name": "orig_user", "display_name": "Original"}),
            content_type="application/json"
        ).json()
        user_id = create_res["id"]

        resp = self.client.post(
            "/api/users/update/",
            data=json.dumps({"id": user_id, "user": {"name": "orig_user", "display_name": "Updated"}}),
            content_type="application/json"
        )
        self.assertEqual(resp.status_code, 200)

        desc = self.client.post(
            "/api/users/describe/",
            data=json.dumps({"id": user_id}),
            content_type="application/json"
        ).json()
        self.assertEqual(desc["description"], "Updated")

    def test_update_user_immutable_name_fails(self) -> None:
        create_res = self.client.post(
            "/api/users/create/",
            data=json.dumps({"name": "immut_user", "display_name": "Immut"}),
            content_type="application/json"
        ).json()
        user_id = create_res["id"]

        resp = self.client.post(
            "/api/users/update/",
            data=json.dumps({"id": user_id, "user": {"name": "changed_name"}}),
            content_type="application/json"
        )
        self.assertEqual(resp.status_code, 400)

    def test_team_endpoints_lifecycle(self) -> None:
        admin_res = self.client.post(
            "/api/users/create/",
            data=json.dumps({"name": "team_admin", "display_name": "Team Admin"}),
            content_type="application/json"
        ).json()
        admin_id = admin_res["id"]

        member_res = self.client.post(
            "/api/users/create/",
            data=json.dumps({"name": "team_member", "display_name": "Team Member"}),
            content_type="application/json"
        ).json()
        member_id = member_res["id"]

        create_team_resp = self.client.post(
            "/api/teams/create/",
            data=json.dumps({
                "name": "API Engineering",
                "description": "Eng Team",
                "admin": admin_id
            }),
            content_type="application/json"
        )
        self.assertEqual(create_team_resp.status_code, 201)
        team_id = create_team_resp.json()["id"]

        list_teams_resp = self.client.get("/api/teams/")
        self.assertEqual(list_teams_resp.status_code, 200)
        self.assertEqual(len(list_teams_resp.json()), 1)

        desc_team_resp = self.client.post(
            "/api/teams/describe/",
            data=json.dumps({"id": team_id}),
            content_type="application/json"
        )
        self.assertEqual(desc_team_resp.status_code, 200)
        self.assertEqual(desc_team_resp.json()["name"], "API Engineering")

        update_team_resp = self.client.post(
            "/api/teams/update/",
            data=json.dumps({
                "id": team_id,
                "team": {"description": "Updated Eng Team"}
            }),
            content_type="application/json"
        )
        self.assertEqual(update_team_resp.status_code, 200)

        add_users_resp = self.client.post(
            "/api/teams/add-users/",
            data=json.dumps({"id": team_id, "users": [member_id]}),
            content_type="application/json"
        )
        self.assertEqual(add_users_resp.status_code, 200)

        list_users_resp = self.client.post(
            "/api/teams/users/",
            data=json.dumps({"id": team_id}),
            content_type="application/json"
        )
        self.assertEqual(list_users_resp.status_code, 200)
        self.assertEqual(len(list_users_resp.json()), 1)
        self.assertEqual(list_users_resp.json()[0]["id"], member_id)

        user_teams_resp = self.client.post(
            "/api/users/teams/",
            data=json.dumps({"id": member_id}),
            content_type="application/json"
        )
        self.assertEqual(user_teams_resp.status_code, 200)
        self.assertEqual(len(user_teams_resp.json()), 1)

        remove_users_resp = self.client.post(
            "/api/teams/remove-users/",
            data=json.dumps({"id": team_id, "users": [member_id]}),
            content_type="application/json"
        )
        self.assertEqual(remove_users_resp.status_code, 200)

        user_teams_after = self.client.post(
            "/api/users/teams/",
            data=json.dumps({"id": member_id}),
            content_type="application/json"
        ).json()
        self.assertEqual(len(user_teams_after), 0)

    def test_board_and_task_endpoints_lifecycle(self) -> None:
        user_res = self.client.post(
            "/api/users/create/",
            data=json.dumps({"name": "board_lead", "display_name": "Lead"}),
            content_type="application/json"
        ).json()
        user_id = user_res["id"]

        team_res = self.client.post(
            "/api/teams/create/",
            data=json.dumps({
                "name": "Delivery Team",
                "description": "Delivery",
                "admin": user_id
            }),
            content_type="application/json"
        ).json()
        team_id = team_res["id"]

        create_board_resp = self.client.post(
            "/api/boards/create/",
            data=json.dumps({
                "name": "Q1 Release",
                "description": "Board for Q1",
                "team_id": team_id
            }),
            content_type="application/json"
        )
        self.assertEqual(create_board_resp.status_code, 201)
        board_id = create_board_resp.json()["id"]

        list_boards_resp = self.client.post(
            "/api/boards/list/",
            data=json.dumps({"id": team_id}),
            content_type="application/json"
        )
        self.assertEqual(list_boards_resp.status_code, 200)
        self.assertEqual(len(list_boards_resp.json()), 1)

        add_task_resp = self.client.post(
            "/api/boards/tasks/add/",
            data=json.dumps({
                "title": "Release Build",
                "description": "Prepare binary artifacts",
                "user_id": user_id,
                "board_id": board_id
            }),
            content_type="application/json"
        )
        self.assertEqual(add_task_resp.status_code, 201)
        task_id = add_task_resp.json()["id"]

        close_premature_resp = self.client.post(
            "/api/boards/close/",
            data=json.dumps({"id": board_id}),
            content_type="application/json"
        )
        self.assertEqual(close_premature_resp.status_code, 400)

        update_task_resp = self.client.post(
            "/api/boards/tasks/update-status/",
            data=json.dumps({"id": task_id, "status": "COMPLETE"}),
            content_type="application/json"
        )
        self.assertEqual(update_task_resp.status_code, 200)

        close_resp = self.client.post(
            "/api/boards/close/",
            data=json.dumps({"id": board_id}),
            content_type="application/json"
        )
        self.assertEqual(close_resp.status_code, 200)

        list_after_close = self.client.post(
            "/api/boards/list/",
            data=json.dumps({"id": team_id}),
            content_type="application/json"
        ).json()
        self.assertEqual(len(list_after_close), 0)

        export_resp = self.client.post(
            "/api/boards/export/",
            data=json.dumps({"id": board_id}),
            content_type="application/json"
        )
        self.assertEqual(export_resp.status_code, 200)
        self.assertIn("out_file", export_resp.json())
