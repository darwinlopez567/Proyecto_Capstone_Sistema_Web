-- =============================================================
-- Datos iniciales: estructura (versión 1) y análisis de las 6 categorías
-- de cumplimiento, tomados del prototipo ETL de julio (HU-35).
-- Desde ahora se cambian en la interfaz (RF-03) sin tocar el código.
-- tipo_dato: TEXTO, NUMERO, FECHA o CNC (columna de cumplimiento C/NC).
-- rol: indica qué columna se usa al pasar a depurado (PLANTA, LINEA, ...).
-- =============================================================
USE CalidadPronaca;
GO
-- ---------- Antibióticos ----------
-- ---------- Antibióticos ----------
INSERT INTO config.estructura_version (categoria_id, version, vigente)
SELECT c.categoria_id, 1, 1 FROM config.categoria c
WHERE c.nombre = N'Antibióticos'
  AND NOT EXISTS (SELECT 1 FROM config.estructura_version ev WHERE ev.categoria_id = c.categoria_id);
DECLARE @v_config_antibioticos INT = (SELECT ev.estructura_version_id FROM config.estructura_version ev
    JOIN config.categoria c ON c.categoria_id = ev.categoria_id WHERE c.nombre = N'Antibióticos' AND ev.version = 1);
MERGE config.estructura_columna AS d
USING (VALUES
    (N'ID Antibioticos', 1, 'TEXTO', 1, N'ID_MUESTRA'),
    (N'N° CASO código de muestra', 2, 'TEXTO', 0, N'CODIGO_MUESTRA'),
    (N'F. INGRESO muestreo / solicitud', 3, 'FECHA', 1, N'FECHA_MUESTREO'),
    (N'FECHA ANÁLISIS', 4, 'FECHA', 0, N'FECHA_ANALISIS'),
    (N'NEGOCIO', 5, 'TEXTO', 1, N'NEGOCIO'),
    (N'PLANTA', 6, 'TEXTO', 1, N'PLANTA'),
    (N'LÍNEA', 7, 'TEXTO', 1, N'LINEA'),
    (N'GRANJA', 8, 'TEXTO', 0, NULL),
    (N'PROPIA / PAC', 9, 'TEXTO', 0, NULL),
    (N'CÓDIGO LN / SAP del Item', 10, 'TEXTO', 0, N'PRODUCTO_CODIGO'),
    (N'DESCRIPCIÓN', 11, 'TEXTO', 0, N'PRODUCTO_DESCRIPCION'),
    (N'CLASE muestra', 12, 'TEXTO', 1, N'CLASE_MUESTRA'),
    (N'LOTE', 13, 'TEXTO', 0, N'LOTE'),
    (N'FECHA ELABORACIÓN', 14, 'FECHA', 0, NULL),
    (N'FECHA CADUCIDAD', 15, 'FECHA', 0, NULL),
    (N'N° INFORME', 16, 'TEXTO', 0, NULL),
    (N'ANALISTA', 17, 'TEXTO', 0, NULL),
    (N'Danofloxacina', 18, 'NUMERO', 0, NULL),
    (N'Danofloxacina C/NC', 19, 'CNC', 0, NULL),
    (N'Ceftiofur', 20, 'NUMERO', 0, NULL),
    (N'Ceftiofur C/NC', 21, 'CNC', 0, NULL),
    (N'Estreptomicina', 22, 'NUMERO', 0, NULL),
    (N'Estreptomicina C/NC', 23, 'CNC', 0, NULL),
    (N'Tilosina', 24, 'NUMERO', 0, NULL),
    (N'Tilosina C/NC', 25, 'CNC', 0, NULL),
    (N'Tetra/Oxi/Clortetraciclina', 26, 'NUMERO', 0, NULL),
    (N'Tetra/Oxi/Clortetraciclina C/NC', 27, 'CNC', 0, NULL),
    (N'Sulfadimidina', 28, 'NUMERO', 0, NULL),
    (N'Sulfadimidina C/NC', 29, 'CNC', 0, NULL),
    (N'Penicilina', 30, 'NUMERO', 0, NULL),
    (N'Penicilina C/NC', 31, 'CNC', 0, NULL),
    (N'Enrofloxacinas', 32, 'NUMERO', 0, NULL),
    (N'Enrofloxacinas C/NC', 33, 'CNC', 0, NULL),
    (N'Doxiciclina', 34, 'NUMERO', 0, NULL),
    (N'Doxiciclina C/NC', 35, 'CNC', 0, NULL),
    (N'OBSERVACIONES', 36, 'TEXTO', 0, NULL),
    (N'Dictamen Final C/NC', 37, 'CNC', 1, N'DICTAMEN_FINAL'),
    (N'Cumplimiento General Antibióticos', 38, 'TEXTO', 1, NULL)
) AS o(nombre, orden, tipo_dato, obligatoria, rol)
ON d.estructura_version_id = @v_config_antibioticos AND d.nombre = o.nombre
WHEN NOT MATCHED THEN INSERT (estructura_version_id, nombre, orden, tipo_dato, obligatoria, rol)
    VALUES (@v_config_antibioticos, o.nombre, o.orden, o.tipo_dato, o.obligatoria, o.rol);
MERGE config.analisis AS d
USING (VALUES
    (N'Danofloxacina', NULL, N'Danofloxacina', N'Danofloxacina C/NC'),
    (N'Ceftiofur', NULL, N'Ceftiofur', N'Ceftiofur C/NC'),
    (N'Estreptomicina', NULL, N'Estreptomicina', N'Estreptomicina C/NC'),
    (N'Tilosina', NULL, N'Tilosina', N'Tilosina C/NC'),
    (N'Tetra/Oxi/Clortetraciclina', NULL, N'Tetra/Oxi/Clortetraciclina', N'Tetra/Oxi/Clortetraciclina C/NC'),
    (N'Sulfadimidina', NULL, N'Sulfadimidina', N'Sulfadimidina C/NC'),
    (N'Penicilina', NULL, N'Penicilina', N'Penicilina C/NC'),
    (N'Enrofloxacinas', NULL, N'Enrofloxacinas', N'Enrofloxacinas C/NC'),
    (N'Doxiciclina', NULL, N'Doxiciclina', N'Doxiciclina C/NC')
) AS o(nombre, unidad, col_resultado, col_cumplimiento)
ON d.categoria_id = (SELECT categoria_id FROM config.categoria WHERE nombre = N'Antibióticos') AND d.nombre = o.nombre
WHEN NOT MATCHED THEN INSERT (categoria_id, nombre, unidad, columna_resultado, columna_cumplimiento)
    VALUES ((SELECT categoria_id FROM config.categoria WHERE nombre = N'Antibióticos'), o.nombre, o.unidad, o.col_resultado, o.col_cumplimiento);
GO

-- ---------- Físico-químico ----------
INSERT INTO config.estructura_version (categoria_id, version, vigente)
SELECT c.categoria_id, 1, 1 FROM config.categoria c
WHERE c.nombre = N'Físico-químico'
  AND NOT EXISTS (SELECT 1 FROM config.estructura_version ev WHERE ev.categoria_id = c.categoria_id);
DECLARE @v_config_fisicoquimico INT = (SELECT ev.estructura_version_id FROM config.estructura_version ev
    JOIN config.categoria c ON c.categoria_id = ev.categoria_id WHERE c.nombre = N'Físico-químico' AND ev.version = 1);
