# Servicio ELT (FastAPI + pandas)

Procesa las cargas en segundo plano. El sistema web guarda el archivo y crea la carga
en `crudo.carga`; después llama a `POST /archivos/{id}/procesar` y este servicio responde
de inmediato (202) mientras procesa.

## Flujo de una carga

| Paso | Qué hace | Dónde |
|---|---|---|
| **E** Extraer | Lee el Excel guardado en la base, sin cambiar nada | `services/excel_reader.py` |
| **L** Cargar | Guarda cada fila tal como llegó en `crudo.fila` (JSON) | `repositories/sql/raw.py` |
| Estructura | Compara las columnas con la versión vigente; si faltan, la carga queda `NO_EJECUTADA` | `domain/structure.py` |
| Validar | Ejecuta las reglas en orden fijo: estructura → una columna → entre columnas | `domain/validation.py` |
| **T** Transformar | Gira las filas válidas a formato largo (C=1, NC=0, N/A=NULL) | `domain/transform.py` |
| Guardar | Escribe en `depurado`, guarda errores y el archivo de errores | `repositories/sql/` |

Todo el procesamiento ocurre en **una transacción**: si algo falla, se revierte completo,
la carga queda `FALLIDA` y el archivo original se conserva (RNF-05).

## Configuración externa

Nada de una categoría está en el código: columnas, análisis y reglas se leen de `config`
(`estructura_columna`, `analisis`, `regla`). Una categoría nueva se configura sin programar.

## Motor de reglas (SOLID)

- `domain/rules/base.py`: clase abstracta `Rule` con el método `validar()`.
- `domain/rules/registry.py`: registro que asocia el tipo guardado en `config.regla` con su clase.
- Cada tipo de regla es una clase nueva que se registra con `@registry.register`; agregar
  un tipo no modifica los existentes (abierto/cerrado).
- El procesador recibe interfaces (`repositories/interfaces.py`), no SQL Server directamente
  (inversión de dependencias); por eso las pruebas usan repositorios en memoria.

## Pruebas

```bash
pip install -r requirements-dev.txt
pytest                                   # pruebas unitarias
ELT_INTEGRATION=1 DB_HOST=localhost DB_PASSWORD=... pytest tests/integration
```

Documentación de la API: http://localhost:8001/docs
