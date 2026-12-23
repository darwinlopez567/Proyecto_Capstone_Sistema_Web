# Sincroniza las dimensiones de depurado con los catálogos de config.

from sqlalchemy import text
from sqlalchemy.engine import Connection

SYNC = [
    ("depurado.dim_negocio", "config.negocio", "negocio_id", "nombre"),
    ("depurado.dim_planta", "config.planta", "planta_id", "nombre"),
    ("depurado.dim_linea", "config.linea", "linea_id", "nombre"),
    ("depurado.dim_clase_muestra", "config.clase_muestra", "clase_muestra_id", "nombre"),
    ("depurado.dim_categoria", "config.categoria", "categoria_id", "nombre"),
]


def sync_dimensions(db: Connection) -> None:
    for target, source, key, column in SYNC:
        db.execute(
            text(f"""
            MERGE {target} AS d USING {source} AS o ON d.{key} = o.{key}
            WHEN MATCHED AND d.{column} <> o.{column} THEN UPDATE SET {column} = o.{column}
            WHEN NOT MATCHED THEN INSERT ({key}, {column}) VALUES (o.{key}, o.{column});""")
        )
    db.execute(
        text("""
        MERGE depurado.dim_analisis AS d
        USING (
            SELECT a.* FROM config.analisis a JOIN config.categoria c ON c.categoria_id = a.categoria_id
            WHERE c.tipo = 'CUMPLIMIENTO'
        ) AS o ON d.analisis_id = o.analisis_id
        WHEN MATCHED THEN UPDATE SET nombre = o.nombre, unidad = o.unidad
        WHEN NOT MATCHED THEN INSERT (analisis_id, categoria_id, nombre, unidad)
            VALUES (o.analisis_id, o.categoria_id, o.nombre, o.unidad);""")
    )


def index_ids(db: Connection, category_id: int, columns: list[str]) -> dict[str, int]:
    """Índice de cada columna de la categoría; los nuevos se registran en config y en depurado."""
    known = _known_indexes(db, category_id)
    names = _analysis_names(db, category_id)
    for column in columns:
        if column.casefold() in known:
            continue
        name = column[:100]
        if name.casefold() in names:
            name = f"{column[:88]} {len(names) + 1}"
        names.add(name.casefold())
        db.execute(
            text("""
            INSERT INTO config.analisis (categoria_id, nombre, columna_resultado)
            VALUES (:category, :name, :column)"""),
            {"category": category_id, "name": name, "column": column},
        )
    db.execute(
        text("""
        MERGE depurado.dim_indicador AS d
        USING (SELECT * FROM config.analisis WHERE categoria_id = :category) AS o
            ON d.indicador_id = o.analisis_id
        WHEN MATCHED THEN UPDATE SET nombre = o.nombre, unidad = o.unidad
        WHEN NOT MATCHED THEN INSERT (indicador_id, categoria_id, nombre, unidad)
            VALUES (o.analisis_id, o.categoria_id, o.nombre, o.unidad);"""),
        {"category": category_id},
    )
    known = _known_indexes(db, category_id)
    return {column: known[column.casefold()] for column in columns}


def _known_indexes(db: Connection, category_id: int) -> dict[str, int]:
    rows = db.execute(
        text("""
        SELECT columna_resultado, analisis_id FROM config.analisis
        WHERE categoria_id = :id AND columna_resultado IS NOT NULL ORDER BY analisis_id DESC"""),
        {"id": category_id},
    )
    return {column.casefold(): ident for column, ident in rows}


def _analysis_names(db: Connection, category_id: int) -> set[str]:
    rows = db.execute(
        text("SELECT nombre FROM config.analisis WHERE categoria_id = :id"), {"id": category_id}
    )
    return {name.casefold() for name in rows.scalars()}


def name_lookup(db: Connection, table: str, key: str) -> dict[str, int]:
    """Nombre en minúsculas → id, para convertir los textos del Excel en ids."""
    rows = db.execute(text(f"SELECT nombre, {key} FROM {table}"))
    return {name.casefold(): ident for name, ident in rows}


def product_id(db: Connection, cache: dict, code: str | None, description: str | None) -> int | None:
    """Busca el producto por código SAP; si no existe lo registra en config y en depurado."""
    if not code:
        return None
    code = code[:30]
    if code not in cache:
        found = db.execute(
            text("SELECT producto_id FROM config.producto WHERE codigo_sap = :c"), {"c": code}
        ).scalar_one_or_none()
        if found is None:
            found = db.execute(
                text("""
                INSERT INTO config.producto (codigo_sap, descripcion) OUTPUT INSERTED.producto_id
                VALUES (:c, :d)"""),
                {"c": code, "d": (description or code)[:200]},
            ).scalar_one()
            db.execute(
                text("""INSERT INTO depurado.dim_producto (producto_id, codigo_sap, descripcion)
                SELECT producto_id, codigo_sap, descripcion FROM config.producto WHERE producto_id = :id"""),
                {"id": found},
            )
        cache[code] = found
    return cache[code]
