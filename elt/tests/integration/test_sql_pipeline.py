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
from app.services.reprocessor import Reprocessor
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


def create_load(engine, category: int, content: bytes, period=("2024-05-01", "2024-05-07")) -> int:
    with SqlUnitOfWork(engine) as uow:
        file_id = uow.files.save("Micotoxinas_prueba.xlsx", content, "application/vnd.ms-excel")
        db = uow._connection
        plant = db.execute(
            text("SELECT planta_id FROM config.planta WHERE nombre = N'ABA Puembo'")
        ).scalar_one()
        return db.execute(
            text("""
            INSERT INTO crudo.carga
                (planta_id, categoria_id, periodo_inicio, periodo_fin, usuario_id, archivo_original_id,
                 vigente)
            OUTPUT INSERTED.carga_id VALUES (:p, :c, :start, :end, 1, :f, 0)"""),
            {"p": plant, "c": category, "f": file_id, "start": period[0], "end": period[1]},
        ).scalar_one()


def run(engine, load_id: int) -> None:
    """Ejecuta la carga como lo hace el servicio: la toma por su archivo y la procesa."""
    with engine.connect() as db:
        file_id = db.execute(
            text("SELECT archivo_original_id FROM crudo.carga WHERE carga_id = :id"), {"id": load_id}
        ).scalar_one()
    processor = LoadProcessor(lambda: SqlUnitOfWork(engine), ExcelReader(), ValidationEngine(registry))
    processor.process(processor.claim(file_id))


def state(engine, load_id: int) -> tuple:
    with engine.connect() as db:
        row = db.execute(
            text("""
            SELECT estado, vigente, total_filas, filas_validas, avance, reemplaza_carga_id
            FROM crudo.carga WHERE carga_id = :id"""),
            {"id": load_id},
        ).one()
    return tuple(row)


def current_facts(engine, load_id: int) -> list[tuple]:
    with engine.connect() as db:
        rows = db.execute(
            text("""
            SELECT cumplimiento, cumplimiento_valor FROM depurado.hecho_resultado
            WHERE carga_id = :id AND vigente = 1 ORDER BY analisis_id"""),
            {"id": load_id},
        ).all()
    return [tuple(row) for row in rows]


def test_procesa_una_carga_real_y_la_siguiente_la_reemplaza(engine):
    category, content = micotoxinas_file(engine)
    first = create_load(engine, category, content)
    run(engine, first)
    assert state(engine, first) == ("CON_ERRORES", True, 2, 1, 100, None)
    assert current_facts(engine, first) == [("C", 1), ("NC", 0)]
    with engine.connect() as db:
        raw = db.execute(
            text("SELECT COUNT(*), SUM(CAST(es_valida AS INT)) FROM crudo.fila WHERE carga_id = :id"),
            {"id": first},
        ).one()
    assert tuple(raw) == (2, 1)

    second = create_load(engine, category, content)
    run(engine, second)
    assert state(engine, second) == ("CON_ERRORES", True, 2, 1, 100, first)
    assert state(engine, first)[1] is False
    assert current_facts(engine, first) == []
    assert current_facts(engine, second) == [("C", 1), ("NC", 0)]


def test_un_rango_corto_reemplaza_solo_sus_fechas(engine):
    category, content = micotoxinas_file(engine)
    sheet = ExcelReader().read(content)
    headers = [c for c in sheet.columns if c != "__fila__"]
    values = list(sheet[headers].iloc[0])
    day = headers.index("F. INGRESO muestreo / solicitud")
    rows = [values[:day] + [text_day] + values[day + 1 :] for text_day in ("10/06/2024", "20/06/2024")]
    month = create_load(engine, category, excel_bytes(rows, headers), ("2024-06-01", "2024-06-30"))
    run(engine, month)
    week = create_load(engine, category, excel_bytes(rows, headers), ("2024-06-17", "2024-06-23"))
    run(engine, week)

    assert state(engine, month)[1] is True and state(engine, week)[1] is True
    assert len(current_facts(engine, month)) == 2 and len(current_facts(engine, week)) == 2
    with engine.begin() as db:
        # La prueba de las vistas espera solo la fila de mayo.
        db.execute(
            text("UPDATE crudo.carga SET vigente = 0 WHERE carga_id IN (:a, :b)"), {"a": month, "b": week}
        )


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


def create_rules(engine, category: int, maximum: int) -> int:
    """Versión de reglas vigente con un solo rango para la aflatoxina."""
    with engine.begin() as db:
        params = {"c": category, "p": f'{{"maximo": {maximum}}}'}
        db.execute(text("UPDATE config.regla_version SET vigente = 0 WHERE categoria_id = :c"), params)
        version = db.execute(
            text("""
            INSERT INTO config.regla_version (categoria_id, version, vigente, publicada_en)
            OUTPUT INSERTED.regla_version_id
            SELECT :c, ISNULL(MAX(version), 0) + 1, 1, SYSDATETIME() FROM config.regla_version
            WHERE categoria_id = :c"""),
            params,
        ).scalar_one()
        db.execute(
            text("""
            INSERT INTO config.regla (regla_version_id, tipo, columnas, parametros, severidad, mensaje)
            VALUES (:v, 'rango', N'["AFLATOXINA (ppb)"]', :p, 'ERROR', '')"""),
            params | {"v": version},
        )
    return version


