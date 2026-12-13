-- =============================================================
-- 01. Crea la base de datos del Sistema de Calidad PRONACA
-- =============================================================
IF DB_ID(N'CalidadPronaca') IS NULL
    CREATE DATABASE CalidadPronaca COLLATE Modern_Spanish_CI_AS;
GO
