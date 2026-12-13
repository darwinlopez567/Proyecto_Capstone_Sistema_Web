-- =============================================================
-- 03. Catálogos (config): negocios, plantas, líneas, categorías y productos
--     Se administran desde la interfaz (HU-41, RNF-09).
-- =============================================================
USE CalidadPronaca;
GO
IF OBJECT_ID(N'config.negocio', N'U') IS NULL
CREATE TABLE config.negocio (
    negocio_id   INT IDENTITY(1,1) CONSTRAINT PK_negocio PRIMARY KEY,
    nombre       NVARCHAR(100) NOT NULL CONSTRAINT UQ_negocio_nombre UNIQUE,
    activo       BIT NOT NULL CONSTRAINT DF_negocio_activo DEFAULT 1,
    creado_en    DATETIME2(0) NOT NULL CONSTRAINT DF_negocio_creado DEFAULT SYSDATETIME()
);
GO
IF OBJECT_ID(N'config.planta', N'U') IS NULL
CREATE TABLE config.planta (
    planta_id    INT IDENTITY(1,1) CONSTRAINT PK_planta PRIMARY KEY,
    negocio_id   INT NOT NULL CONSTRAINT FK_planta_negocio REFERENCES config.negocio(negocio_id),
    codigo       VARCHAR(10) NOT NULL CONSTRAINT UQ_planta_codigo UNIQUE,
    nombre       NVARCHAR(100) NOT NULL CONSTRAINT UQ_planta_nombre UNIQUE,
    activo       BIT NOT NULL CONSTRAINT DF_planta_activo DEFAULT 1,
    creado_en    DATETIME2(0) NOT NULL CONSTRAINT DF_planta_creado DEFAULT SYSDATETIME()
);
GO
IF OBJECT_ID(N'config.linea', N'U') IS NULL
CREATE TABLE config.linea (
    linea_id     INT IDENTITY(1,1) CONSTRAINT PK_linea PRIMARY KEY,
    planta_id    INT NOT NULL CONSTRAINT FK_linea_planta REFERENCES config.planta(planta_id),
    nombre       NVARCHAR(100) NOT NULL,
    activo       BIT NOT NULL CONSTRAINT DF_linea_activo DEFAULT 1,
    CONSTRAINT UQ_linea_planta_nombre UNIQUE (planta_id, nombre)
);
GO
IF OBJECT_ID(N'config.categoria', N'U') IS NULL
CREATE TABLE config.categoria (
    categoria_id  INT IDENTITY(1,1) CONSTRAINT PK_categoria PRIMARY KEY,
    nombre        NVARCHAR(100) NOT NULL CONSTRAINT UQ_categoria_nombre UNIQUE,
    frecuencia    VARCHAR(10) NOT NULL CONSTRAINT DF_categoria_frec DEFAULT 'SEMANAL'
                  CONSTRAINT CK_categoria_frec CHECK (frecuencia IN ('SEMANAL', 'EVENTUAL')),
    dia_limite    TINYINT NULL CONSTRAINT CK_categoria_dia CHECK (dia_limite BETWEEN 1 AND 7),
    activo        BIT NOT NULL CONSTRAINT DF_categoria_activo DEFAULT 1,
    creado_en     DATETIME2(0) NOT NULL CONSTRAINT DF_categoria_creado DEFAULT SYSDATETIME()
);
GO
-- Qué categorías entrega cada planta (base del semáforo de entregas).
IF OBJECT_ID(N'config.planta_categoria', N'U') IS NULL
CREATE TABLE config.planta_categoria (
    planta_id     INT NOT NULL CONSTRAINT FK_pc_planta REFERENCES config.planta(planta_id),
    categoria_id  INT NOT NULL CONSTRAINT FK_pc_categoria REFERENCES config.categoria(categoria_id),
    CONSTRAINT PK_planta_categoria PRIMARY KEY (planta_id, categoria_id)
);
GO
IF OBJECT_ID(N'config.producto', N'U') IS NULL
CREATE TABLE config.producto (
    producto_id  INT IDENTITY(1,1) CONSTRAINT PK_producto PRIMARY KEY,
    codigo_sap   VARCHAR(30) NOT NULL CONSTRAINT UQ_producto_codigo UNIQUE,
    descripcion  NVARCHAR(200) NOT NULL,
    activo       BIT NOT NULL CONSTRAINT DF_producto_activo DEFAULT 1
);
GO
