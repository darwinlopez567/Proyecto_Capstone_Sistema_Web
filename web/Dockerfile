# Imagen del sistema web (Django) y del servicio de tareas programadas.
FROM python:3.12-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app

COPY docker/install-odbc.sh /tmp/install-odbc.sh
RUN sh /tmp/install-odbc.sh

COPY web/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY web/ .
RUN DJANGO_SETTINGS_MODULE=config.settings.test python manage.py collectstatic --noinput

RUN useradd --create-home appuser
USER appuser

EXPOSE 8000
CMD ["gunicorn", "config.wsgi:application", "--bind", "0.0.0.0:8000", "--workers", "3", "--threads", "4", "--timeout", "120"]