MERGE config.estructura_columna AS d
USING (VALUES
    (N'ID Fisico Quimico', 1, 'TEXTO', 1, N'ID_MUESTRA'),
    (N'N° CASO código de muestra', 2, 'TEXTO', 1, N'CODIGO_MUESTRA'),
    (N'F. INGRESO muestreo / solicitud', 3, 'FECHA', 1, N'FECHA_MUESTREO'),
    (N'FECHA ANÁLISIS', 4, 'FECHA', 0, N'FECHA_ANALISIS'),
    (N'DIAS DE ANALISIS', 5, 'TEXTO', 0, NULL),
    (N'NEGOCIO', 6, 'TEXTO', 1, N'NEGOCIO'),
    (N'PLANTA', 7, 'TEXTO', 1, N'PLANTA'),
    (N'LÍNEA', 8, 'TEXTO', 1, N'LINEA'),
    (N'ÁREA', 9, 'TEXTO', 0, NULL),
    (N'PROVEEDOR', 10, 'TEXTO', 0, NULL),
    (N'CÓDIGO LN / SAP del Item', 11, 'TEXTO', 0, N'PRODUCTO_CODIGO'),
    (N'LÍNEA GENETICA', 12, 'TEXTO', 0, NULL),
    (N'VARIEDAD', 13, 'TEXTO', 0, NULL),
    (N'DESCRIPCIÓN', 14, 'TEXTO', 0, N'PRODUCTO_DESCRIPCION'),
    (N'CLASE muestra', 15, 'TEXTO', 1, N'CLASE_MUESTRA'),
    (N'LOTE', 16, 'TEXTO', 0, N'LOTE'),
    (N'GALPON', 17, 'TEXTO', 0, NULL),
    (N'EDAD', 18, 'TEXTO', 0, NULL),
    (N'FECHA ELABORACIÓN', 19, 'FECHA', 0, NULL),
    (N'FECHA CADUCIDAD', 20, 'FECHA', 0, NULL),
    (N'N° INFORME', 21, 'TEXTO', 0, NULL),
    (N'ANALISTA', 22, 'TEXTO', 0, NULL),
    (N'Grasa', 23, 'NUMERO', 0, NULL),
    (N'Grasa C/NC', 24, 'CNC', 0, NULL),
    (N'Proteína', 25, 'NUMERO', 0, NULL),
    (N'Proteína C/NC', 26, 'CNC', 0, NULL),
    (N'Carbohidratos', 27, 'NUMERO', 0, NULL),
    (N'Carbohidratos C/NC', 28, 'CNC', 0, NULL),
    (N'Cenizas', 29, 'NUMERO', 0, NULL),
    (N'Cenizas C/NC', 30, 'CNC', 0, NULL),
    (N'Azúcares', 31, 'NUMERO', 0, NULL),
    (N'Azúcares C/NC', 32, 'CNC', 0, NULL),
    (N'Fibra', 33, 'NUMERO', 0, NULL),
    (N'Fibra C/NC', 34, 'CNC', 0, NULL),
    (N'Calcio', 35, 'NUMERO', 0, NULL),
    (N'Calcio C/NC', 36, 'CNC', 0, NULL),
    (N'Sodio', 37, 'NUMERO', 0, NULL),
    (N'Sodio C/NC', 38, 'CNC', 0, NULL),
    (N'Manganeso', 39, 'NUMERO', 0, NULL),
    (N'Manganeso C/NC', 40, 'CNC', 0, NULL),
    (N'Fósforo', 41, 'NUMERO', 0, NULL),
    (N'Fósforo C/NC', 42, 'CNC', 0, NULL),
    (N'Cloruros', 43, 'NUMERO', 0, NULL),
    (N'Cloruros C/NC', 44, 'CNC', 0, NULL),
    (N'Inon Nitritos', 45, 'NUMERO', 0, NULL),
    (N'Inon Nitritos C/NC', 46, 'CNC', 0, NULL),
    (N'Cloro', 47, 'NUMERO', 0, NULL),
    (N'Cloro C/NC', 48, 'CNC', 0, NULL),
    (N'Acidez', 49, 'NUMERO', 0, NULL),
    (N'Acidez C/NC', 50, 'CNC', 0, NULL),
    (N'pH', 51, 'NUMERO', 0, NULL),
    (N'pH C/NC', 52, 'CNC', 0, NULL),
    (N'Anisidina', 53, 'NUMERO', 0, NULL),
    (N'Anisidina C/NC', 54, 'CNC', 0, NULL),
    (N'Peróxidos', 55, 'NUMERO', 0, NULL),
    (N'Peróxidos C/NC', 56, 'CNC', 0, NULL),
    (N'Bisfenol A', 57, 'NUMERO', 0, NULL),
    (N'Bisfenol A C/NC', 58, 'CNC', 0, NULL),
    (N'Humedad', 59, 'NUMERO', 0, NULL),
    (N'Humedad C/NC', 60, 'CNC', 0, NULL),
    (N'Brix', 61, 'NUMERO', 0, NULL),
    (N'Brix C/NC', 62, 'CNC', 0, NULL),
    (N'PDI', 63, 'NUMERO', 0, NULL),
    (N'PDI C/NC', 64, 'CNC', 0, NULL),
    (N'% Finos', 65, 'NUMERO', 0, NULL),
    (N'Finos C/NC', 66, 'CNC', 0, NULL),
    (N'% Migajas', 67, 'NUMERO', 0, NULL),
    (N'Migajas C/NC', 68, 'CNC', 0, NULL),
    (N'TMP (ug)', 69, 'NUMERO', 0, NULL),
    (N'TMP C/NC', 70, 'CNC', 0, NULL),
    (N'Densidad (g/cm3)', 71, 'NUMERO', 0, NULL),
    (N'Densidad C/NC', 72, 'CNC', 0, NULL),
    (N'Actividad de agua', 73, 'NUMERO', 0, NULL),
    (N'Actividad de agua C/NC', 74, 'CNC', 0, NULL),
    (N'Índice de color', 75, 'NUMERO', 0, NULL),
    (N'Índice de color C/NC', 76, 'CNC', 0, NULL),
    (N'OLOR', 77, 'TEXTO', 0, NULL),
    (N'OLOR C/NC', 78, 'CNC', 0, NULL),
    (N'COLOR', 79, 'TEXTO', 0, NULL),
    (N'COLOR C/NC', 80, 'CNC', 0, NULL),
    (N'SABOR', 81, 'TEXTO', 0, NULL),
    (N'SABOR C/NC', 82, 'CNC', 0, NULL),
    (N'TEXTURA', 83, 'TEXTO', 0, NULL),
    (N'TEXTURA C/NC', 84, 'CNC', 0, NULL),
    (N'APARIENCIA', 85, 'TEXTO', 0, NULL),
    (N'APARIENCIA C/NC', 86, 'CNC', 0, NULL),
    (N'Consistencia (cm/30s)', 87, 'NUMERO', 0, NULL),
    (N'Consistencia (cm/30s) C/NC', 88, 'CNC', 0, NULL),
    (N'Viscosidad (cps)', 89, 'NUMERO', 0, NULL),
    (N'Viscosidad (cps) C/NC', 90, 'CNC', 0, NULL),
    (N'% Pectina', 91, 'NUMERO', 0, NULL),
    (N'Pectina C/NC', 92, 'CNC', 0, NULL),
    (N'% Sal', 93, 'NUMERO', 0, NULL),
    (N'Sal C/NC', 94, 'CNC', 0, NULL),
    (N'Peso drenado (g)', 95, 'NUMERO', 0, NULL),
    (N'Peso drenado C/NC', 96, 'CNC', 0, NULL),
    (N'Peso neto (g)', 97, 'NUMERO', 0, NULL),
    (N'Peso neto C/NC', 98, 'CNC', 0, NULL),
    (N'Altura de Albúmen (mm)', 99, 'NUMERO', 0, NULL),
    (N'Altura de Albúmen C/NC', 100, 'CNC', 0, NULL),
    (N'Color de Yema', 101, 'NUMERO', 0, NULL),
    (N'Color de Yema C/NC', 102, 'CNC', 0, NULL),
    (N'Frescura (unidades haugh)', 103, 'NUMERO', 0, NULL),
    (N'Frescura C/NC', 104, 'CNC', 0, NULL),
    (N'Resistencia de Cáscara (kgf)', 105, 'NUMERO', 0, NULL),
    (N'Resistencia de Cáscara C/NC', 106, 'CNC', 0, NULL),
    (N'Espesor de Cáscara (mm)', 107, 'NUMERO', 0, NULL),
    (N'Espesor de Cáscara C/NC', 108, 'CNC', 0, NULL),
    (N'Manchas de Sangre (≤ 3 mm)', 109, 'NUMERO', 0, NULL),
    (N'Manchas de Sangre (≤ 3 mm) C/NC', 110, 'CNC', 0, NULL),
    (N'Manchas de Sangre (≥ 3 mm)', 111, 'NUMERO', 0, NULL),
    (N'Manchas de Sangre (≥ 3 mm) C/NC', 112, 'CNC', 0, NULL),
    (N'Manchas de Carne (≤ 3 mm)', 113, 'NUMERO', 0, NULL),
    (N'Manchas de Carne (≤ 3 mm) C/NC', 114, 'CNC', 0, NULL),
    (N'Manchas de Carne (≥ 3 mm)', 115, 'NUMERO', 0, NULL),
    (N'Manchas de Carne (≥ 3 mm) C/NC', 116, 'CNC', 0, NULL),
    (N'Cantidad Manchas de Sangre (≤ 3 mm)', 117, 'NUMERO', 0, NULL),
    (N'Cantidad Manchas de Sangre (≤ 3 mm) C/NC', 118, 'CNC', 0, NULL),
    (N'Cantidad Manchas de Sangre (≥ 3 mm)', 119, 'NUMERO', 0, NULL),
    (N'Cantidad Manchas de Sangre (≥ 3 mm) C/NC', 120, 'CNC', 0, NULL),
    (N'Cantidad Manchas de Carne (≤ 3 mm)', 121, 'NUMERO', 0, NULL),
    (N'Cantidad Manchas de Carne (≤ 3 mm) C/NC', 122, 'CNC', 0, NULL),
    (N'Cantidad Manchas de Carne (≥ 3 mm)', 123, 'NUMERO', 0, NULL),
    (N'Cantidad Manchas de Carne (≥ 3 mm) C/NC', 124, 'CNC', 0, NULL),
    (N'pH 37°', 125, 'NUMERO', 0, NULL),
    (N'pH 37° C/NC', 126, 'CNC', 0, NULL),
    (N'pH 55°', 127, 'NUMERO', 0, NULL),
    (N'pH 55° C/NC', 128, 'CNC', 0, NULL),
    (N'Vacio', 129, 'NUMERO', 0, NULL),
    (N'Vacio C/NC', 130, 'CNC', 0, NULL),
    (N'Vacio 37°', 131, 'NUMERO', 0, NULL),
    (N'Vacio 37° C/NC', 132, 'CNC', 0, NULL),
    (N'Vacio 55°', 133, 'NUMERO', 0, NULL),
    (N'Vacio 55° C/NC', 134, 'CNC', 0, NULL),
    (N'Gluten ppm', 135, 'NUMERO', 0, NULL),
    (N'Gluten ppm C/NC', 136, 'CNC', 0, NULL),
    (N'Espacio de Cabeza', 137, 'NUMERO', 0, NULL),
    (N'Espacio de Cabeza C/NC', 138, 'CNC', 0, NULL),
    (N'Liquido Residual ml', 139, 'NUMERO', 0, NULL),
    (N'Liquido Residual ml C/NC', 140, 'CNC', 0, NULL),
    (N'Longitud cm', 141, 'NUMERO', 0, NULL),
    (N'Longitud cm C/NC', 142, 'CNC', 0, NULL),
    (N'Espesor mm', 143, 'NUMERO', 0, NULL),
    (N'Espesor mm C/NC', 144, 'CNC', 0, NULL),
    (N'Diametro cm', 145, 'NUMERO', 0, NULL),
    (N'Diametro cm C/NC', 146, 'CNC', 0, NULL),
    (N'N# de unidades/ Piezas conicas', 147, 'NUMERO', 0, NULL),
    (N'N# de unidades/ Piezas conicas C/NC', 148, 'CNC', 0, NULL),
    (N'Uniformidad', 149, 'NUMERO', 0, NULL),
    (N'Uniformidad C/NC', 150, 'CNC', 0, NULL),
    (N'Daño Mecanico %', 151, 'NUMERO', 0, NULL),
    (N'Daño Mecanico % C/NC', 152, 'CNC', 0, NULL),
    (N'Indice de Conicidad', 153, 'NUMERO', 0, NULL),
    (N'Indice de Conicidad C/NC', 154, 'CNC', 0, NULL),
    (N'Indice de Uniformidad', 155, 'NUMERO', 0, NULL),
    (N'Indice de Uniformidad C/NC', 156, 'CNC', 0, NULL),
    (N'Tipo de Envasado', 157, 'NUMERO', 0, NULL),
    (N'Tipo de Envasado C/NC', 158, 'CNC', 0, NULL),
    (N'Diferencia de pH ambiente vs 37°', 159, 'NUMERO', 0, NULL),
    (N'Diferencia de pH ambiente vs 37° C/NC', 160, 'CNC', 0, NULL),
    (N'Diferencia de pH ambiente vs 55°', 161, 'NUMERO', 0, NULL),
    (N'Diferencia de pH ambiente vs 55° C/NC', 162, 'CNC', 0, NULL),
    (N'Ranking Frescura', 163, 'TEXTO', 0, NULL),
    (N'OBSERVACIONES', 164, 'TEXTO', 0, NULL),
    (N'Dictamen Final C/NC', 165, 'CNC', 1, N'DICTAMEN_FINAL'),
    (N'Días Transcurridos', 166, 'TEXTO', 0, NULL),
    (N'Cumplimiento General Fisico Quimico', 167, 'TEXTO', 1, NULL)
) AS o(nombre, orden, tipo_dato, obligatoria, rol)
ON d.estructura_version_id = @v_config_fisicoquimico AND d.nombre = o.nombre
WHEN NOT MATCHED THEN INSERT (estructura_version_id, nombre, orden, tipo_dato, obligatoria, rol)
    VALUES (@v_config_fisicoquimico, o.nombre, o.orden, o.tipo_dato, o.obligatoria, o.rol);
