import pytest
import requests
from django.urls import reverse

from apps.uploads.models import Load
from core.infrastructure import elt_client
from core.models import Category, FileRecord, Plant
from core.permissions import Role

pytestmark = pytest.mark.django_db

READY = {
    "puede_ejecutar": True,
    "errores": [],
    "avisos": [{"titulo": "El Excel no trae estas columnas", "detalle": "", "elementos": ["GALPON"]}],
    "filas_archivo": 40,
    "filas_a_cargar": 35,
    "filas_fuera_de_fechas": 5,
    "filas_otras_plantas": 0,
    "fecha_inicial": "2026-12-14",
    "fecha_final": "2026-12-27",
    "cargas": [
        {"carga_id": 1, "planta": "ABA Puembo", "inicio": "2026-12-14", "fin": "2026-12-20", "filas": 35},
        {"carga_id": 2, "planta": "ABA Puembo", "inicio": "2026-11-01", "fin": "2026-11-07", "filas": 0},
    ],
    "vista_previa": {
        "columnas": ["ID", "PLANTA"],
        "filas": [{"numero": 3, "revisar": True, "valores": ["M-1", "<b>ABA Puenbo</b>"]}],
    },
}
REJECTED = READY | {
    "puede_ejecutar": False,
    "errores": [{"titulo": "Falta la columna PLANTA", "detalle": "Es obligatoria.", "elementos": []}],
    "avisos": [],
    "cargas": [],
    "vista_previa": {"columnas": [], "filas": []},
}


@pytest.fixture
def owner(make_user):
    return make_user("planta@pronaca.com", Role.PLANT_USER)


@pytest.fixture
def url(owner):
    """Verificación de una carga pendiente del usuario."""
    file = FileRecord.objects.create(name="Agua.xlsx", content=b"x", size=1, sha256="0" * 64)
    Load.objects.create(
        plant_id=Plant.objects.create(name="ABA Puembo").pk,
        category_id=Category.objects.create(name="Agua").pk,
        user_id=owner.pk,
        is_historic=True,
        original_file_id=file.pk,
        status=Load.Status.PENDING,
        is_current=False,
    )
    return reverse("uploads:verification", args=[file.pk])


@pytest.fixture
def elt(monkeypatch):
    """Respuesta simulada del servicio ELT; guarda las direcciones consultadas."""

    class Elt:
        body, calls = READY, []

        def request(self, method, address, timeout):
            self.calls.append(address)
            if self.body is None:
                raise requests.ConnectionError("sin servicio")
            response = requests.Response()
            response.status_code = 200
            response.json = lambda: self.body
            return response

    fake = Elt()
    fake.calls = []
    monkeypatch.setattr(elt_client.requests, "request", fake.request)
    return fake


def test_shows_counts_warnings_and_preview(client, owner, url, elt):
    client.force_login(owner)
    html = client.get(url).text
    assert "El archivo pasó la verificación" in html and "35 de 40 filas" in html
    assert "GALPON" in html and "Sin datos" in html
    assert "14/12/2026 al 20/12/2026" in html
    assert "needs-review" in html and "&lt;b&gt;ABA Puenbo" in html
    assert elt.calls[0].endswith(f"/archivos/{Load.objects.get().original_file_id}/verificacion")


def test_rejected_file_explains_what_to_fix(client, owner, url, elt):
    elt.body = REJECTED
    client.force_login(owner)
    html = client.get(url).text
    assert "No ejecutado" in html and "Falta la columna PLANTA" in html
    assert "pasó la verificación" not in html and "Vista previa" not in html
    assert Load.objects.get().status == Load.Status.PENDING


def test_unavailable_elt_offers_to_retry(client, owner, url, elt):
    elt.body = None
    client.force_login(owner)
    response = client.get(url)
    assert response.status_code == 503
    assert "Reintentar" in response.text


def test_verification_is_private(client, make_user, url, elt):
    client.force_login(make_user("otra@pronaca.com", Role.PLANT_USER))
    assert client.get(url).status_code == 404
    assert elt.calls == []


def test_pending_page_requests_the_verification(client, owner, url):
    client.force_login(owner)
    page = client.get(url.replace("verificacion/", "")).text
    assert f'data-verification="{url}"' in page and "js/verification.js" in page
