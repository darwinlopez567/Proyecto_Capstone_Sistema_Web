-- 05. Reglas de validación configurables (RF-04)
-- El tipo de regla está programado en el código (motor de reglas);
-- aquí solo se guarda la configuración: columnas y parámetros en JSON.
USE CalidadPronaca;
GO
IF OBJECT_ID(N'config.regla_version', N'U') IS NULL
CREATE TABLE config.regla_version (
    regla_version_id INT IDENTITY(1,1) CONSTRAINT PK_regla_version PRIMARY KEY,
    categoria_id     INT NOT NULL CONSTRAINT FK_rv_categoria REFERENCES config.categoria(categoria_id),
    version          INT NOT NULL,
    vigente          BIT NOT NULL CONSTRAINT DF_rv_vigente DEFAULT 0,
    descripcion      NVARCHAR(300) NULL,
    creado_por       INT NULL,
    creado_en        DATETIME2(0) NOT NULL CONSTRAINT DF_rv_creado DEFAULT SYSDATETIME(),
    CONSTRAINT UQ_rv_categoria_version UNIQUE (categoria_id, version)
);
GO
-- Publicación de la versión de reglas: sin fecha de publicación es un borrador.
IF COL_LENGTH(N'config.regla_version', N'publicada_en') IS NULL
    ALTER TABLE config.regla_version ADD publicada_en DATETIME2(0) NULL;
GO
IF COL_LENGTH(N'config.regla_version', N'publicada_por') IS NULL
    ALTER TABLE config.regla_version ADD publicada_por INT NULL;
GO
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'UX_rv_vigente')
    CREATE UNIQUE INDEX UX_rv_vigente ON config.regla_version(categoria_id) WHERE vigente = 1;
GO
IF OBJECT_ID(N'config.regla', N'U') IS NULL
CREATE TABLE config.regla (
    regla_id         INT IDENTITY(1,1) CONSTRAINT PK_regla PRIMARY KEY,
    regla_version_id INT NOT NULL CONSTRAINT FK_regla_version REFERENCES config.regla_version(regla_version_id),
    tipo             VARCHAR(40) NOT NULL,
    columnas         NVARCHAR(MAX) NOT NULL CONSTRAINT CK_regla_columnas CHECK (ISJSON(columnas) = 1),
    parametros       NVARCHAR(MAX) NOT NULL CONSTRAINT DF_regla_param DEFAULT N'{}'
                     CONSTRAINT CK_regla_param CHECK (ISJSON(parametros) = 1),
    severidad        VARCHAR(12) NOT NULL CONSTRAINT CK_regla_sev CHECK (severidad IN ('ERROR', 'ADVERTENCIA')),
    mensaje          NVARCHAR(300) NOT NULL,
    activa           BIT NOT NULL CONSTRAINT DF_regla_activa DEFAULT 1
);
GO
-- La regla de coherencia con la tabla de límites se quitó del sistema.
UPDATE config.regla SET activa = 0 WHERE tipo = 'coherencia_cumplimiento' AND activa = 1;
GO