MERGE config.analisis AS d
USING (VALUES
    (N'Grasa', NULL, N'Grasa', N'Grasa C/NC'),
    (N'Proteína', NULL, N'Proteína', N'Proteína C/NC'),
    (N'Carbohidratos', NULL, N'Carbohidratos', N'Carbohidratos C/NC'),
    (N'Cenizas', NULL, N'Cenizas', N'Cenizas C/NC'),
    (N'Azúcares', NULL, N'Azúcares', N'Azúcares C/NC'),
    (N'Fibra', NULL, N'Fibra', N'Fibra C/NC'),
    (N'Calcio', NULL, N'Calcio', N'Calcio C/NC'),
    (N'Sodio', NULL, N'Sodio', N'Sodio C/NC'),
    (N'Manganeso', NULL, N'Manganeso', N'Manganeso C/NC'),
    (N'Fósforo', NULL, N'Fósforo', N'Fósforo C/NC'),
    (N'Cloruros', NULL, N'Cloruros', N'Cloruros C/NC'),
    (N'Inon Nitritos', NULL, N'Inon Nitritos', N'Inon Nitritos C/NC'),
    (N'Cloro', NULL, N'Cloro', N'Cloro C/NC'),
    (N'Acidez', NULL, N'Acidez', N'Acidez C/NC'),
    (N'pH', NULL, N'pH', N'pH C/NC'),
    (N'Anisidina', NULL, N'Anisidina', N'Anisidina C/NC'),
    (N'Peróxidos', NULL, N'Peróxidos', N'Peróxidos C/NC'),
    (N'Bisfenol A', NULL, N'Bisfenol A', N'Bisfenol A C/NC'),
    (N'Humedad', NULL, N'Humedad', N'Humedad C/NC'),
    (N'Brix', NULL, N'Brix', N'Brix C/NC'),
    (N'PDI', NULL, N'PDI', N'PDI C/NC'),
    (N'Finos', NULL, N'% Finos', N'Finos C/NC'),
    (N'Migajas', NULL, N'% Migajas', N'Migajas C/NC'),
    (N'TMP', N'ug', N'TMP (ug)', N'TMP C/NC'),
    (N'Densidad', N'g/cm3', N'Densidad (g/cm3)', N'Densidad C/NC'),
    (N'Actividad de agua', NULL, N'Actividad de agua', N'Actividad de agua C/NC'),
    (N'Índice de color', NULL, N'Índice de color', N'Índice de color C/NC'),
    (N'OLOR', NULL, N'OLOR', N'OLOR C/NC'),
    (N'COLOR', NULL, N'COLOR', N'COLOR C/NC'),
    (N'SABOR', NULL, N'SABOR', N'SABOR C/NC'),
    (N'TEXTURA', NULL, N'TEXTURA', N'TEXTURA C/NC'),
    (N'APARIENCIA', NULL, N'APARIENCIA', N'APARIENCIA C/NC'),
    (N'Consistencia', N'cm/30s', N'Consistencia (cm/30s)', N'Consistencia (cm/30s) C/NC'),
    (N'Viscosidad', N'cps', N'Viscosidad (cps)', N'Viscosidad (cps) C/NC'),
    (N'Pectina', NULL, N'% Pectina', N'Pectina C/NC'),
    (N'Sal', NULL, N'% Sal', N'Sal C/NC'),
    (N'Peso drenado', N'g', N'Peso drenado (g)', N'Peso drenado C/NC'),
    (N'Peso neto', N'g', N'Peso neto (g)', N'Peso neto C/NC'),
    (N'Altura de Albúmen', N'mm', N'Altura de Albúmen (mm)', N'Altura de Albúmen C/NC'),
    (N'Color de Yema', NULL, N'Color de Yema', N'Color de Yema C/NC'),
    (N'Frescura', N'unidades haugh', N'Frescura (unidades haugh)', N'Frescura C/NC'),
    (N'Resistencia de Cáscara', N'kgf', N'Resistencia de Cáscara (kgf)', N'Resistencia de Cáscara C/NC'),
    (N'Espesor de Cáscara', N'mm', N'Espesor de Cáscara (mm)', N'Espesor de Cáscara C/NC'),
    (N'Manchas de Sangre (≤ 3 mm)', NULL, N'Manchas de Sangre (≤ 3 mm)', N'Manchas de Sangre (≤ 3 mm) C/NC'),
    (N'Manchas de Sangre (≥ 3 mm)', NULL, N'Manchas de Sangre (≥ 3 mm)', N'Manchas de Sangre (≥ 3 mm) C/NC'),
    (N'Manchas de Carne (≤ 3 mm)', NULL, N'Manchas de Carne (≤ 3 mm)', N'Manchas de Carne (≤ 3 mm) C/NC'),
    (N'Manchas de Carne (≥ 3 mm)', NULL, N'Manchas de Carne (≥ 3 mm)', N'Manchas de Carne (≥ 3 mm) C/NC'),
    (N'Cantidad Manchas de Sangre (≤ 3 mm)', NULL, N'Cantidad Manchas de Sangre (≤ 3 mm)', N'Cantidad Manchas de Sangre (≤ 3 mm) C/NC'),
    (N'Cantidad Manchas de Sangre (≥ 3 mm)', NULL, N'Cantidad Manchas de Sangre (≥ 3 mm)', N'Cantidad Manchas de Sangre (≥ 3 mm) C/NC'),
    (N'Cantidad Manchas de Carne (≤ 3 mm)', NULL, N'Cantidad Manchas de Carne (≤ 3 mm)', N'Cantidad Manchas de Carne (≤ 3 mm) C/NC'),
    (N'Cantidad Manchas de Carne (≥ 3 mm)', NULL, N'Cantidad Manchas de Carne (≥ 3 mm)', N'Cantidad Manchas de Carne (≥ 3 mm) C/NC'),
    (N'pH 37°', NULL, N'pH 37°', N'pH 37° C/NC'),
    (N'pH 55°', NULL, N'pH 55°', N'pH 55° C/NC'),
    (N'Vacio', NULL, N'Vacio', N'Vacio C/NC'),
    (N'Vacio 37°', NULL, N'Vacio 37°', N'Vacio 37° C/NC'),
    (N'Vacio 55°', NULL, N'Vacio 55°', N'Vacio 55° C/NC'),
    (N'Gluten ppm', NULL, N'Gluten ppm', N'Gluten ppm C/NC'),
    (N'Espacio de Cabeza', NULL, N'Espacio de Cabeza', N'Espacio de Cabeza C/NC'),
    (N'Liquido Residual ml', NULL, N'Liquido Residual ml', N'Liquido Residual ml C/NC'),
    (N'Longitud cm', NULL, N'Longitud cm', N'Longitud cm C/NC'),
    (N'Espesor mm', NULL, N'Espesor mm', N'Espesor mm C/NC'),
    (N'Diametro cm', NULL, N'Diametro cm', N'Diametro cm C/NC'),
    (N'N# de unidades/ Piezas conicas', NULL, N'N# de unidades/ Piezas conicas', N'N# de unidades/ Piezas conicas C/NC'),
    (N'Uniformidad', NULL, N'Uniformidad', N'Uniformidad C/NC'),
    (N'Daño Mecanico %', NULL, N'Daño Mecanico %', N'Daño Mecanico % C/NC'),
    (N'Indice de Conicidad', NULL, N'Indice de Conicidad', N'Indice de Conicidad C/NC'),
    (N'Indice de Uniformidad', NULL, N'Indice de Uniformidad', N'Indice de Uniformidad C/NC'),
    (N'Tipo de Envasado', NULL, N'Tipo de Envasado', N'Tipo de Envasado C/NC'),
    (N'Diferencia de pH ambiente vs 37°', NULL, N'Diferencia de pH ambiente vs 37°', N'Diferencia de pH ambiente vs 37° C/NC'),
    (N'Diferencia de pH ambiente vs 55°', NULL, N'Diferencia de pH ambiente vs 55°', N'Diferencia de pH ambiente vs 55° C/NC')
) AS o(nombre, unidad, col_resultado, col_cumplimiento)
ON d.categoria_id = (SELECT categoria_id FROM config.categoria WHERE nombre = N'Físico-químico') AND d.nombre = o.nombre
WHEN NOT MATCHED THEN INSERT (categoria_id, nombre, unidad, columna_resultado, columna_cumplimiento)
    VALUES ((SELECT categoria_id FROM config.categoria WHERE nombre = N'Físico-químico'), o.nombre, o.unidad, o.col_resultado, o.col_cumplimiento);
