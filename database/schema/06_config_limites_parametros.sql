-- =============================================================
-- 06. Tabla de límites, meta de cumplimiento y parámetros del sistema
--     limite : límite de cada análisis (opcionalmente por producto);
--              lo usa la regla de coherencia del cumplimiento C/NC.
--     meta_cumplimiento : meta única del 100 % (dato inicial, sin pantalla).
--     parametro : valores configurables (retención, días de gracia, etc.).
-- =============================================================
USE CalidadPronaca;
GO
IF OBJECT_ID(N'config.limite', N'U') IS NULL
CREATE TABLE config.limite (
    limite_id      INT IDENTITY(1,1) CONSTRAINT PK_limite PRIMARY KEY,
    analisis_id    INT NOT NULL CONSTRAINT FK_limite_analisis REFERENCES config.analisis(analisis_id),
    producto_id    INT NULL CONSTRAINT FK_limite_producto REFERENCES config.producto(producto_id),
    valor_minimo   DECIMAL(18,6) NULL,
    valor_maximo   DECIMAL(18,6) NULL,
    valor_texto    NVARCHAR(100) NULL,
    unidad         NVARCHAR(20) NULL,
    vigente_desde  DATE NOT NULL CONSTRAINT DF_limite_desde DEFAULT '2019-01-01',
    vigente_hasta  DATE NULL,
    CONSTRAINT CK_limite_valor CHECK (valor_minimo IS NOT NULL OR valor_maximo IS NOT NULL OR valor_texto IS NOT NULL),
    CONSTRAINT CK_limite_rango CHECK (valor_minimo IS NULL OR valor_maximo IS NULL OR valor_minimo <= valor_maximo)
);
GO
IF OBJECT_ID(N'config.meta_cumplimiento', N'U') IS NULL
CREATE TABLE config.meta_cumplimiento (
    meta_id      INT IDENTITY(1,1) CONSTRAINT PK_meta PRIMARY KEY,
    nombre       NVARCHAR(100) NOT NULL,
    porcentaje   DECIMAL(5,2) NOT NULL CONSTRAINT CK_meta_pct CHECK (porcentaje BETWEEN 0 AND 100)
);
GO
IF OBJECT_ID(N'config.parametro', N'U') IS NULL
CREATE TABLE config.parametro (
    clave        VARCHAR(60) NOT NULL CONSTRAINT PK_parametro PRIMARY KEY,
    valor        NVARCHAR(500) NOT NULL,
    descripcion  NVARCHAR(300) NULL
);
GO
