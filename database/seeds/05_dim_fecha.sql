-- =============================================================
-- Calendario de depurado.dim_fecha de 2015 a 2060 (igual que Dim_Fecha
-- del modelo de julio). Se inserta en un solo paso con una CTE recursiva.
-- =============================================================
USE CalidadPronaca;
GO
SET NOCOUNT ON;
DECLARE @inicio DATE = '2015-01-01', @fin DATE = '2060-12-31';

WITH fechas AS (
    SELECT @inicio AS fecha
    UNION ALL
    SELECT DATEADD(DAY, 1, fecha) FROM fechas WHERE fecha < @fin
)
INSERT INTO depurado.dim_fecha
    (fecha_id, fecha, anio, mes, nombre_mes, semana_anio, trimestre, dia, dia_semana, fin_de_semana)
SELECT
    CONVERT(INT, CONVERT(CHAR(8), f.fecha, 112)),
    f.fecha,
    YEAR(f.fecha),
    MONTH(f.fecha),
    CHOOSE(MONTH(f.fecha), N'Enero', N'Febrero', N'Marzo', N'Abril', N'Mayo', N'Junio', N'Julio',
           N'Agosto', N'Septiembre', N'Octubre', N'Noviembre', N'Diciembre'),
    DATEPART(ISO_WEEK, f.fecha),
    DATEPART(QUARTER, f.fecha),
    DAY(f.fecha),
    (DATEDIFF(DAY, '19000101', f.fecha) % 7) + 1,
    CASE WHEN (DATEDIFF(DAY, '19000101', f.fecha) % 7) + 1 IN (6, 7) THEN 1 ELSE 0 END
FROM fechas f
WHERE NOT EXISTS (SELECT 1 FROM depurado.dim_fecha d WHERE d.fecha = f.fecha)
OPTION (MAXRECURSION 0);
GO
