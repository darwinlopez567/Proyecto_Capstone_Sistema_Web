# Prueba de integración con SQL Server real (los scripts de database/ ya ejecutados).
# Las estructuras no vienen en los datos iniciales: la prueba crea la de Micotoxinas.

import os

import pytest
from sqlalchemy import text

from app.config import Settings
from app.domain.rules import registry
from app.domain.validation import ValidationEngine
from app.repositories.sql import SqlUnitOfWork, create_db_engine
from app.services.excel_reader import ExcelReader
from app.services.file_checker import FileChecker
from app.services.load_processor import LoadProcessor
from tests.factories import excel_bytes

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(os.getenv("ELT_INTEGRATION") != "1", reason="requiere SQL Server"),
]


COLUMNS = [
    ("ID Micotoxinas", "TEXTO", 1, "ID_MUESTRA"),
    ("F. INGRESO muestreo / solicitud", "FECHA", 1, "FECHA_MUESTREO"),
    ("NEGOCIO", "TEXTO", 1, "NEGOCIO"),
    ("PLANTA", "TEXTO", 1, "PLANTA"),
    ("LÍNEA", "TEXTO", 1, "LINEA"),
    ("CÓDIGO LN / SAP del Item", "TEXTO", 0, "PRODUCTO_CODIGO"),
    ("DESCRIPCIÓN", "TEXTO", 0, "PRODUCTO_DESCRIPCION"),
    ("CLASE muestra", "TEXTO", 1, "CLASE_MUESTRA"),
    ("AFLATOXINA (ppb)", "NUMERO", 0, None),
    ("AFLATOXINA C/NC", "CNC", 0, None),
    ("FUMONISINA (ppm)", "NUMERO", 0, None),
    ("FUMONISINA C/NC", "CNC", 0, None),
    ("Dictamen Final C/NC", "CNC", 1, "DICTAMEN_FINAL"),
    ("Cumplimiento General Micotoxinas", "TEXTO", 1, None),
]
ANALYSES = [
    ("AFLATOXINA", "ppb", "AFLATOXINA (ppb)", "AFLATOXINA C/NC"),
    ("FUMONISINA", "ppm", "FUMONISINA (ppm)", "FUMONISINA C/NC"),
]


def create_structure(engine) -> None:
    with engine.begin() as db:
        category = db.execute(
            text("SELECT categoria_id FROM config.categoria WHERE nombre = N'Micotoxinas'")
        ).scalar_one()
        exists = db.execute(
            text("SELECT 1 FROM config.estructura_version WHERE categoria_id = :c AND vigente = 1"),
            {"c": category},
        ).first()
        if exists:
            return
        version = db.execute(
            text("""
            INSERT INTO config.estructura_version (categoria_id, version, vigente, publicada_en)
            OUTPUT INSERTED.estructura_version_id VALUES (:c, 1, 1, SYSDATETIME())"""),
            {"c": category},
        ).scalar_one()
        for order, (name, data_type, required, role) in enumerate(COLUMNS, start=1):
            db.execute(
                text("""
                INSERT INTO config.estructura_columna
                    (estructura_version_id, nombre, orden, tipo_dato, obligatoria, rol)
                VALUES (:v, :n, :o, :t, :r, :rol)"""),
                {"v": version, "n": name, "o": order, "t": data_type, "r": required, "rol": role},
            )
        for name, unit, result, compliance in ANALYSES:
            db.execute(
                text("""
                INSERT INTO config.analisis
                    (categoria_id, nombre, unidad, columna_resultado, columna_cumplimiento)
                VALUES (:c, :n, :u, :res, :cum)"""),
                {"c": category, "n": name, "u": unit, "res": result, "cum": compliance},
            )


@pytest.fixture(scope="module")
def engine():
    engine = create_db_engine(Settings())
    create_structure(engine)
    return engine


