-- 03. Catálogos (config): negocios, plantas, líneas, clases de muestra,
-- tipos de granja, categorías y productos.
-- Basados en las dimensiones del modelo de julio (Dim_Negocio, Dim_Planta,
-- Dim_Linea, Dim_Clase_Muestra, Dim_TipoGranja).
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
    nombre       NVARCHAR(100) NOT NULL CONSTRAINT UQ_planta_nombre UNIQUE,
    activo       BIT NOT NULL CONSTRAINT DF_planta_activo DEFAULT 1,
    creado_en    DATETIME2(0) NOT NULL CONSTRAINT DF_planta_creado DEFAULT SYSDATETIME()
);
GO
IF OBJECT_ID(N'config.linea', N'U') IS NULL
CREATE TABLE config.linea (
    linea_id     INT IDENTITY(1,1) CONSTRAINT PK_linea PRIMARY KEY,
    nombre       NVARCHAR(100) NOT NULL CONSTRAINT UQ_linea_nombre UNIQUE,
    activo       BIT NOT NULL CONSTRAINT DF_linea_activo DEFAULT 1
);
GO
IF OBJECT_ID(N'config.clase_muestra', N'U') IS NULL
CREATE TABLE config.clase_muestra (
    clase_muestra_id INT IDENTITY(1,1) CONSTRAINT PK_clase_muestra PRIMARY KEY,
    nombre           NVARCHAR(25) NOT NULL CONSTRAINT UQ_clase_muestra_nombre UNIQUE,
    activo           BIT NOT NULL CONSTRAINT DF_clase_muestra_activo DEFAULT 1
);
GO
IF OBJECT_ID(N'config.tipo_granja', N'U') IS NULL
CREATE TABLE config.tipo_granja (
    tipo_granja_id INT IDENTITY(1,1) CONSTRAINT PK_tipo_granja PRIMARY KEY,
    nombre         NVARCHAR(20) NOT NULL CONSTRAINT UQ_tipo_granja_nombre UNIQUE
);
GO
IF OBJECT_ID(N'config.categoria', N'U') IS NULL
CREATE TABLE config.categoria (
    categoria_id  INT IDENTITY(1,1) CONSTRAINT PK_categoria PRIMARY KEY,
    nombre        NVARCHAR(100) NOT NULL CONSTRAINT UQ_categoria_nombre UNIQUE,
    -- CUMPLIMIENTO: análisis con C/NC (Antibióticos, Micotoxinas...).
    -- INDICADOR: índices numéricos semanales o mensuales (Índices de calidad y de costos).
    tipo          VARCHAR(15) NOT NULL CONSTRAINT DF_categoria_tipo DEFAULT 'CUMPLIMIENTO'
                  CONSTRAINT CK_categoria_tipo CHECK (tipo IN ('CUMPLIMIENTO', 'INDICADOR')),
    frecuencia    VARCHAR(10) NOT NULL CONSTRAINT DF_categoria_frec DEFAULT 'SEMANAL'
                  CONSTRAINT CK_categoria_frec CHECK (frecuencia IN ('SEMANAL', 'MENSUAL', 'EVENTUAL')),
    dia_limite    TINYINT NULL CONSTRAINT CK_categoria_dia CHECK (dia_limite BETWEEN 1 AND 7),
    activo        BIT NOT NULL CONSTRAINT DF_categoria_activo DEFAULT 1,
    creado_en     DATETIME2(0) NOT NULL CONSTRAINT DF_categoria_creado DEFAULT SYSDATETIME()
);
GO
-- Nombre de la vista de la categoría para el tablero de Power BI (ej. Antibioticos).
IF COL_LENGTH(N'config.categoria', N'vista_powerbi') IS NULL
    ALTER TABLE config.categoria ADD vista_powerbi NVARCHAR(128) NULL;
GO
-- Plazo de entrega: el día límite semanal puede ser de la misma semana del periodo o de la siguiente;
-- el mensual es un día del mes siguiente.
IF COL_LENGTH(N'config.categoria', N'dia_limite_mes') IS NULL
    ALTER TABLE config.categoria ADD
        limite_misma_semana BIT NOT NULL CONSTRAINT DF_categoria_misma_semana DEFAULT 0,
        dia_limite_mes TINYINT NULL CONSTRAINT CK_categoria_dia_mes CHECK (dia_limite_mes BETWEEN 1 AND 31);
GO
-- Qué categorías entrega cada planta (base del semáforo de entregas).
IF OBJECT_ID(N'config.planta_categoria', N'U') IS NULL
CREATE TABLE config.planta_categoria (
    planta_id     INT NOT NULL CONSTRAINT FK_pc_planta REFERENCES config.planta(planta_id),
    categoria_id  INT NOT NULL CONSTRAINT FK_pc_categoria REFERENCES config.categoria(categoria_id),
    CONSTRAINT PK_planta_categoria PRIMARY KEY (planta_id, categoria_id)
);
GO
-- Excepción de la planta a la regla general de la categoría. Con frecuencia NULL se usa la regla general.
IF COL_LENGTH(N'config.planta_categoria', N'frecuencia') IS NULL
    ALTER TABLE config.planta_categoria ADD
        frecuencia VARCHAR(10) NULL
            CONSTRAINT CK_pc_frec CHECK (frecuencia IN ('SEMANAL', 'MENSUAL', 'EVENTUAL')),
        dia_limite TINYINT NULL CONSTRAINT CK_pc_dia CHECK (dia_limite BETWEEN 1 AND 7),
        limite_misma_semana BIT NOT NULL CONSTRAINT DF_pc_misma_semana DEFAULT 0,
        dia_limite_mes TINYINT NULL CONSTRAINT CK_pc_dia_mes CHECK (dia_limite_mes BETWEEN 1 AND 31);
GO
IF OBJECT_ID(N'config.producto', N'U') IS NULL
CREATE TABLE config.producto (
    producto_id  INT IDENTITY(1,1) CONSTRAINT PK_producto PRIMARY KEY,
    codigo_sap   VARCHAR(30) NOT NULL CONSTRAINT UQ_producto_codigo UNIQUE,
    descripcion  NVARCHAR(200) NOT NULL,
    activo       BIT NOT NULL CONSTRAINT DF_producto_activo DEFAULT 1
);
GO
