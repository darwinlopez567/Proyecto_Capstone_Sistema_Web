-- Datos iniciales: catálogos del modelo dimensional de julio
-- (negocios, plantas, líneas, clases de muestra y tipos de granja)
-- y las categorías de análisis e indicadores.
USE CalidadPronaca;
GO
MERGE config.negocio AS d
USING (VALUES
    (N'Consumo Ecuador'), (N'Nutrición, genética y capacidades técnicas'),
    (N'Internacionales'), (N'Consumo Panamá')
) AS o(nombre)
ON d.nombre = o.nombre
WHEN NOT MATCHED THEN INSERT (nombre) VALUES (o.nombre);
GO
MERGE config.planta AS d
USING (VALUES
    (N'Maquila Arroz'), (N'Aves Santo Domingo'), (N'Aves Bucay'), (N'Conservas Puembo'),
    (N'Maquila Conservas'), (N'Cerdos Santo Domingo'), (N'Embutidos Pifo'), (N'Embutidos Guayaquil'),
    (N'Embutidos Cuenca'), (N'Maquila Embutidos'), (N'Congelados Pifo'), (N'Maquila Productos del Mar'),
    (N'Mascotas Puembo'), (N'Mascotas Durán'), (N'Maquila Mascotas'), (N'Aves Yaruquí'),
    (N'Huevos Tambillo'), (N'Huevos Carcelén'), (N'ABA Tambillo'), (N'ABA Quevedo'),
    (N'ABA Durán'), (N'ABA Puembo'), (N'Maquila Palmito'), (N'Palmito Santo Domingo'),
    (N'ABA Panamá'), (N'Clasificadora Amador')
) AS o(nombre)
ON d.nombre = o.nombre
WHEN NOT MATCHED THEN INSERT (nombre) VALUES (o.nombre);
GO
MERGE config.linea AS d
USING (VALUES
    (N'Arroz'), (N'Aves'), (N'Conservas'), (N'Cerdos'), (N'Embutidos'), (N'Congelados'),
    (N'Platos Listos'), (N'Pescados y Mariscos'), (N'Mascotas'), (N'Pavos'), (N'Reses'),
    (N'Carne Reconstituída'), (N'Huevos'), (N'Nutrición y salud animal Ecuador'), (N'Palmito'),
    (N'Natural Heaven'), (N'Nutrición y salud animal Panamá'), (N'Genética avícola Ecuador'),
    (N'Exportaciones Proteína'), (N'Huevos Comerciales'), (N'Pavos y Huevos'), (N'Cordero')
) AS o(nombre)
ON d.nombre = o.nombre
WHEN NOT MATCHED THEN INSERT (nombre) VALUES (o.nombre);
GO
MERGE config.clase_muestra AS d
USING (VALUES
    (N'MP'), (N'PP'), (N'PT'), (N'A1'), (N'A2'), (N'A3'), (N'A4'), (N'Agua'), (N'Agua Enjuague'),
    (N'Aire'), (N'Gente'), (N'Línea'), (N'ME'), (N'Biomapa'), (N'Comedor'), (N'MASA')
) AS o(nombre)
ON d.nombre = o.nombre
WHEN NOT MATCHED THEN INSERT (nombre) VALUES (o.nombre);
GO
MERGE config.tipo_granja AS d
USING (VALUES (N'PROPIA'), (N'PAC')) AS o(nombre)
ON d.nombre = o.nombre
WHEN NOT MATCHED THEN INSERT (nombre) VALUES (o.nombre);
GO
MERGE config.categoria AS d
USING (VALUES
    (N'Antibióticos',       'CUMPLIMIENTO', 'SEMANAL',  5, NULL),
    (N'Físico-químico',     'CUMPLIMIENTO', 'SEMANAL',  5, NULL),
    (N'Metales pesados',    'CUMPLIMIENTO', 'EVENTUAL', NULL, NULL),
    (N'Micotoxinas',        'CUMPLIMIENTO', 'SEMANAL',  5, NULL),
    (N'Microbiología',      'CUMPLIMIENTO', 'SEMANAL',  5, NULL),
    (N'Pesticidas',         'CUMPLIMIENTO', 'EVENTUAL', NULL, NULL),
    (N'Índices de calidad', 'INDICADOR',    'SEMANAL',  1, NULL),
    (N'Índices de costos',  'INDICADOR',    'MENSUAL',  NULL, 5)
) AS o(nombre, tipo, frecuencia, dia_limite, dia_limite_mes)
ON d.nombre = o.nombre
WHEN NOT MATCHED THEN INSERT (nombre, tipo, frecuencia, dia_limite, dia_limite_mes)
    VALUES (o.nombre, o.tipo, o.frecuencia, o.dia_limite, o.dia_limite_mes);
GO
-- Datos de prueba: plantas que entregan cada categoría de análisis.
INSERT INTO config.planta_categoria (planta_id, categoria_id)
SELECT p.planta_id, c.categoria_id
FROM config.planta p
CROSS JOIN config.categoria c
WHERE p.nombre IN (N'ABA Puembo', N'ABA Durán', N'Aves Bucay', N'Aves Santo Domingo',
                   N'Aves Yaruquí', N'Embutidos Pifo')
  AND NOT EXISTS (SELECT 1 FROM config.planta_categoria x
                  WHERE x.planta_id = p.planta_id AND x.categoria_id = c.categoria_id);
GO
-- Los índices llegan en un solo Excel con todas las plantas.
INSERT INTO config.planta_categoria (planta_id, categoria_id)
SELECT p.planta_id, c.categoria_id
FROM config.planta p
CROSS JOIN config.categoria c
WHERE c.tipo = 'INDICADOR' AND p.activo = 1
  AND NOT EXISTS (SELECT 1 FROM config.planta_categoria x
                  WHERE x.planta_id = p.planta_id AND x.categoria_id = c.categoria_id);
GO
