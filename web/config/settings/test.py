# Ambiente de pruebas: SQLite en memoria para que pytest no necesite SQL Server.

from .base import *  # noqa: F403

DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": ":memory:"}}
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
INITIAL_ADMIN_EMAIL = ""
INITIAL_ADMIN_PASSWORD = ""
