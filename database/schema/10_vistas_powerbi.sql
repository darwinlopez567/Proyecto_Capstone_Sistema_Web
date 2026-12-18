-- Vistas con los nombres del modelo de julio (InfoCalidad) para que el tablero
-- de Power BI existente se conecte a esta base sin cambiar sus relaciones ni
-- sus medidas. Las vistas de cada categoría (Antibioticos, Micotoxinas...) las
-- genera el sistema al publicar la estructura.
USE CalidadPronaca;
GO
CREATE OR ALTER VIEW dbo.Dim_Negocio AS
SELECT negocio_id AS ID_Negocio, nombre AS Nombre_Negocio FROM config.negocio;
GO
CREATE OR ALTER VIEW dbo.Dim_Planta AS
SELECT planta_id AS ID_Planta, nombre AS Nombre_Planta FROM config.planta;
GO
CREATE OR ALTER VIEW dbo.Dim_Linea AS
SELECT linea_id AS ID_Linea, nombre AS Nombre_Linea FROM config.linea;
GO
CREATE OR ALTER VIEW dbo.Dim_Clase_Muestra AS
SELECT clase_muestra_id AS ID_ClaseMuestra, nombre AS Nombre_ClaseMuestra FROM config.clase_muestra;
GO
CREATE OR ALTER VIEW dbo.Dim_TipoGranja AS
SELECT tipo_granja_id AS ID_Tipo, nombre AS Nombre_TipoGranja FROM config.tipo_granja;
GO
CREATE OR ALTER VIEW dbo.Dim_Fecha AS
SELECT
    fecha_id AS Id_Fecha,
    fecha AS Fecha,
    CAST(anio AS INT) AS [Año],
    CAST(mes AS INT) AS Mes,
    nombre_mes AS Nombre_Mes,
    CAST(semana_anio AS INT) AS [Semana_Año],
    CAST(dia AS INT) AS Dia,
    CAST(dia_semana AS INT) AS Dia_Semana,
    CAST(fin_de_semana AS INT) AS Fin_De_Semana
FROM depurado.dim_fecha;
GO
-- Cada carga procesada equivale a una ejecución del ETL de julio.
CREATE OR ALTER VIEW dbo.Logs_Ejecucion_ETL AS
SELECT
    carga_id AS ID_Log,
    CAST(procesado_en AS DATE) AS Fecha_Ejecucion,
    CAST(creado_en AS DATETIME) AS Hora_Inicio,
    CAST(procesado_en AS DATETIME) AS Hora_Fin,
    CAST(DATEDIFF(SECOND, creado_en, procesado_en) / 60.0 AS DECIMAL(10, 2)) AS Tiempo_Total_Minutos,
    1 AS Total_Archivos_Leidos,
    ISNULL(total_filas, 0) AS Total_Datos_Procesados,
    ISNULL(filas_validas, 0) AS Total_Datos_Buenos,
    ISNULL(filas_rechazadas, 0) AS Total_Datos_Malos,
    ISNULL(filas_validas, 0) AS Total_Enviados_SQL,
    CAST(procesado_en AS DATETIME) AS Fecha_Actualizacion
FROM crudo.carga
WHERE procesado_en IS NOT NULL;
GO
