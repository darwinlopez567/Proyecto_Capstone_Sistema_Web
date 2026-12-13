-- =============================================================
-- Datos iniciales de PRUEBA: estructura y análisis de Micotoxinas
-- (tomados del prototipo ETL de julio). Las demás categorías se
-- configuran desde la interfaz (RF-03).
-- =============================================================
USE CalidadPronaca;
GO
DECLARE @categoria INT = (SELECT categoria_id FROM config.categoria WHERE nombre = N'Micotoxinas');

IF NOT EXISTS (SELECT 1 FROM config.estructura_version WHERE categoria_id = @categoria)
    INSERT INTO config.estructura_version (categoria_id, version, vigente, nombre_hoja)
    VALUES (@categoria, 1, 1, N'Micotoxinas');

DECLARE @version INT = (SELECT estructura_version_id FROM config.estructura_version
                        WHERE categoria_id = @categoria AND version = 1);

MERGE config.estructura_columna AS d
USING (VALUES
    (N'ID Micotoxinas',                   1, 'TEXTO',  1, 'ID_MUESTRA'),
    (N'N° CASO código de muestra',        2, 'TEXTO',  0, 'CODIGO_MUESTRA'),
    (N'F. INGRESO muestreo / solicitud',  3, 'FECHA',  1, 'FECHA_MUESTREO'),
    (N'FECHA ANÁLISIS',                   4, 'FECHA',  0, 'FECHA_ANALISIS'),
    (N'NEGOCIO',                          5, 'TEXTO',  1, 'NEGOCIO'),
    (N'PLANTA',                           6, 'TEXTO',  1, 'PLANTA'),
    (N'LÍNEA',                            7, 'TEXTO',  1, 'LINEA'),
    (N'ÁREA',                             8, 'TEXTO',  0, NULL),
    (N'PROVEEDOR',                        9, 'TEXTO',  0, NULL),
    (N'CÓDIGO LN / SAP del Item',        10, 'TEXTO',  0, 'PRODUCTO_CODIGO'),
    (N'DESCRIPCIÓN',                     11, 'TEXTO',  0, 'PRODUCTO_DESCRIPCION'),
    (N'CLASE muestra',                   12, 'TEXTO',  1, NULL),
    (N'LOTE',                            13, 'TEXTO',  0, 'LOTE'),
    (N'FECHA ELABORACIÓN',               14, 'FECHA',  0, NULL),
    (N'FECHA CADUCIDAD',                 15, 'FECHA',  0, NULL),
    (N'N° INFORME',                      16, 'TEXTO',  0, NULL),
    (N'ANALISTA',                        17, 'TEXTO',  0, NULL),
    (N'AFLATOXINA (ppb)',                18, 'NUMERO', 0, NULL),
    (N'AFLATOXINA C/NC',                 19, 'CNC',    0, NULL),
    (N'FUMONISINA (ppm)',                20, 'NUMERO', 0, NULL),
    (N'FUMONISINA C/NC',                 21, 'CNC',    0, NULL),
    (N'OCRATOXINA (ppb)',                22, 'NUMERO', 0, NULL),
    (N'OCRATOXINA C/NC',                 23, 'CNC',    0, NULL),
    (N'TOXINA T2 (ppb)',                 24, 'NUMERO', 0, NULL),
    (N'TOXINA T2 C/NC',                  25, 'CNC',    0, NULL),
    (N'VOMITOXINA (ppm)',                26, 'NUMERO', 0, NULL),
    (N'VOMITOXINA C/NC',                 27, 'CNC',    0, NULL),
    (N'ZEARALENONA (ppb)',               28, 'NUMERO', 0, NULL),
    (N'ZEARALENONA C/NC',                29, 'CNC',    0, NULL),
    (N'OBSERVACIONES',                   30, 'TEXTO',  0, NULL),
    (N'Dictamen Final C/NC',             31, 'CNC',    1, NULL)
) AS o(nombre, orden, tipo_dato, obligatoria, rol)
ON d.estructura_version_id = @version AND d.nombre = o.nombre
WHEN NOT MATCHED THEN
    INSERT (estructura_version_id, nombre, orden, tipo_dato, obligatoria, rol)
    VALUES (@version, o.nombre, o.orden, o.tipo_dato, o.obligatoria, o.rol);

MERGE config.analisis AS d
USING (VALUES
    (N'Aflatoxina',  N'ppb', N'AFLATOXINA (ppb)',  N'AFLATOXINA C/NC'),
    (N'Fumonisina',  N'ppm', N'FUMONISINA (ppm)',  N'FUMONISINA C/NC'),
    (N'Ocratoxina',  N'ppb', N'OCRATOXINA (ppb)',  N'OCRATOXINA C/NC'),
    (N'Toxina T2',   N'ppb', N'TOXINA T2 (ppb)',   N'TOXINA T2 C/NC'),
    (N'Vomitoxina',  N'ppm', N'VOMITOXINA (ppm)',  N'VOMITOXINA C/NC'),
    (N'Zearalenona', N'ppb', N'ZEARALENONA (ppb)', N'ZEARALENONA C/NC')
) AS o(nombre, unidad, col_resultado, col_cumplimiento)
ON d.categoria_id = @categoria AND d.nombre = o.nombre
WHEN NOT MATCHED THEN
    INSERT (categoria_id, nombre, unidad, columna_resultado, columna_cumplimiento)
    VALUES (@categoria, o.nombre, o.unidad, o.col_resultado, o.col_cumplimiento);
GO