GO

-- ---------- Metales pesados ----------
INSERT INTO config.estructura_version (categoria_id, version, vigente)
SELECT c.categoria_id, 1, 1 FROM config.categoria c
WHERE c.nombre = N'Metales pesados'
  AND NOT EXISTS (SELECT 1 FROM config.estructura_version ev WHERE ev.categoria_id = c.categoria_id);
DECLARE @v_config_metales_pesados INT = (SELECT ev.estructura_version_id FROM config.estructura_version ev
    JOIN config.categoria c ON c.categoria_id = ev.categoria_id WHERE c.nombre = N'Metales pesados' AND ev.version = 1);
MERGE config.estructura_columna AS d
USING (VALUES
    (N'ID Metales Pesados y Minerales', 1, 'TEXTO', 1, N'ID_MUESTRA'),
    (N'N° CASO código de muestra', 2, 'TEXTO', 1, N'CODIGO_MUESTRA'),
    (N'F. INGRESO muestreo / solicitud', 3, 'FECHA', 1, N'FECHA_MUESTREO'),
    (N'FECHA ENVÍO', 4, 'FECHA', 0, NULL),
    (N'FECHA EMISIÓN INFORME', 5, 'FECHA', 0, NULL),
    (N'NEGOCIO', 6, 'TEXTO', 1, N'NEGOCIO'),
    (N'PLANTA', 7, 'TEXTO', 1, N'PLANTA'),
    (N'LÍNEA', 8, 'TEXTO', 1, N'LINEA'),
    (N'PROVEEDOR', 9, 'TEXTO', 0, NULL),
    (N'CÓDIGO LN / SAP del Item', 10, 'TEXTO', 0, N'PRODUCTO_CODIGO'),
    (N'DESCRIPCIÓN', 11, 'TEXTO', 0, N'PRODUCTO_DESCRIPCION'),
    (N'CLASE muestra', 12, 'TEXTO', 1, N'CLASE_MUESTRA'),
    (N'GRUPO', 13, 'TEXTO', 0, NULL),
    (N'LOTE', 14, 'TEXTO', 0, N'LOTE'),
    (N'FECHA ELABORACIÓN', 15, 'FECHA', 0, NULL),
    (N'FECHA CADUCIDAD', 16, 'FECHA', 0, NULL),
    (N'N° INFORME', 17, 'TEXTO', 0, NULL),
    (N'LABORATORIO', 18, 'TEXTO', 0, NULL),
    (N'CONTROL REALIZADO POR:', 19, 'TEXTO', 0, NULL),
    (N'PLOMO', 20, 'NUMERO', 0, NULL),
    (N'PLOMO C/NC', 21, 'CNC', 0, NULL),
    (N'CADMIO', 22, 'NUMERO', 0, NULL),
    (N'CADMIO C/NC', 23, 'CNC', 0, NULL),
    (N'ARSÉNICO', 24, 'NUMERO', 0, NULL),
    (N'ARSÉNICO C/NC', 25, 'CNC', 0, NULL),
    (N'MERCURIO', 26, 'NUMERO', 0, NULL),
    (N'MERCURIO C/NC', 27, 'CNC', 0, NULL),
    (N'COBRE', 28, 'NUMERO', 0, NULL),
    (N'COBRE C/NC', 29, 'CNC', 0, NULL),
    (N'ESTAÑO', 30, 'NUMERO', 0, NULL),
    (N'ESTAÑO C/NC', 31, 'CNC', 0, NULL),
    (N'HIERRO', 32, 'NUMERO', 0, NULL),
    (N'HIERRO C/NC', 33, 'CNC', 0, NULL),
    (N'ZINC', 34, 'NUMERO', 0, NULL),
    (N'ZINC C/NC', 35, 'CNC', 0, NULL),
    (N'OBSERVACIONES', 36, 'TEXTO', 0, NULL),
    (N'Dictamen Final C/NC', 37, 'CNC', 1, N'DICTAMEN_FINAL'),
    (N'Cumplimiento General Metales Pesados y Minerales', 38, 'TEXTO', 1, NULL)
) AS o(nombre, orden, tipo_dato, obligatoria, rol)
ON d.estructura_version_id = @v_config_metales_pesados AND d.nombre = o.nombre
WHEN NOT MATCHED THEN INSERT (estructura_version_id, nombre, orden, tipo_dato, obligatoria, rol)
    VALUES (@v_config_metales_pesados, o.nombre, o.orden, o.tipo_dato, o.obligatoria, o.rol);
