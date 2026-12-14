# Arranca el servicio de tareas programadas.

import os

import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.dev")
django.setup()
from scheduler.factory import build_scheduler  # noqa: E402

build_scheduler().start()
