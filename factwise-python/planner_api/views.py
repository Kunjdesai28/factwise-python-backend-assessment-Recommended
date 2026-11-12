from typing import Any, Callable
from django.http import HttpRequest, HttpResponse, JsonResponse
from django.views.decorators.csrf import csrf_exempt
from planner_api.services.project_board_service import ProjectBoardServiceImpl
from planner_api.services.team_service import TeamServiceImpl
from planner_api.services.user_service import UserServiceImpl
from planner_api.utils.exceptions import (
    DuplicateResourceException,
    InvalidOperationException,
    ResourceNotFoundException,
    StorageException,
    ValidationException,
)

def _execute_service_call(
    service_callable: Callable[..., str],
    payload: str | None = None,
    success_status: int = 200,
) -> HttpResponse:
    try:
        if payload is not None:
            result_str = service_callable(payload)
        else:
            result_str = service_callable()
        return HttpResponse(
            result_str,
            content_type="application/json",
            status=success_status,
        )
    except ValidationException as exc:
        return JsonResponse({"error": str(exc)}, status=400)
    except ResourceNotFoundException as exc:
        return JsonResponse({"error": str(exc)}, status=404)
    except DuplicateResourceException as exc:
        return JsonResponse({"error": str(exc)}, status=409)
    except InvalidOperationException as exc:
        return JsonResponse({"error": str(exc)}, status=400)
    except StorageException as exc:
        return JsonResponse({"error": str(exc)}, status=500)
    except Exception as exc:
        return JsonResponse({"error": f"Server error: {exc}"}, status=500)

def _get_payload(request: HttpRequest) -> str:
    if request.body:
        return request.body.decode("utf-8")
    return ""

def health_check_view(request: HttpRequest) -> HttpResponse:
    return JsonResponse({"status": "ok"})

@csrf_exempt
def create_user_view(request: HttpRequest) -> HttpResponse:
    if request.method != "POST":
        return JsonResponse({"error": "Method not allowed"}, status=405)
    service = UserServiceImpl()
    return _execute_service_call(service.create_user, _get_payload(request), success_status=201)

@csrf_exempt
def list_users_view(request: HttpRequest) -> HttpResponse:
    if request.method != "GET":
        return JsonResponse({"error": "Method not allowed"}, status=405)
    service = UserServiceImpl()
    return _execute_service_call(service.list_users, success_status=200)

@csrf_exempt
def describe_user_view(request: HttpRequest) -> HttpResponse:
    if request.method != "POST":
        return JsonResponse({"error": "Method not allowed"}, status=405)
    service = UserServiceImpl()
    return _execute_service_call(service.describe_user, _get_payload(request), success_status=200)

@csrf_exempt
def update_user_view(request: HttpRequest) -> HttpResponse:
    if request.method != "POST":
        return JsonResponse({"error": "Method not allowed"}, status=405)
    service = UserServiceImpl()
    return _execute_service_call(service.update_user, _get_payload(request), success_status=200)

@csrf_exempt
def get_user_teams_view(request: HttpRequest) -> HttpResponse:
    if request.method != "POST":
        return JsonResponse({"error": "Method not allowed"}, status=405)
    service = UserServiceImpl()
    return _execute_service_call(service.get_user_teams, _get_payload(request), success_status=200)

@csrf_exempt
def create_team_view(request: HttpRequest) -> HttpResponse:
    if request.method != "POST":
        return JsonResponse({"error": "Method not allowed"}, status=405)
    service = TeamServiceImpl()
    return _execute_service_call(service.create_team, _get_payload(request), success_status=201)

@csrf_exempt
def list_teams_view(request: HttpRequest) -> HttpResponse:
    if request.method != "GET":
        return JsonResponse({"error": "Method not allowed"}, status=405)
    service = TeamServiceImpl()
    return _execute_service_call(service.list_teams, success_status=200)

@csrf_exempt
def describe_team_view(request: HttpRequest) -> HttpResponse:
    if request.method != "POST":
        return JsonResponse({"error": "Method not allowed"}, status=405)
    service = TeamServiceImpl()
    return _execute_service_call(service.describe_team, _get_payload(request), success_status=200)

@csrf_exempt
def update_team_view(request: HttpRequest) -> HttpResponse:
    if request.method != "POST":
        return JsonResponse({"error": "Method not allowed"}, status=405)
    service = TeamServiceImpl()
    return _execute_service_call(service.update_team, _get_payload(request), success_status=200)

@csrf_exempt
def add_users_to_team_view(request: HttpRequest) -> HttpResponse:
    if request.method != "POST":
        return JsonResponse({"error": "Method not allowed"}, status=405)
    service = TeamServiceImpl()
    return _execute_service_call(service.add_users_to_team, _get_payload(request), success_status=200)

@csrf_exempt
def remove_users_from_team_view(request: HttpRequest) -> HttpResponse:
    if request.method != "POST":
        return JsonResponse({"error": "Method not allowed"}, status=405)
    service = TeamServiceImpl()
    return _execute_service_call(service.remove_users_from_team, _get_payload(request), success_status=200)

@csrf_exempt
def list_team_users_view(request: HttpRequest) -> HttpResponse:
    if request.method != "POST":
        return JsonResponse({"error": "Method not allowed"}, status=405)
    service = TeamServiceImpl()
    return _execute_service_call(service.list_team_users, _get_payload(request), success_status=200)

@csrf_exempt
def create_board_view(request: HttpRequest) -> HttpResponse:
    if request.method != "POST":
        return JsonResponse({"error": "Method not allowed"}, status=405)
    service = ProjectBoardServiceImpl()
    return _execute_service_call(service.create_board, _get_payload(request), success_status=201)

@csrf_exempt
def close_board_view(request: HttpRequest) -> HttpResponse:
    if request.method != "POST":
        return JsonResponse({"error": "Method not allowed"}, status=405)
    service = ProjectBoardServiceImpl()
    return _execute_service_call(service.close_board, _get_payload(request), success_status=200)

@csrf_exempt
def add_task_view(request: HttpRequest) -> HttpResponse:
    if request.method != "POST":
        return JsonResponse({"error": "Method not allowed"}, status=405)
    service = ProjectBoardServiceImpl()
    return _execute_service_call(service.add_task, _get_payload(request), success_status=201)

@csrf_exempt
def update_task_status_view(request: HttpRequest) -> HttpResponse:
    if request.method != "POST":
        return JsonResponse({"error": "Method not allowed"}, status=405)
    service = ProjectBoardServiceImpl()
    return _execute_service_call(service.update_task_status, _get_payload(request), success_status=200)

@csrf_exempt
def list_boards_view(request: HttpRequest) -> HttpResponse:
    if request.method != "POST":
        return JsonResponse({"error": "Method not allowed"}, status=405)
    service = ProjectBoardServiceImpl()
    return _execute_service_call(service.list_boards, _get_payload(request), success_status=200)

@csrf_exempt
def export_board_view(request: HttpRequest) -> HttpResponse:
    if request.method != "POST":
        return JsonResponse({"error": "Method not allowed"}, status=405)
    service = ProjectBoardServiceImpl()
    return _execute_service_call(service.export_board, _get_payload(request), success_status=200)