MERGE config.analisis AS d
USING (VALUES
    (N'PLOMO', NULL, N'PLOMO', N'PLOMO C/NC'),
    (N'CADMIO', NULL, N'CADMIO', N'CADMIO C/NC'),
    (N'ARSÉNICO', NULL, N'ARSÉNICO', N'ARSÉNICO C/NC'),
    (N'MERCURIO', NULL, N'MERCURIO', N'MERCURIO C/NC'),
    (N'COBRE', NULL, N'COBRE', N'COBRE C/NC'),
    (N'ESTAÑO', NULL, N'ESTAÑO', N'ESTAÑO C/NC'),
    (N'HIERRO', NULL, N'HIERRO', N'HIERRO C/NC'),
    (N'ZINC', NULL, N'ZINC', N'ZINC C/NC')
) AS o(nombre, unidad, col_resultado, col_cumplimiento)
ON d.categoria_id = (SELECT categoria_id FROM config.categoria WHERE nombre = N'Metales pesados') AND d.nombre = o.nombre
WHEN NOT MATCHED THEN INSERT (categoria_id, nombre, unidad, columna_resultado, columna_cumplimiento)
    VALUES ((SELECT categoria_id FROM config.categoria WHERE nombre = N'Metales pesados'), o.nombre, o.unidad, o.col_resultado, o.col_cumplimiento);
GO

-- ---------- Micotoxinas ----------
INSERT INTO config.estructura_version (categoria_id, version, vigente)
SELECT c.categoria_id, 1, 1 FROM config.categoria c
WHERE c.nombre = N'Micotoxinas'
  AND NOT EXISTS (SELECT 1 FROM config.estructura_version ev WHERE ev.categoria_id = c.categoria_id);
DECLARE @v_config_micotoxinas INT = (SELECT ev.estructura_version_id FROM config.estructura_version ev
    JOIN config.categoria c ON c.categoria_id = ev.categoria_id WHERE c.nombre = N'Micotoxinas' AND ev.version = 1);
