-- =============================================================
-- 02. Esquemas del sistema
--   crudo     : el dato tal como llegó (archivos, cargas, filas y errores)
--   depurado  : datos validados y transformados (lo leen los gráficos y Power BI)
--   config    : catálogos, estructuras, reglas, límites y parámetros
--   auditoria : bitácora de acciones (solo inserción)
-- =============================================================
USE CalidadPronaca;
GO
IF SCHEMA_ID(N'crudo') IS NULL EXEC(N'CREATE SCHEMA crudo');
IF SCHEMA_ID(N'depurado') IS NULL EXEC(N'CREATE SCHEMA depurado');
IF SCHEMA_ID(N'config') IS NULL EXEC(N'CREATE SCHEMA config');
IF SCHEMA_ID(N'auditoria') IS NULL EXEC(N'CREATE SCHEMA auditoria');
GO
