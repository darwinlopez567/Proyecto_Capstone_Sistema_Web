-- Datos iniciales: meta única de cumplimiento del 100 % (sin pantalla)
-- y parámetros del sistema.
USE CalidadPronaca;
GO
IF NOT EXISTS (SELECT 1 FROM config.meta_cumplimiento)
    INSERT INTO config.meta_cumplimiento (nombre, porcentaje) VALUES (N'Meta de cumplimiento', 100.00);
GO
MERGE config.parametro AS d
USING (VALUES
    ('conservar_solo_ultimo_excel', N'1', N'1: solo el último Excel original de cada usuario, planta y categoría. 0: no borrar nunca'),
    ('minutos_limpieza_archivos', N'10',  N'Cada cuántos minutos se borran los Excel originales ya reemplazados'),
    ('tamano_max_archivo_mb',     N'50',  N'Tamaño máximo en MB del Excel que se puede cargar'),
    ('historicos_max_planta',     N'2',   N'Veces que una planta puede cargar el histórico completo de cada categoría'),
    ('meses_max_rango_planta',    N'4',   N'Meses que puede abarcar cada rango de fechas de una carga de planta'),
    ('rangos_max_carga',          N'3',   N'Rangos de fechas que se pueden ejecutar en una misma carga'),
    ('dias_gracia_entrega',       N'3',   N'Días de gracia después de la fecha límite; luego el periodo se cierra'),
    ('dias_ventana_reapertura',   N'3',   N'Días para cargar un periodo cerrado después de aprobar su reapertura'),
    ('antes_datos_correctos',     N'20',  N'Antes del sistema: porcentaje de datos correctos'),
    ('antes_registros_rechazados', N'80', N'Antes del sistema: porcentaje de registros rechazados'),
    ('antes_dias_espera',         N'5',   N'Antes del sistema: días de espera de la información'),
    ('antes_dias_actualizar',     N'7',   N'Antes del sistema: días para actualizar los indicadores'),
    ('antes_horas_demora',        N'6',   N'Antes del sistema: horas de demora de la consolidación'),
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
-- Bases creadas antes del cierre automático: los días de gracia pasan de 2 a 3 si nadie los cambió.
UPDATE config.parametro
SET valor = N'3', descripcion = N'Días de gracia después de la fecha límite; luego el periodo se cierra'
WHERE clave = 'dias_gracia_entrega' AND valor = N'2'
    AND descripcion = N'Días de gracia después de la fecha límite de entrega';
DELETE FROM config.parametro WHERE clave = 'retencion_archivos_dias';
GO
