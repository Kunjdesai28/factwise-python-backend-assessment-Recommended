import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

SECRET_KEY = "django-insecure-factwise-project-planner-key-phase1"

DEBUG = True

ALLOWED_HOSTS = ["*"]

INSTALLED_APPS = [
    "planner_api.apps.PlannerApiConfig",
]

MIDDLEWARE = [
    "django.middleware.common.CommonMiddleware",
]

ROOT_URLCONF = "planner_project.urls"

WSGI_APPLICATION = "planner_project.wsgi.application"
ASGI_APPLICATION = "planner_project.asgi.application"

DATABASES = {}

LANGUAGE_CODE = "en-us"
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

DB_DIR = BASE_DIR / "db"
OUT_DIR = BASE_DIR / "out"

