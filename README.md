# Sistema de Calidad PRONACA

Sistema web configurable para la gestión, validación y monitoreo de datos e indicadores del área de Calidad de PRONACA mediante procesos ELT.

Proyecto de titulación de Ingeniería de Software (UDLA).

## Módulos

| # | Módulo | RF | Descripción |
|---|---|---|---|
| 1 | Acceso seguro | RF-01 | Inicio de sesión con correo y contraseña, contraseña temporal, recuperación por código y bloqueo por intentos fallidos. |
| 2 | Usuarios y permisos | RF-02 | Registro de usuarios con rol, planta y categorías; permisos por módulo. |
| 3 | Estructuras | RF-03 | Columnas, tipos de dato y obligatoriedad por categoría, con versiones. |
| 4 | Reglas de validación | RF-04 | Reglas configurables sin programar, con severidad de error o advertencia. |
| 5 | Carga y procesamiento ELT | RF-05 | Carga de archivos Excel, validación en segundo plano y archivo de errores. |
| 6 | Histórico, reprocesamiento y reapertura | RF-06 | Historial de cargas, reproceso con otra versión de reglas y reapertura de periodos. |
| 7 | Monitoreo y alertas | RF-07 | Calendario de entregas, semáforo por planta y categoría, y alertas por correo. |
| 8 | Indicadores | RF-08 | Gráficos de cumplimiento (proceso, resultado e impacto) con meta del 100 % y enlace a Power BI. |
| 9 | Auditoría y trazabilidad | RF-09 | Bitácora automática de acciones y origen de los datos de cada indicador. |

## Tecnologías

Django · FastAPI + pandas · APScheduler · SQL Server · Docker

## Cómo levantar el ambiente de desarrollo

Requisitos: Docker Desktop (con al menos 2 GB de RAM para SQL Server) y Git.

```bash
cp .env.example .env          # en Windows: copy .env.example .env
docker compose up --build
```

| Servicio | Dirección |
|---|---|
| Sistema web (Django) | http://localhost:8000/ (estado: http://localhost:8000/salud/) |
| Servicio ELT (FastAPI) | http://localhost:8001/salud · documentación en http://localhost:8001/docs |
| SQL Server | `localhost,1433` (usuario `sa`, contraseña del `.env`) |

El servicio `db-init` crea la base de datos `CalidadPronaca` con los scripts de `database/` cada vez que se levanta (los scripts no duplican datos).

El primer administrador se crea con:

```bash
docker compose exec web python manage.py createsuperuser
```

## Ejecución sin Docker

Requisitos: Python 3.12, SQL Server y el ODBC Driver 18 for SQL Server.

```bash
python -m venv .venv
.venv\Scripts\activate            # en Linux o macOS: source .venv/bin/activate
pip install -r requirements.txt
```

1. Crear el archivo `.env` en la raíz a partir de `.env.example` y completar los datos de la base y del correo.
2. Ejecutar en orden los scripts de `database/schema` y `database/seeds` en SQL Server.
3. Levantar los servicios, cada uno en su propia terminal:

```bash
cd web
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver           # sistema web en http://localhost:8000/
python -m scheduler.run              # tareas programadas y envío de correos
```

```bash
cd elt
uvicorn main:app --port 8001         # servicio ELT
```

## Parámetros del sistema

Los valores que cambian según la empresa se guardan en la tabla `config.parametro` y no en el código. Por ejemplo: intentos fallidos antes del bloqueo, minutos de inactividad antes de cerrar la sesión, vigencia del código de recuperación y frecuencia de envío de correos. Si un parámetro no existe, el sistema usa un valor por defecto.

Los días de gracia para el cierre de los periodos, los días para cargar un periodo reabierto, la conservación de los Excel originales y el tamaño máximo de un Excel se cambian en la pantalla «Cierre y archivos». Si se conserva solo el último Excel de cada usuario, las tareas programadas borran los anteriores; las filas cargadas no se borran.

## Estructura del repositorio

```
web/        Sistema web Django (config, core, 9 apps, scheduler, plantillas y estilos)
elt/        Servicio ELT FastAPI + pandas
database/   Scripts SQL de esquemas y datos iniciales
docker/     Scripts compartidos de las imágenes
```

## Calidad del código

Ruff (estilo y análisis estático) y pytest (pruebas). La configuración de Ruff está en `ruff.toml`.

Todas las librerías del proyecto (web, ELT y herramientas de pruebas) están en el `requirements.txt` de la raíz, con versiones fijas:

```bash
pip install -r requirements.txt
ruff check .                 # análisis estático
ruff format .                # formato
cd elt && pytest --cov=app/domain/rules --cov-fail-under=70   # motor de reglas ≥ 70 %
cd web && pytest
```

## Integración continua

`.github/workflows/ci.yml` se ejecuta en cada push a `develop` o `main` y en cada pull request hacia ellas:

1. **Ruff**: análisis estático y formato.
2. **Pruebas** del ELT (con cobertura mínima de 70 % del motor de reglas) y del sistema web.
3. **Integración** con un SQL Server temporal: crea la base con `database/`, aplica las migraciones y procesa una carga real.
4. **Imágenes Docker** de web y ELT; al fusionar en `develop` se publican en GitHub Packages (`ghcr.io`).
