-- Datos iniciales: meta única de cumplimiento del 100 % (sin pantalla)
-- y parámetros del sistema.
USE CalidadPronaca;
GO
IF NOT EXISTS (SELECT 1 FROM config.meta_cumplimiento)
    INSERT INTO config.meta_cumplimiento (nombre, porcentaje) VALUES (N'Meta de cumplimiento', 100.00);
GO
MERGE config.parametro AS d
USING (VALUES
    ('retencion_archivos_dias',   N'730', N'Días que se conservan los archivos originales y de errores'),
    ('tamano_max_archivo_mb',     N'50',  N'Tamaño máximo en MB del Excel que se puede cargar'),
    ('historicos_max_planta',     N'2',   N'Veces que una planta puede cargar el histórico completo de cada categoría'),
    ('meses_max_rango_planta',    N'4',   N'Meses que puede abarcar cada rango de fechas de una carga de planta'),
    ('rangos_max_carga',          N'3',   N'Rangos de fechas que se pueden ejecutar en una misma carga'),
    ('dias_gracia_entrega',       N'2',   N'Días de gracia después de la fecha límite de entrega'),
    ('horas_envio_errores',       N'24',  N'Horas sin descargar el archivo de errores antes de enviarlo por correo'),
    ('minutos_revision_errores',  N'10',  N'Cada cuántos minutos se buscan archivos de errores sin descargar'),
    ('intentos_fallidos_bloqueo', N'3',   N'Intentos fallidos de inicio de sesión antes de bloquear la cuenta'),
    ('power_bi_url',              N'',    N'Enlace al tablero de Power BI de la empresa'),
    ('intervalo_envio_correos_segundos', N'30', N'Cada cuántos segundos se envían los correos pendientes'),
    ('intentos_envio_correo',     N'5',   N'Intentos de envío de un correo antes de marcarlo como fallido'),
    ('minutos_inactividad_sesion', N'15', N'Minutos sin actividad antes de cerrar la sesión'),
    ('segundos_aviso_inactividad', N'60', N'Segundos de aviso antes de cerrar la sesión por inactividad'),
    ('minutos_vigencia_codigo',   N'10',  N'Minutos de validez del código de recuperación de contraseña'),
    ('segundos_reenvio_codigo',   N'60',  N'Segundos de espera para reenviar el código de recuperación'),
    ('intentos_codigo_recuperacion', N'5', N'Intentos para escribir el código de recuperación antes de anularlo')
) AS o(clave, valor, descripcion)
ON d.clave = o.clave
WHEN NOT MATCHED THEN INSERT (clave, valor, descripcion) VALUES (o.clave, o.valor, o.descripcion);
GO
