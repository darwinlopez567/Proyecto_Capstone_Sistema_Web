# Base de datos (SQL Server)

Base `CalidadPronaca` con 4 esquemas:

| Esquema | Contenido |
|---|---|
| `crudo` | Archivos originales y de errores, cargas, filas tal como llegaron (JSON) y errores de validación. |
| `config` | Negocios, plantas, líneas, categorías, productos, estructuras y reglas versionadas, tabla de límites, meta del 100 % y parámetros. |
| `depurado` | Modelo estrella con los datos válidos en formato largo (`hecho_resultado` + dimensiones). Lo leen los gráficos y Power BI. |
| `auditoria` | Bitácora de acciones. Un trigger impide modificarla o borrarla. |

## Cómo se ejecuta

Los scripts son **idempotentes**: se pueden correr varias veces sin duplicar datos.

```bash
DB_HOST=localhost DB_USER=sa DB_PASSWORD='<tu contraseña>' ./init.sh
```

Orden: primero `schema/` (01 a 09) y después `seeds/` (01 a 05).
Con Docker Compose se ejecuta solo al levantar los servicios.

Desde SQL Server Management Studio también se pueden abrir y ejecutar en el mismo orden.

## Datos iniciales

Todos los datos de `seeds/` son **de prueba**: 6 plantas, 6 categorías, la estructura de Micotoxinas,
límites de referencia, la meta única del 100 % y el calendario 2019-2030.

## Cálculo del cumplimiento

En `depurado.hecho_resultado`, `cumplimiento_valor` vale 1 (C), 0 (NC) o NULL (N/A):

```sql
SELECT SUM(cumplimiento_valor) * 100.0 / COUNT(cumplimiento_valor) AS porcentaje
FROM depurado.hecho_resultado
WHERE vigente = 1;
```

`COUNT(columna)` no cuenta los NULL, así que los N/A no afectan el porcentaje.
