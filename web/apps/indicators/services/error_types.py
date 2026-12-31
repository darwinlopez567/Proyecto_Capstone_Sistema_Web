# Nombre corto de cada tipo de error. El motivo guardado trae el valor de la celda y no sirve para contar.

from collections import Counter

from apps.rules.models import Rule

LABELS = {
    "obligatorio": "Dato obligatorio vacío",
    "tipo_dato": "Tipo de dato incorrecto",
    "rango": "Valor fuera del rango",
    "formato": "Formato incorrecto",
    "lista_permitida": "Valor fuera de la lista",
    "valor_cumplimiento": "C/NC no válido",
    "sin_caracteres_raros": "Espacios invisibles",
    "sin_duplicados": "Registro duplicado",
    "condicional": "No cumple una condición",
    "comparacion": "Columnas que no coinciden",
    "cumplimiento_completo": "Resultado o C/NC incompleto",
    "coherencia_dictamen": "Dictamen final incorrecto",
    "sin_errores_formula": "Error de fórmula",
    "fecha": "Fecha no válida",
}
# Las reglas propias del sistema no tienen número de regla: se reconocen por su mensaje.
SYSTEM_REASONS = (
    ("error de fórmula", "sin_errores_formula"),
    ("no es una fecha válida", "fecha"),
    ("está vacía", "obligatorio"),
    ("no es un cumplimiento válido", "valor_cumplimiento"),
)


class ErrorTypes:
    def group(self, problems: Counter) -> Counter:
        """Pasa de contar por regla y motivo a contar por tipo de error."""
        types = dict(Rule.objects.values_list("pk", "rule_type")) if problems else {}
        counter = Counter()
        for (rule_id, reason), total in problems.items():
            code = types.get(rule_id) or next((code for text, code in SYSTEM_REASONS if text in reason), "")
            counter[LABELS.get(code, "Otro error")] += total
        return counter