MERGE config.estructura_columna AS d
USING (VALUES
    (N'ID Micotoxinas', 1, 'TEXTO', 1, N'ID_MUESTRA'),
    (N'N° CASO código de muestra', 2, 'TEXTO', 0, N'CODIGO_MUESTRA'),
    (N'F. INGRESO muestreo / solicitud', 3, 'FECHA', 1, N'FECHA_MUESTREO'),
    (N'FECHA ANÁLISIS', 4, 'FECHA', 0, N'FECHA_ANALISIS'),
    (N'NEGOCIO', 5, 'TEXTO', 1, N'NEGOCIO'),
    (N'PLANTA', 6, 'TEXTO', 1, N'PLANTA'),
    (N'LÍNEA', 7, 'TEXTO', 1, N'LINEA'),
    (N'ÁREA', 8, 'TEXTO', 0, NULL),
    (N'PROVEEDOR', 9, 'TEXTO', 0, NULL),
    (N'CÓDIGO LN / SAP del Item', 10, 'TEXTO', 0, N'PRODUCTO_CODIGO'),
    (N'DESCRIPCIÓN', 11, 'TEXTO', 0, N'PRODUCTO_DESCRIPCION'),
    (N'CLASE muestra', 12, 'TEXTO', 1, N'CLASE_MUESTRA'),
    (N'LOTE', 13, 'TEXTO', 0, N'LOTE'),
    (N'FECHA ELABORACIÓN', 14, 'FECHA', 0, NULL),
    (N'FECHA CADUCIDAD', 15, 'FECHA', 0, NULL),
    (N'N° INFORME', 16, 'TEXTO', 0, NULL),
    (N'ANALISTA', 17, 'TEXTO', 0, NULL),
    (N'AFLATOXINA (ppb)', 18, 'NUMERO', 0, NULL),
    (N'AFLATOXINA C/NC', 19, 'CNC', 0, NULL),
    (N'FUMONISINA (ppm)', 20, 'NUMERO', 0, NULL),
    (N'FUMONISINA C/NC', 21, 'CNC', 0, NULL),
    (N'OCRATOXINA (ppb)', 22, 'NUMERO', 0, NULL),
    (N'OCRATOXINA C/NC', 23, 'CNC', 0, NULL),
    (N'TOXINA T2 (ppb)', 24, 'NUMERO', 0, NULL),
    (N'TOXINA T2 C/NC', 25, 'CNC', 0, NULL),
    (N'VOMITOXINA (ppm)', 26, 'NUMERO', 0, NULL),
    (N'VOMITOXINA C/NC', 27, 'CNC', 0, NULL),
    (N'ZEARALENONA (ppb)', 28, 'NUMERO', 0, NULL),
    (N'ZEARALENONA C/NC', 29, 'CNC', 0, NULL),
    (N'OBSERVACIONES', 30, 'TEXTO', 0, NULL),
    (N'Dictamen Final C/NC', 31, 'CNC', 1, N'DICTAMEN_FINAL'),
    (N'Cumplimiento General Micotoxinas', 32, 'TEXTO', 1, NULL)
) AS o(nombre, orden, tipo_dato, obligatoria, rol)
ON d.estructura_version_id = @v_config_micotoxinas AND d.nombre = o.nombre
WHEN NOT MATCHED THEN INSERT (estructura_version_id, nombre, orden, tipo_dato, obligatoria, rol)
    VALUES (@v_config_micotoxinas, o.nombre, o.orden, o.tipo_dato, o.obligatoria, o.rol);
MERGE config.analisis AS d
USING (VALUES
    (N'AFLATOXINA', N'ppb', N'AFLATOXINA (ppb)', N'AFLATOXINA C/NC'),
    (N'FUMONISINA', N'ppm', N'FUMONISINA (ppm)', N'FUMONISINA C/NC'),
    (N'OCRATOXINA', N'ppb', N'OCRATOXINA (ppb)', N'OCRATOXINA C/NC'),
    (N'TOXINA T2', N'ppb', N'TOXINA T2 (ppb)', N'TOXINA T2 C/NC'),
    (N'VOMITOXINA', N'ppm', N'VOMITOXINA (ppm)', N'VOMITOXINA C/NC'),
    (N'ZEARALENONA', N'ppb', N'ZEARALENONA (ppb)', N'ZEARALENONA C/NC')
) AS o(nombre, unidad, col_resultado, col_cumplimiento)
ON d.categoria_id = (SELECT categoria_id FROM config.categoria WHERE nombre = N'Micotoxinas') AND d.nombre = o.nombre
WHEN NOT MATCHED THEN INSERT (categoria_id, nombre, unidad, columna_resultado, columna_cumplimiento)
    VALUES ((SELECT categoria_id FROM config.categoria WHERE nombre = N'Micotoxinas'), o.nombre, o.unidad, o.col_resultado, o.col_cumplimiento);
GO

-- ---------- Microbiología ----------
INSERT INTO config.estructura_version (categoria_id, version, vigente)
SELECT c.categoria_id, 1, 1 FROM config.categoria c
WHERE c.nombre = N'Microbiología'
  AND NOT EXISTS (SELECT 1 FROM config.estructura_version ev WHERE ev.categoria_id = c.categoria_id);
DECLARE @v_config_microbiologia INT = (SELECT ev.estructura_version_id FROM config.estructura_version ev
    JOIN config.categoria c ON c.categoria_id = ev.categoria_id WHERE c.nombre = N'Microbiología' AND ev.version = 1);
