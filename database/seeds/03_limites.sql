-- =============================================================
-- Datos iniciales de PRUEBA: tabla de límites de Micotoxinas.
-- Valores máximos de referencia para pruebas; no son límites oficiales
-- de la empresa. Los usa la regla de coherencia del cumplimiento C/NC.
-- =============================================================
USE CalidadPronaca;
GO
INSERT INTO config.limite (analisis_id, valor_maximo, unidad)
SELECT a.analisis_id, o.maximo, a.unidad
FROM (VALUES
    (N'AFLATOXINA', 20), (N'FUMONISINA', 5), (N'OCRATOXINA', 5),
    (N'TOXINA T2', 100), (N'VOMITOXINA', 1), (N'ZEARALENONA', 100)
) AS o(nombre, maximo)
JOIN config.analisis a ON a.nombre = o.nombre
JOIN config.categoria c ON c.categoria_id = a.categoria_id AND c.nombre = N'Micotoxinas'
WHERE NOT EXISTS (SELECT 1 FROM config.limite l WHERE l.analisis_id = a.analisis_id AND l.producto_id IS NULL);
GO
