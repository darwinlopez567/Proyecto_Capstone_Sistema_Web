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
        return self._request("GET", f"/archivos/{file_id}/verificacion").json()

    def process_file(self, file_id: int) -> None:
        """Pide ejecutar las cargas del archivo; el ELT responde enseguida y sigue en segundo plano."""
        self._request("POST", f"/archivos/{file_id}/procesar", accepted=(requests.codes.conflict,))

    def compare_reprocess(self, reprocess_id: int) -> None:
        """Pide comparar los datos guardados con otra versión de reglas, en segundo plano."""
        self._request("POST", f"/reprocesos/{reprocess_id}/comparar", accepted=(requests.codes.conflict,))

    def apply_reprocess(self, reprocess_id: int) -> None:
        """Pide guardar el resultado de una comparación, en segundo plano."""
        self._request("POST", f"/reprocesos/{reprocess_id}/aplicar", accepted=(requests.codes.conflict,))

    def _request(self, method: str, path: str, accepted: tuple = ()) -> requests.Response:
        url, timeout = self._base_url + path, (CONNECT_TIMEOUT, READ_TIMEOUT)
        try:
            response = requests.request(method, url, timeout=timeout)
            if response.status_code not in accepted:
                response.raise_for_status()
            return response
        except requests.RequestException as error:
            logger.exception("El servicio ELT no respondió a %s", path)
            raise EltUnavailableError(path) from error