MERGE config.estructura_columna AS d
USING (VALUES
    (N'ID Microbiologia', 1, 'TEXTO', 1, N'ID_MUESTRA'),
    (N'N° CASO código de muestra', 2, 'TEXTO', 1, N'CODIGO_MUESTRA'),
    (N'F. INGRESO muestreo / solicitud', 3, 'FECHA', 1, N'FECHA_MUESTREO'),
    (N'FECHA ANÁLISIS', 4, 'FECHA', 0, N'FECHA_ANALISIS'),
    (N'NEGOCIO', 5, 'TEXTO', 1, N'NEGOCIO'),
    (N'PLANTA', 6, 'TEXTO', 1, N'PLANTA'),
    (N'LÍNEA', 7, 'TEXTO', 1, N'LINEA'),
    (N'ÁREA', 8, 'TEXTO', 0, NULL),
    (N'PROVEEDOR', 9, 'TEXTO', 0, NULL),
    (N'CÓDIGO LN / SAP del Item', 10, 'TEXTO', 0, N'PRODUCTO_CODIGO'),
    (N'DESCRIPCIÓN', 11, 'TEXTO', 0, N'PRODUCTO_DESCRIPCION'),
    (N'CLASE muestra', 12, 'TEXTO', 1, N'CLASE_MUESTRA'),
    (N'LOTE', 13, 'TEXTO', 0, N'LOTE'),
    (N'Galpon', 14, 'TEXTO', 0, NULL),
    (N'Edad', 15, 'TEXTO', 0, NULL),
    (N'FECHA ELABORACIÓN', 16, 'FECHA', 0, NULL),
    (N'FECHA CADUCIDAD', 17, 'FECHA', 0, NULL),
    (N'N° INFORME', 18, 'TEXTO', 0, NULL),
    (N'ANALISTA', 19, 'TEXTO', 0, NULL),
    (N'Coliformes totales UFC/g', 20, 'NUMERO', 0, NULL),
    (N'Coliformes totales C/NC', 21, 'CNC', 0, NULL),
    (N'Coliformes fecales UFC/100 ml', 22, 'NUMERO', 0, NULL),
    (N'Coliformes fecales C/NC', 23, 'CNC', 0, NULL),
    (N'E. coli UFC/g', 24, 'NUMERO', 0, NULL),
    (N'E. coli C/NC', 25, 'CNC', 0, NULL),
    (N'Enterobacterias UFC/g', 26, 'NUMERO', 0, NULL),
    (N'Enterobacterias C/NC', 27, 'CNC', 0, NULL),
    (N'Pseudomonas UFC/g', 28, 'NUMERO', 0, NULL),
    (N'Pseudomonas C/NC', 29, 'CNC', 0, NULL),
    (N'Salmonella spp. Ausencia (1) /Presencia (2)', 30, 'TEXTO', 0, NULL),
    (N'Salmonella spp. C/NC', 31, 'CNC', 0, NULL),
    (N'Staphylococcus aureus UFC/g', 32, 'NUMERO', 0, NULL),
    (N'Staphylococcus aureus C/NC', 33, 'CNC', 0, NULL),
    (N'Listeria spp. Ausencia (1) /Presencia (2)', 34, 'TEXTO', 0, NULL),
    (N'Listeria spp. C/NC', 35, 'CNC', 0, NULL),
    (N'Listeria Monocytogenes Ausencia (1) /Presencia (2)', 36, 'TEXTO', 0, NULL),
    (N'Listeria Monocytogenes C/NC', 37, 'CNC', 0, NULL),
    (N'Clostridium Perfringens UFC/g', 38, 'NUMERO', 0, NULL),
    (N'Clostridium Perfringens C/NC', 39, 'CNC', 0, NULL),
    (N'Clostridium Sulfito Reductor UFC/g', 40, 'NUMERO', 0, NULL),
    (N'Clostridium Sulfito Reductor C/NC', 41, 'CNC', 0, NULL),
    (N'Bacilos Cereus UFC/g', 42, 'NUMERO', 0, NULL),
    (N'Bacilos Cereus C/NC', 43, 'CNC', 0, NULL),
    (N'Vibrio cholerae Ausencia (1)/Presencia (2)', 44, 'TEXTO', 0, NULL),
    (N'Vibrio cholerae Ausencia C/NC', 45, 'CNC', 0, NULL),
    (N'Vibrio parahemolíticus Ausencia (1)/Presencia (2)', 46, 'TEXTO', 0, NULL),
    (N'Vibrio parahemolíticus C/NC', 47, 'CNC', 0, NULL),
    (N'Mohos y Levaduras UFC/g', 48, 'NUMERO', 0, NULL),
    (N'Mohos y Levaduras C/NC', 49, 'CNC', 0, NULL),
    (N'Levaduras UFC/g', 50, 'NUMERO', 0, NULL),
    (N'Levaduras C/NC', 51, 'CNC', 0, NULL),
    (N'Bacterias Ácido Lácticas UFC/g', 52, 'NUMERO', 0, NULL),
    (N'Bacterias Ácido Lácticas C/NC', 53, 'CNC', 0, NULL),
    (N'Mesófilos aerobios UFC/g', 54, 'NUMERO', 0, NULL),
    (N'Mesófilos aerobios C/NC', 55, 'CNC', 0, NULL),
    (N'Termófilos aerobios Ausencia (1) /Presencia (2)', 56, 'TEXTO', 0, NULL),
    (N'Termófilos aerobios C/NC', 57, 'CNC', 0, NULL),
    (N'Termófilos anaerobios Ausencia (1) /Presencia (2)', 58, 'TEXTO', 0, NULL),
    (N'Termofilos anaerobios C/NC', 59, 'CNC', 0, NULL),
    (N'Mesófilos aerobios Esterilidad Comercial Ausencia (1) /Presencia (2)', 60, 'TEXTO', 0, NULL),
    (N'Mesófilos aerobios Esterilidad Comercial C/NC', 61, 'CNC', 0, NULL),
    (N'Mesófilos anaerobios Ausencia (1) /Presencia (2)', 62, 'TEXTO', 0, NULL),
    (N'Mesófilos anaerobios C/NC', 63, 'CNC', 0, NULL),
    (N'% Unidades Infladas (37-55°C)', 64, 'TEXTO', 0, NULL),
    (N'pH Inicial', 65, 'TEXTO', 0, NULL),
    (N'pH Desp. Incubación', 66, 'TEXTO', 0, NULL),
    (N'Cloro ppm', 67, 'TEXTO', 0, NULL),
    (N'OBSERVACIONES', 68, 'TEXTO', 0, NULL),
    (N'Dictamen Final C/NC', 69, 'CNC', 1, N'DICTAMEN_FINAL'),
    (N'Días Transcurridos', 70, 'TEXTO', 0, NULL),
    (N'Cumplimiento General Microbiologia', 71, 'TEXTO', 1, NULL)
) AS o(nombre, orden, tipo_dato, obligatoria, rol)
ON d.estructura_version_id = @v_config_microbiologia AND d.nombre = o.nombre
WHEN NOT MATCHED THEN INSERT (estructura_version_id, nombre, orden, tipo_dato, obligatoria, rol)
    VALUES (@v_config_microbiologia, o.nombre, o.orden, o.tipo_dato, o.obligatoria, o.rol);
