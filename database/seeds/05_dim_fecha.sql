-- =============================================================
-- Calendario de depurado.dim_fecha desde 2019 hasta 2030.
-- =============================================================
USE CalidadPronaca;
GO
SET NOCOUNT ON;
SET LANGUAGE Spanish;
DECLARE @fecha DATE = '2019-01-01';
WHILE @fecha <= '2030-12-31'
BEGIN
    IF NOT EXISTS (SELECT 1 FROM depurado.dim_fecha WHERE fecha = @fecha)
        INSERT INTO depurado.dim_fecha (fecha_id, fecha, anio, mes, nombre_mes, semana_iso, trimestre, dia_semana)
        VALUES (CONVERT(INT, FORMAT(@fecha, 'yyyyMMdd')), @fecha, YEAR(@fecha), MONTH(@fecha),
                DATENAME(MONTH, @fecha), DATEPART(ISO_WEEK, @fecha), DATEPART(QUARTER, @fecha),
                DATEPART(WEEKDAY, @fecha));
    SET @fecha = DATEADD(DAY, 1, @fecha);
END;
GO
