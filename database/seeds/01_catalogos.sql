-- =============================================================
-- Datos iniciales de PRUEBA: negocios, plantas, líneas y categorías.
-- No son datos reales de la empresa.
-- =============================================================
USE CalidadPronaca;
GO
MERGE config.negocio AS d
USING (VALUES (N'Alimento balanceado'), (N'Aves'), (N'Embutidos')) AS o(nombre)
ON d.nombre = o.nombre
WHEN NOT MATCHED THEN INSERT (nombre) VALUES (o.nombre);
GO
MERGE config.planta AS d
USING (VALUES
    ('PU', N'ABA Puembo',          N'Alimento balanceado'),
    ('DU', N'ABA Durán',           N'Alimento balanceado'),
    ('BC', N'Aves Bucay',          N'Aves'),
    ('SD', N'Aves Santo Domingo',  N'Aves'),
    ('YA', N'Aves Yaruquí',        N'Aves'),
    ('EP', N'Embutidos Pifo',      N'Embutidos')
) AS o(codigo, nombre, negocio)
ON d.codigo = o.codigo
WHEN NOT MATCHED THEN
    INSERT (negocio_id, codigo, nombre)
    VALUES ((SELECT negocio_id FROM config.negocio WHERE nombre = o.negocio), o.codigo, o.nombre);
GO
MERGE config.linea AS d
USING (VALUES
    ('PU', N'Pellet'), ('PU', N'Harina'),
    ('DU', N'Pellet'), ('DU', N'Harina'),
    ('BC', N'Faenamiento'), ('SD', N'Faenamiento'), ('YA', N'Faenamiento'),
    ('EP', N'Embutidos cocidos'), ('EP', N'Embutidos madurados')
) AS o(planta, nombre)
ON d.nombre = o.nombre AND d.planta_id = (SELECT planta_id FROM config.planta WHERE codigo = o.planta)
WHEN NOT MATCHED THEN
    INSERT (planta_id, nombre)
    VALUES ((SELECT planta_id FROM config.planta WHERE codigo = o.planta), o.nombre);
GO
MERGE config.categoria AS d
USING (VALUES
    (N'Antibióticos', 'SEMANAL', 5),
    (N'Físico-químico', 'SEMANAL', 5),
    (N'Metales pesados', 'EVENTUAL', NULL),
    (N'Micotoxinas', 'SEMANAL', 5),
    (N'Microbiología', 'SEMANAL', 5),
    (N'Pesticidas', 'EVENTUAL', NULL)
) AS o(nombre, frecuencia, dia_limite)
ON d.nombre = o.nombre
WHEN NOT MATCHED THEN INSERT (nombre, frecuencia, dia_limite) VALUES (o.nombre, o.frecuencia, o.dia_limite);
GO
-- Todas las plantas entregan todas las categorías (datos de prueba).
INSERT INTO config.planta_categoria (planta_id, categoria_id)
SELECT p.planta_id, c.categoria_id
FROM config.planta p CROSS JOIN config.categoria c
WHERE NOT EXISTS (SELECT 1 FROM config.planta_categoria x
                  WHERE x.planta_id = p.planta_id AND x.categoria_id = c.categoria_id);
GO