MERGE config.analisis AS d
USING (VALUES
    (N'Coliformes totales UFC/g', NULL, N'Coliformes totales UFC/g', N'Coliformes totales C/NC'),
    (N'Coliformes fecales UFC/100 ml', NULL, N'Coliformes fecales UFC/100 ml', N'Coliformes fecales C/NC'),
    (N'E. coli UFC/g', NULL, N'E. coli UFC/g', N'E. coli C/NC'),
    (N'Enterobacterias UFC/g', NULL, N'Enterobacterias UFC/g', N'Enterobacterias C/NC'),
    (N'Pseudomonas UFC/g', NULL, N'Pseudomonas UFC/g', N'Pseudomonas C/NC'),
    (N'Salmonella spp. Ausencia (1) /Presencia', N'2', N'Salmonella spp. Ausencia (1) /Presencia (2)', N'Salmonella spp. C/NC'),
    (N'Staphylococcus aureus UFC/g', NULL, N'Staphylococcus aureus UFC/g', N'Staphylococcus aureus C/NC'),
    (N'Listeria spp. Ausencia (1) /Presencia', N'2', N'Listeria spp. Ausencia (1) /Presencia (2)', N'Listeria spp. C/NC'),
    (N'Listeria Monocytogenes Ausencia (1) /Presencia', N'2', N'Listeria Monocytogenes Ausencia (1) /Presencia (2)', N'Listeria Monocytogenes C/NC'),
    (N'Clostridium Perfringens UFC/g', NULL, N'Clostridium Perfringens UFC/g', N'Clostridium Perfringens C/NC'),
    (N'Clostridium Sulfito Reductor UFC/g', NULL, N'Clostridium Sulfito Reductor UFC/g', N'Clostridium Sulfito Reductor C/NC'),
    (N'Bacilos Cereus UFC/g', NULL, N'Bacilos Cereus UFC/g', N'Bacilos Cereus C/NC'),
    (N'Vibrio cholerae Ausencia (1)/Presencia', N'2', N'Vibrio cholerae Ausencia (1)/Presencia (2)', N'Vibrio cholerae Ausencia C/NC'),
    (N'Vibrio parahemolíticus Ausencia (1)/Presencia', N'2', N'Vibrio parahemolíticus Ausencia (1)/Presencia (2)', N'Vibrio parahemolíticus C/NC'),
    (N'Mohos y Levaduras UFC/g', NULL, N'Mohos y Levaduras UFC/g', N'Mohos y Levaduras C/NC'),
    (N'Levaduras UFC/g', NULL, N'Levaduras UFC/g', N'Levaduras C/NC'),
    (N'Bacterias Ácido Lácticas UFC/g', NULL, N'Bacterias Ácido Lácticas UFC/g', N'Bacterias Ácido Lácticas C/NC'),
    (N'Mesófilos aerobios UFC/g', NULL, N'Mesófilos aerobios UFC/g', N'Mesófilos aerobios C/NC'),
    (N'Termófilos aerobios Ausencia (1) /Presencia', N'2', N'Termófilos aerobios Ausencia (1) /Presencia (2)', N'Termófilos aerobios C/NC'),
    (N'Termófilos anaerobios Ausencia (1) /Presencia', N'2', N'Termófilos anaerobios Ausencia (1) /Presencia (2)', N'Termofilos anaerobios C/NC'),
    (N'Mesófilos aerobios Esterilidad Comercial Ausencia (1) /Presencia', N'2', N'Mesófilos aerobios Esterilidad Comercial Ausencia (1) /Presencia (2)', N'Mesófilos aerobios Esterilidad Comercial C/NC'),
    (N'Mesófilos anaerobios Ausencia (1) /Presencia', N'2', N'Mesófilos anaerobios Ausencia (1) /Presencia (2)', N'Mesófilos anaerobios C/NC')
) AS o(nombre, unidad, col_resultado, col_cumplimiento)
ON d.categoria_id = (SELECT categoria_id FROM config.categoria WHERE nombre = N'Microbiología') AND d.nombre = o.nombre
WHEN NOT MATCHED THEN INSERT (categoria_id, nombre, unidad, columna_resultado, columna_cumplimiento)
    VALUES ((SELECT categoria_id FROM config.categoria WHERE nombre = N'Microbiología'), o.nombre, o.unidad, o.col_resultado, o.col_cumplimiento);
GO

-- ---------- Pesticidas ----------
INSERT INTO config.estructura_version (categoria_id, version, vigente)
SELECT c.categoria_id, 1, 1 FROM config.categoria c
WHERE c.nombre = N'Pesticidas'
  AND NOT EXISTS (SELECT 1 FROM config.estructura_version ev WHERE ev.categoria_id = c.categoria_id);
DECLARE @v_config_pesticidas INT = (SELECT ev.estructura_version_id FROM config.estructura_version ev
    JOIN config.categoria c ON c.categoria_id = ev.categoria_id WHERE c.nombre = N'Pesticidas' AND ev.version = 1);
MERGE config.estructura_columna AS d
USING (VALUES
    (N'ID Pesticidas', 1, 'TEXTO', 1, N'ID_MUESTRA'),
    (N'N° CASO código de muestra', 2, 'TEXTO', 1, N'CODIGO_MUESTRA'),
    (N'F. INGRESO muestreo / solicitud', 3, 'FECHA', 1, N'FECHA_MUESTREO'),
    (N'FECHA ENVÍO', 4, 'FECHA', 0, NULL),
    (N'FECHA EMISIÓN INFORME', 5, 'FECHA', 0, NULL),
    (N'NEGOCIO', 6, 'TEXTO', 1, N'NEGOCIO'),
    (N'PLANTA', 7, 'TEXTO', 1, N'PLANTA'),
    (N'LÍNEA', 8, 'TEXTO', 1, N'LINEA'),
    (N'PROVEEDOR', 9, 'TEXTO', 0, NULL),
    (N'CÓDIGO LN / SAP del Item', 10, 'TEXTO', 0, N'PRODUCTO_CODIGO'),
    (N'DESCRIPCIÓN', 11, 'TEXTO', 0, N'PRODUCTO_DESCRIPCION'),
    (N'CLASE muestra', 12, 'TEXTO', 1, N'CLASE_MUESTRA'),
    (N'GRUPO', 13, 'TEXTO', 0, NULL),
    (N'LOTE', 14, 'TEXTO', 0, N'LOTE'),
    (N'FECHA ELABORACIÓN', 15, 'FECHA', 0, NULL),
    (N'FECHA CADUCIDAD', 16, 'FECHA', 0, NULL),
    (N'N° INFORME', 17, 'TEXTO', 0, NULL),
    (N'LABORATORIO', 18, 'TEXTO', 0, NULL),
    (N'CONTROL REALIZADO POR:', 19, 'TEXTO', 1, NULL),
    (N'ORGANOCLORADOS', 20, 'NUMERO', 0, NULL),
    (N'ORGANOCLORADOS C/NC', 21, 'CNC', 0, NULL),
    (N'ORGANOFOSFORADOS', 22, 'NUMERO', 0, NULL),
    (N'ORGANOFOSFORADOS C/NC', 23, 'CNC', 0, NULL),
    (N'CARBAMATOS', 24, 'NUMERO', 0, NULL),
    (N'CARBAMATOS C/NC', 25, 'CNC', 0, NULL),
    (N'PESTICIDAS TOTAL', 26, 'NUMERO', 0, NULL),
    (N'PESTICIDAS TOTAL C/NC', 27, 'CNC', 0, NULL),
    (N'OBSERVACIONES', 28, 'TEXTO', 0, NULL),
    (N'Dictamen Final C/NC', 29, 'CNC', 1, N'DICTAMEN_FINAL'),
    (N'Cumplimiento General Pesticidas', 30, 'TEXTO', 1, NULL)
) AS o(nombre, orden, tipo_dato, obligatoria, rol)
ON d.estructura_version_id = @v_config_pesticidas AND d.nombre = o.nombre
WHEN NOT MATCHED THEN INSERT (estructura_version_id, nombre, orden, tipo_dato, obligatoria, rol)
    VALUES (@v_config_pesticidas, o.nombre, o.orden, o.tipo_dato, o.obligatoria, o.rol);
MERGE config.analisis AS d
USING (VALUES
    (N'ORGANOCLORADOS', NULL, N'ORGANOCLORADOS', N'ORGANOCLORADOS C/NC'),
    (N'ORGANOFOSFORADOS', NULL, N'ORGANOFOSFORADOS', N'ORGANOFOSFORADOS C/NC'),
    (N'CARBAMATOS', NULL, N'CARBAMATOS', N'CARBAMATOS C/NC'),
    (N'PESTICIDAS TOTAL', NULL, N'PESTICIDAS TOTAL', N'PESTICIDAS TOTAL C/NC')
) AS o(nombre, unidad, col_resultado, col_cumplimiento)
ON d.categoria_id = (SELECT categoria_id FROM config.categoria WHERE nombre = N'Pesticidas') AND d.nombre = o.nombre
WHEN NOT MATCHED THEN INSERT (categoria_id, nombre, unidad, columna_resultado, columna_cumplimiento)
    VALUES ((SELECT categoria_id FROM config.categoria WHERE nombre = N'Pesticidas'), o.nombre, o.unidad, o.col_resultado, o.col_cumplimiento);
GO

