# Cliente del servicio ELT: única puerta de Django hacia el procesamiento de archivos.

import logging

import requests
from django.conf import settings

logger = logging.getLogger(__name__)
CONNECT_TIMEOUT = 5
# Un Excel de 80.000 filas tarda varios segundos en leerse.
READ_TIMEOUT = 100


class EltUnavailableError(Exception):
    """El servicio ELT no respondió o respondió con un error."""


class EltClient:
    def __init__(self, base_url: str | None = None):
        self._base_url = (base_url or settings.ELT_SERVICE_URL).rstrip("/")

    def check_file(self, file_id: int) -> dict:
        """Verificación previa del archivo de una carga pendiente."""
        return self._get(f"/archivos/{file_id}/verificacion")

    def _get(self, path: str) -> dict:
        try:
            response = requests.get(self._base_url + path, timeout=(CONNECT_TIMEOUT, READ_TIMEOUT))
            response.raise_for_status()
            return response.json()
        except requests.RequestException as error:
            logger.exception("El servicio ELT no respondió a %s", path)
            raise EltUnavailableError(path) from error