def micotoxinas_file(engine) -> tuple[int, bytes]:
    with engine.connect() as db:
        category = db.execute(
            text("SELECT categoria_id FROM config.categoria WHERE nombre = N'Micotoxinas'")
        ).scalar_one()
        headers = list(
            db.execute(
                text("""
            SELECT ec.nombre FROM config.estructura_columna ec
            JOIN config.estructura_version ev ON ev.estructura_version_id = ec.estructura_version_id
            WHERE ev.categoria_id = :c AND ev.vigente = 1 ORDER BY ec.orden"""),
                {"c": category},
            ).scalars()
        )
    values = {
        "ID Micotoxinas": "PU000001",
        "F. INGRESO muestreo / solicitud": "03/05/2024",
        "NEGOCIO": "Nutrición, genética y capacidades técnicas",
        "PLANTA": "ABA Puembo",
        "LÍNEA": "Nutrición y salud animal Ecuador",
        "CLASE muestra": "MP",
        "CÓDIGO LN / SAP del Item": "MP-0001",
        "DESCRIPCIÓN": "Maíz amarillo",
        "AFLATOXINA (ppb)": "4",
        "AFLATOXINA C/NC": "C",
        "FUMONISINA (ppm)": "7",
        "FUMONISINA C/NC": "NC",
        "Dictamen Final C/NC": "NC",
        "Cumplimiento General Micotoxinas": "50",
    }
    good = [values.get(h, "") for h in headers]
    bad = [("" if h == "PLANTA" else v) for h, v in zip(headers, good, strict=True)]
    return category, excel_bytes([good, bad], headers)


def create_load(engine, category: int, content: bytes) -> int:
    with SqlUnitOfWork(engine) as uow:
        file_id = uow.files.save("Micotoxinas_prueba.xlsx", content, "application/vnd.ms-excel")
        db = uow._connection
        plant = db.execute(
            text("SELECT planta_id FROM config.planta WHERE nombre = N'ABA Puembo'")
        ).scalar_one()
        return db.execute(
            text("""
            INSERT INTO crudo.carga
                (planta_id, categoria_id, periodo_inicio, periodo_fin, usuario_id, archivo_original_id)
            OUTPUT INSERTED.carga_id VALUES (:p, :c, '2024-05-01', '2024-05-07', 1, :f)"""),
            {"p": plant, "c": category, "f": file_id},
        ).scalar_one()


def test_procesa_una_carga_real_de_micotoxinas(engine):
    category, content = micotoxinas_file(engine)
    load_id = create_load(engine, category, content)
    processor = LoadProcessor(lambda: SqlUnitOfWork(engine), ExcelReader(), ValidationEngine(registry))

    result = processor.process(load_id)

    assert result.status == "CON_ERRORES"
    assert (result.total_rows, result.valid_rows, result.rejected_rows) == (2, 1, 1)
    with engine.connect() as db:
        facts = db.execute(
            text("""
            SELECT cumplimiento, cumplimiento_valor FROM depurado.hecho_resultado
            WHERE carga_id = :id ORDER BY analisis_id"""),
            {"id": load_id},
        ).all()
        estado = db.execute(
            text("SELECT estado FROM crudo.carga WHERE carga_id = :id"), {"id": load_id}
        ).scalar_one()
        raw = db.execute(
            text("SELECT COUNT(*) FROM crudo.fila WHERE carga_id = :id"), {"id": load_id}
        ).scalar_one()
    assert [tuple(f) for f in facts] == [("C", 1), ("NC", 0)]
    assert estado == "CON_ERRORES" and raw == 2


def test_verifica_una_carga_pendiente_sin_guardar_nada(engine):
    category, content = micotoxinas_file(engine)
    load_id = create_load(engine, category, content)
    with engine.connect() as db:
        file_id = db.execute(
            text("SELECT archivo_original_id FROM crudo.carga WHERE carga_id = :id"), {"id": load_id}
        ).scalar_one()

    result = FileChecker(lambda: SqlUnitOfWork(engine), ExcelReader()).check(file_id)

    assert result.can_run
    assert (result.total_rows, result.selected_rows) == (2, 2)
    with engine.begin() as db:
        rows = db.execute(text("SELECT COUNT(*) FROM crudo.fila WHERE carga_id = :id"), {"id": load_id})
        assert rows.scalar_one() == 0
        db.execute(text("DELETE FROM crudo.carga WHERE carga_id = :id"), {"id": load_id})
