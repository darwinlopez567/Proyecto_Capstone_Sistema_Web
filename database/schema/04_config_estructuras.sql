-- 04. Estructuras por categoría (RF-03), con versiones
-- estructura_version : versión de las columnas esperadas de una categoría (borrador o publicada)
-- estructura_columna : cada columna del Excel (orden, tipo, obligatoriedad)
-- analisis           : cada análisis de la categoría y sus columnas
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
-- Publicación de la versión (HU-08 y HU-10): una versión sin fecha de
-- publicación es un borrador que el administrador todavía está editando.
IF COL_LENGTH(N'config.estructura_version', N'publicada_en') IS NULL
    ALTER TABLE config.estructura_version ADD publicada_en DATETIME2(0) NULL;
GO
IF COL_LENGTH(N'config.estructura_version', N'publicada_por') IS NULL
    ALTER TABLE config.estructura_version ADD publicada_por INT NULL;
GO
IF COL_LENGTH(N'config.estructura_version', N'descripcion') IS NULL
    ALTER TABLE config.estructura_version ADD descripcion NVARCHAR(300) NULL;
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
-- Nombre de la columna en la vista de Power BI (ej. Danofloxacina_C_NC).
IF COL_LENGTH(N'config.estructura_columna', N'nombre_powerbi') IS NULL
    ALTER TABLE config.estructura_columna ADD nombre_powerbi NVARCHAR(128) NULL;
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
-- Análisis de patógenos, para su indicador. Los más comunes quedan marcados al crear la columna.
IF COL_LENGTH(N'config.analisis', N'es_patogeno') IS NULL
BEGIN
    ALTER TABLE config.analisis ADD es_patogeno BIT NOT NULL CONSTRAINT DF_analisis_patogeno DEFAULT 0;
    EXEC(N'UPDATE config.analisis SET es_patogeno = 1
        WHERE nombre LIKE N''%salmonella%'' OR nombre LIKE N''%listeria%'' OR nombre LIKE N''%monocytogenes%''
            OR nombre LIKE N''%e. coli%'' OR nombre LIKE N''%e.coli%'' OR nombre LIKE N''%escherichia%''');
END;
GO
