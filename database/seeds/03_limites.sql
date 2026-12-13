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
    (N'Aflatoxina', 20), (N'Fumonisina', 5), (N'Ocratoxina', 5),
    (N'Toxina T2', 100), (N'Vomitoxina', 1), (N'Zearalenona', 100)
) AS o(nombre, maximo)
JOIN config.analisis a ON a.nombre = o.nombre
JOIN config.categoria c ON c.categoria_id = a.categoria_id AND c.nombre = N'Micotoxinas'
WHERE NOT EXISTS (SELECT 1 FROM config.limite l WHERE l.analisis_id = a.analisis_id AND l.producto_id IS NULL);
GO
