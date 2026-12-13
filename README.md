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
