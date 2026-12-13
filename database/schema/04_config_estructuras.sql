-- =============================================================
-- 04. Estructuras por categoría (RF-03), con versiones
--     estructura_version : versión de las columnas esperadas de una categoría
--     estructura_columna : cada columna del Excel (orden, tipo, obligatoriedad)
--     analisis           : cada análisis de la categoría y sus columnas
--                          de resultado y de cumplimiento C/NC
-- =============================================================
USE CalidadPronaca;
GO
IF OBJECT_ID(N'config.estructura_version', N'U') IS NULL
CREATE TABLE config.estructura_version (
    estructura_version_id INT IDENTITY(1,1) CONSTRAINT PK_estructura_version PRIMARY KEY,
    categoria_id   INT NOT NULL CONSTRAINT FK_ev_categoria REFERENCES config.categoria(categoria_id),
    version        INT NOT NULL,
    vigente        BIT NOT NULL CONSTRAINT DF_ev_vigente DEFAULT 0,
    nombre_hoja    NVARCHAR(100) NULL,
    fila_encabezado INT NOT NULL CONSTRAINT DF_ev_fila DEFAULT 1,
    creado_por     INT NULL,
    creado_en      DATETIME2(0) NOT NULL CONSTRAINT DF_ev_creado DEFAULT SYSDATETIME(),
    CONSTRAINT UQ_ev_categoria_version UNIQUE (categoria_id, version)
);
GO
-- Solo una versión vigente por categoría.
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'UX_ev_vigente')
    CREATE UNIQUE INDEX UX_ev_vigente ON config.estructura_version(categoria_id) WHERE vigente = 1;
GO
IF OBJECT_ID(N'config.estructura_columna', N'U') IS NULL
CREATE TABLE config.estructura_columna (
    estructura_columna_id INT IDENTITY(1,1) CONSTRAINT PK_estructura_columna PRIMARY KEY,
    estructura_version_id INT NOT NULL
        CONSTRAINT FK_ec_version REFERENCES config.estructura_version(estructura_version_id),
    nombre        NVARCHAR(150) NOT NULL,
    orden         INT NOT NULL,
    tipo_dato     VARCHAR(10) NOT NULL
                  CONSTRAINT CK_ec_tipo CHECK (tipo_dato IN ('TEXTO', 'NUMERO', 'FECHA', 'CNC')),
    obligatoria   BIT NOT NULL CONSTRAINT DF_ec_oblig DEFAULT 0,
    -- Rol de la columna al girar a formato largo (PLANTA, LINEA, PRODUCTO, FECHA_MUESTREO...).
    rol           VARCHAR(30) NULL,
    CONSTRAINT UQ_ec_version_nombre UNIQUE (estructura_version_id, nombre)
);
GO
IF OBJECT_ID(N'config.analisis', N'U') IS NULL
CREATE TABLE config.analisis (
    analisis_id          INT IDENTITY(1,1) CONSTRAINT PK_analisis PRIMARY KEY,
    categoria_id         INT NOT NULL CONSTRAINT FK_analisis_categoria REFERENCES config.categoria(categoria_id),
    nombre               NVARCHAR(100) NOT NULL,
    unidad               NVARCHAR(20) NULL,
    columna_resultado    NVARCHAR(150) NULL,
    columna_cumplimiento NVARCHAR(150) NULL,   -- NULL en categorías de tipo INDICADOR
    activo               BIT NOT NULL CONSTRAINT DF_analisis_activo DEFAULT 1,
    CONSTRAINT UQ_analisis_categoria_nombre UNIQUE (categoria_id, nombre)
);
GO
