# Catálogo de tipos de regla que el administrador elige en el menú.

from .base import OPTIONAL, PAIR, Param, RuleType

DATA_TYPES = (("NUMERO", "Número"), ("ENTERO", "Número entero"), ("FECHA", "Fecha"), ("TEXTO", "Texto"))
# "fecha" ya no se ofrece (lo cubre Tipo de dato), pero se conserva para las reglas guardadas.
RETIRED_FORMATS = ("fecha",)
FORMATS = (
    ("fecha", "Fecha dd/mm/aaaa"),
    ("codigo_sap", "Código SAP (6 a 10 dígitos)"),
    ("lote", "Lote (letras, números, - o /)"),
    ("correo", "Correo electrónico"),
    ("patron", "Patrón propio (expresión regular)"),
)
OPERATORS = (
    ("=", "igual a"),
    ("!=", "distinto de"),
    (">", "mayor que"),
    (">=", "mayor o igual que"),
    ("<", "menor que"),
    ("<=", "menor o igual que"),
)
CONDITIONS = (
    ("no_vacio", "tiene valor"),
    ("vacio", "está vacía"),
    *OPERATORS,
    ("en_lista", "es uno de (separados por coma)"),
)
COMPARE_KINDS = (("fecha", "Fechas"), ("numero", "Números"), ("texto", "Textos"))

SINGLE = "Una columna"
CROSS = "Entre columnas"

RULE_TYPES = [
    RuleType("obligatorio", "Obligatorio", SINGLE, "La celda no puede estar vacía."),
    RuleType(
        "tipo_dato",
        "Tipo de dato",
        SINGLE,
        "El valor debe ser número, entero, fecha o texto.",
        params=(Param("tipo", "Tipo esperado", "choice", DATA_TYPES, required=True),),
    ),
    RuleType(
        "rango",
        "Rango numérico",
        SINGLE,
        "El número debe estar entre un mínimo y un máximo (puede dejar uno vacío).",
        params=(Param("minimo", "Mínimo", "number"), Param("maximo", "Máximo", "number")),
    ),
    RuleType(
        "formato",
        "Formato o patrón",
        SINGLE,
        "El valor debe tener un formato: fecha, código, lote, correo o un patrón propio.",
        params=(
            Param("formato", "Formato", "choice", FORMATS, required=True),
            Param("patron", "Patrón", help="Solo para «Patrón propio». Ejemplo: PU\\d{6}"),
            Param("ejemplo", "Ejemplo de valor correcto", help="Se muestra a la planta en la corrección."),
        ),
    ),
    RuleType(
        "lista_permitida",
        "Lista de valores permitidos",
        SINGLE,
        "Solo se aceptan los valores de la lista. Las columnas con rol Negocio, Planta, Línea o "
        "Clase de muestra se revisan con su catálogo.",
        params=(
            Param(
                "valores",
                "Valores permitidos",
                "list",
                help="Uno por línea. Solo para las columnas que no usan un catálogo.",
            ),
            Param("distinguir_mayusculas", "Distinguir mayúsculas y minúsculas", "bool"),
        ),
    ),
    RuleType(
        "valor_cumplimiento",
        "Valor de cumplimiento",
        SINGLE,
        "Solo se acepta C, NC o N/A (también «Cumple», «No cumple»).",
        selectable=False,
    ),
    RuleType(
        "sin_caracteres_raros",
        "Espacios invisibles",
        SINGLE,
        "Sin espacios al inicio, al final, dobles ni caracteres ocultos.",
    ),
    RuleType(
        "sin_duplicados",
        "Sin duplicados",
        SINGLE,
        "No puede repetirse la combinación de las columnas elegidas (por ejemplo, ID de muestra).",
    ),
    RuleType(
        "condicional",
        "Condicional (si... entonces...)",
        CROSS,
        "Si la columna A cumple una condición, la columna B debe cumplir otra.",
        columns=PAIR,
        params=(
            Param("si_condicion", "Si la columna A", "choice", CONDITIONS, required=True),
            Param("si_valor", "Valor de A"),
            Param("entonces_condicion", "Entonces la columna B", "choice", CONDITIONS, required=True),
            Param("entonces_valor", "Valor de B"),
        ),
    ),
    RuleType(
        "comparacion",
        "Comparación entre columnas",
        CROSS,
        "Compara dos columnas de la misma fila, por ejemplo fecha de análisis ≥ fecha de muestreo.",
        columns=PAIR,
        params=(
            Param("operador", "La columna A debe ser", "choice", OPERATORS, required=True),
            Param("tipo", "Comparar como", "choice", COMPARE_KINDS, required=True),
        ),
    ),
    RuleType(
        "cumplimiento_completo",
        "Resultado y C/NC completos",
        CROSS,
        "Si el análisis tiene resultado, su C/NC debe ser C o NC; si no tiene resultado, debe ser N/A "
        "o quedar vacío. Revisa todos los análisis de la estructura.",
        columns=OPTIONAL,
    ),
    RuleType(
        "coherencia_dictamen",
        "Coherencia del dictamen final",
        CROSS,
        "El dictamen debe ser NC si algún análisis de la fila es NC, y C si todos los evaluados son C.",
        columns=OPTIONAL,
        params=(
            Param(
                "columna_dictamen",
                "Columna del dictamen",
                "column",
                help="Vacío: la del rol «Dictamen final».",
            ),
        ),
    ),
]

BY_CODE = {rule_type.code: rule_type for rule_type in RULE_TYPES}


def get_type(code: str) -> RuleType | None:
    return BY_CODE.get(code)