def reprocess(engine, category: int, version: int) -> tuple:
    """Compara y aplica; devuelve lo comparado de cada carga y el estado final."""
    with engine.begin() as db:
        ident = db.execute(
            text("""
            INSERT INTO crudo.reproceso (categoria_id, regla_version_id, usuario_id)
            OUTPUT INSERTED.reproceso_id VALUES (:c, :v, 1)"""),
            {"c": category, "v": version},
        ).scalar_one()
    service = Reprocessor(lambda: SqlUnitOfWork(engine), ValidationEngine(registry))
    service.compare(service.claim_comparison(ident))
    service.apply(service.claim_application(ident))
    with engine.connect() as db:
        rows = db.execute(
            text("""
            SELECT carga_id, validas_antes, validas_despues, recuperadas, rechazadas_nuevas
            FROM crudo.reproceso_carga WHERE reproceso_id = :id"""),
            {"id": ident},
        ).all()
        status = db.execute(
            text("SELECT estado FROM crudo.reproceso WHERE reproceso_id = :id"), {"id": ident}
        ).scalar_one()
    return {row[0]: tuple(row[1:]) for row in rows}, status


def test_reprocesa_los_datos_guardados_con_otra_version_de_reglas(engine):
    category, content = micotoxinas_file(engine)
    sheet = ExcelReader().read(content)
    headers = [c for c in sheet.columns if c != "__fila__"]
    values = dict(zip(headers, sheet[headers].iloc[0], strict=True))
    day = "F. INGRESO muestreo / solicitud"
    rows = [list((values | {day: "10/07/2024", "AFLATOXINA (ppb)": n}).values()) for n in (4, 7, 30)]
    strict = create_rules(engine, category, 5)
    load = create_load(engine, category, excel_bytes(rows, headers), ("2024-07-01", "2024-07-31"))
    run(engine, load)
    assert state(engine, load)[:4] == ("CON_ERRORES", True, 3, 1)

    wide = create_rules(engine, category, 10)
    results, status = reprocess(engine, category, wide)
    assert status == "APLICADO" and results[load] == (1, 2, 1, 0)
    assert state(engine, load)[:4] == ("CON_ERRORES", True, 3, 2)
    assert len(current_facts(engine, load)) == 4

    # Volver a la versión anterior deja los datos como estaban.
    results, status = reprocess(engine, category, strict)
    assert status == "APLICADO" and results[load] == (2, 1, 0, 1)
    assert state(engine, load)[:4] == ("CON_ERRORES", True, 3, 1)
    assert len(current_facts(engine, load)) == 2

    # Una carga nueva retira también las filas rechazadas, para que no vuelvan en otro reproceso.
    week = create_load(engine, category, excel_bytes(rows[1:2], headers), ("2024-07-08", "2024-07-14"))
    with engine.begin() as db:
        db.execute(
            text("UPDATE config.regla_version SET vigente = 0 WHERE categoria_id = :c"), {"c": category}
        )
    run(engine, week)
    assert state(engine, load)[1] is False
    results, _ = reprocess(engine, category, wide)
    assert load not in results and results[week] == (1, 1, 0, 0)
    with engine.begin() as db:
        # La prueba de las vistas espera solo la fila de mayo.
        db.execute(text("UPDATE crudo.carga SET vigente = 0 WHERE carga_id = :id"), {"id": week})


def create_index_structure(engine) -> int:
    columns = [
        ("Fecha", "FECHA", "FECHA_MUESTREO"),
        ("Mes", "NUMERO", None),
        ("Negocio", "TEXTO", "NEGOCIO"),
        ("Planta", "TEXTO", "PLANTA"),
        ("Linea", "TEXTO", "LINEA"),
        ("ICC", "NUMERO", None),
    ]
    with engine.begin() as db:
        category = db.execute(
            text("SELECT categoria_id FROM config.categoria WHERE nombre = N'Índices de costos'")
        ).scalar_one()
        version = db.execute(
            text("""
            INSERT INTO config.estructura_version (categoria_id, version, vigente, publicada_en)
            OUTPUT INSERTED.estructura_version_id VALUES (:c, 1, 1, SYSDATETIME())"""),
            {"c": category},
        ).scalar_one()
        for order, (name, data_type, role) in enumerate(columns, start=1):
            db.execute(
                text("""
                INSERT INTO config.estructura_columna
                    (estructura_version_id, nombre, orden, tipo_dato, obligatoria, rol)
                VALUES (:v, :n, :o, :t, 0, :rol)"""),
                {"v": version, "n": name, "o": order, "t": data_type, "rol": role},
            )
    return category


def test_guarda_los_indices_y_la_carga_siguiente_los_reemplaza(engine):
    category = create_index_structure(engine)
    headers = ["Fecha", "Mes", "Negocio", "Planta", "Linea", "ICC"]
    period = ("2024-05-01", "2024-05-31")
    loads = []
    for value in (0.9, "0,95"):
        content = excel_bytes(
            [["31/05/2024", 5, "Consumo Ecuador", "ABA Puembo", "Mascotas", value]], headers
        )
        loads.append(create_load(engine, category, content, period))
        run(engine, loads[-1])
    assert [state(engine, load)[:2] for load in loads] == [("VALIDADA", False), ("VALIDADA", True)]
    with engine.connect() as db:
        rows = db.execute(
            text("""
            SELECT h.carga_id, h.vigente, d.nombre, h.valor, h.linea_id FROM depurado.hecho_indicador h
            JOIN depurado.dim_indicador d ON d.indicador_id = h.indicador_id
            WHERE d.categoria_id = :c ORDER BY h.carga_id"""),
            {"c": category},
        ).all()
    assert [(r[0], r[1], r[2], float(r[3])) for r in rows] == [
        (loads[0], False, "ICC", 0.9),
        (loads[1], True, "ICC", 0.95),
    ]
    assert rows[0][4] is not None
