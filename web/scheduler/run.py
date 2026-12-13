"""Arranca el servicio de tareas programadas: python -m scheduler.run"""
import logging
import os

import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.dev")
django.setup()
logging.basicConfig(level=logging.INFO)
from scheduler.factory import build_scheduler  # noqa: E402

build_scheduler().start()
