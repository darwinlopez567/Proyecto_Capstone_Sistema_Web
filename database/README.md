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

## Relación con el modelo de julio (`InfoCalidad`)

| Modelo de julio | Base nueva |
|---|---|
| `Dim_Negocio`, `Dim_Planta`, `Dim_Linea`, `Dim_Clase_Muestra`, `Dim_TipoGranja` | Catálogos en `config` (se editan desde la interfaz) y dimensiones en `depurado` |
| `Dim_Fecha` (2015-2060) | `depurado.dim_fecha` |
| Una tabla ancha por categoría (`Antibioticos`, `Micotoxinas`...) con una columna por análisis | `crudo.fila` (la fila tal como llegó) + `depurado.hecho_resultado` en formato largo. Las columnas de cada categoría ahora son **configuración** (`config.estructura_columna` y `config.analisis`) |
| `Indices_Calidad`, `Indices_Costos` | Categorías de tipo `INDICADOR` y `depurado.hecho_indicador` |
| `Logs_Ejecucion_ETL` | `crudo.carga` (estado, filas válidas y rechazadas, fechas de proceso) |

Así, una categoría, columna o análisis nuevo se agrega sin cambiar la base de datos ni el código (RNF-07).

## Datos iniciales

- Catálogos del modelo de julio: 4 negocios, 26 plantas, 22 líneas, 16 clases de muestra y 2 tipos de granja.
- 8 categorías: 6 de cumplimiento y 2 de indicadores, sin estructura: cada estructura se crea desde el Excel de la categoría en el módulo de Estructuras.
- **De prueba**: plantas que entregan cada categoría.
- Meta única del 100 %, parámetros del sistema y calendario 2015-2060.

## Cálculo del cumplimiento

En `depurado.hecho_resultado`, `cumplimiento_valor` vale 1 (C), 0 (NC) o NULL (N/A):

```sql
SELECT SUM(cumplimiento_valor) * 100.0 / COUNT(cumplimiento_valor) AS porcentaje
FROM depurado.hecho_resultado
WHERE vigente = 1;
```

`COUNT(columna)` no cuenta los NULL, así que los N/A no afectan el porcentaje.

`CalidadPronaca_completo.sql` reúne todos los scripts de `schema/` y `seeds/` en un solo archivo para ejecutarlo en SQL Server Management Studio.
