from django.urls import path
from planner_api import views

urlpatterns = [
    path("health/", views.health_check_view),
    path("users/create/", views.create_user_view),
    path("users/", views.list_users_view),
    path("users/describe/", views.describe_user_view),
    path("users/update/", views.update_user_view),
    path("users/teams/", views.get_user_teams_view),
    path("teams/create/", views.create_team_view),
    path("teams/", views.list_teams_view),
    path("teams/describe/", views.describe_team_view),
    path("teams/update/", views.update_team_view),
    path("teams/add-users/", views.add_users_to_team_view),
    path("teams/remove-users/", views.remove_users_from_team_view),
    path("teams/users/", views.list_team_users_view),
    path("boards/create/", views.create_board_view),
    path("boards/close/", views.close_board_view),
    path("boards/tasks/add/", views.add_task_view),
    path("boards/tasks/update-status/", views.update_task_status_view),
    path("boards/list/", views.list_boards_view),
    path("boards/export/", views.export_board_view),
]
