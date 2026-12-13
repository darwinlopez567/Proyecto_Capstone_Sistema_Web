# Imagen del servicio ELT (FastAPI + pandas).
FROM python:3.12-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app

COPY docker/install-odbc.sh /tmp/install-odbc.sh
RUN sh /tmp/install-odbc.sh

COPY elt/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY elt/ .

RUN useradd --create-home appuser
USER appuser

EXPOSE 8001
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8001"]
