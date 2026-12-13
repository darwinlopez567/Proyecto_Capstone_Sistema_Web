-- =============================================================
-- Datos iniciales: meta única de cumplimiento del 100 % (sin pantalla)
-- y parámetros del sistema.
-- =============================================================
USE CalidadPronaca;
GO
IF NOT EXISTS (SELECT 1 FROM config.meta_cumplimiento)
    INSERT INTO config.meta_cumplimiento (nombre, porcentaje) VALUES (N'Meta de cumplimiento', 100.00);
GO
MERGE config.parametro AS d
USING (VALUES
    ('retencion_archivos_dias',   N'730', N'Días que se conservan los archivos originales y de errores'),
    ('dias_gracia_entrega',       N'2',   N'Días de gracia después de la fecha límite de entrega'),
    ('horas_envio_errores',       N'24',  N'Horas sin descargar el archivo de errores antes de enviarlo por correo'),
    ('intentos_fallidos_bloqueo', N'5',   N'Intentos fallidos de inicio de sesión antes de bloquear la cuenta'),
    ('power_bi_url',              N'',    N'Enlace al tablero de Power BI de la empresa')
) AS o(clave, valor, descripcion)
ON d.clave = o.clave
WHEN NOT MATCHED THEN INSERT (clave, valor, descripcion) VALUES (o.clave, o.valor, o.descripcion);
GO
