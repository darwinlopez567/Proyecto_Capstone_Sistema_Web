-- Script completo de la base CalidadPronaca (esquemas, tablas, vistas para Power BI y datos iniciales).
-- Las tablas de usuarios y sesiones (esquema dbo) las crea el sistema web al iniciar (python manage.py migrate).
SET ANSI_NULLS ON;
SET QUOTED_IDENTIFIER ON;
GO

-- Archivo: database/schema/01_crear_base.sql
-- 01. Crea la base de datos del Sistema de Calidad PRONACA
IF DB_ID(N'CalidadPronaca') IS NULL
    CREATE DATABASE CalidadPronaca COLLATE Modern_Spanish_CI_AS;
GO

GO

-- Archivo: database/schema/02_esquemas.sql
-- 02. Esquemas del sistema
-- crudo     : el dato tal como llegó (archivos, cargas, filas y errores)
-- depurado  : datos validados y transformados (lo leen los gráficos y Power BI)
-- config    : catálogos, estructuras, reglas, límites y parámetros
-- auditoria : bitácora de acciones (solo inserción)
USE CalidadPronaca;
GO
IF SCHEMA_ID(N'crudo') IS NULL EXEC(N'CREATE SCHEMA crudo');
IF SCHEMA_ID(N'depurado') IS NULL EXEC(N'CREATE SCHEMA depurado');
IF SCHEMA_ID(N'config') IS NULL EXEC(N'CREATE SCHEMA config');
IF SCHEMA_ID(N'auditoria') IS NULL EXEC(N'CREATE SCHEMA auditoria');
GO

GO

-- Archivo: database/schema/03_config_catalogos.sql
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

GO

-- Archivo: database/schema/04_config_estructuras.sql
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

GO

-- Archivo: database/schema/05_config_reglas.sql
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

GO

-- Archivo: database/schema/06_config_limites_parametros.sql
-- 06. Tabla de límites, meta de cumplimiento y parámetros del sistema
-- limite : límite de cada análisis (opcionalmente por producto);
-- lo usa la regla de coherencia del cumplimiento C/NC.
-- meta_cumplimiento : meta única del 100 % (dato inicial, sin pantalla).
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

GO

-- Archivo: database/schema/07_crudo.sql
-- 07. Esquema crudo: lo que llegó, tal como llegó (la "L" de ELT)
-- archivo          : archivos originales y de errores (en la BD, no en disco)
-- carga            : cada carga de una planta/categoría/periodo y su estado
-- fila             : cada fila del Excel guardada como JSON, sin transformar
USE CalidadPronaca;
GO
IF OBJECT_ID(N'crudo.archivo', N'U') IS NULL
CREATE TABLE crudo.archivo (
    archivo_id    INT IDENTITY(1,1) CONSTRAINT PK_archivo PRIMARY KEY,
    nombre        NVARCHAR(255) NOT NULL,
    tipo_contenido VARCHAR(100) NOT NULL,
    tamano_bytes  BIGINT NOT NULL,
    hash_sha256   CHAR(64) NOT NULL,
    contenido     VARBINARY(MAX) NOT NULL,
    creado_en     DATETIME2(0) NOT NULL CONSTRAINT DF_archivo_creado DEFAULT SYSDATETIME()
);
GO
IF OBJECT_ID(N'crudo.carga', N'U') IS NULL
CREATE TABLE crudo.carga (
    carga_id              INT IDENTITY(1,1) CONSTRAINT PK_carga PRIMARY KEY,
    planta_id             INT NOT NULL CONSTRAINT FK_carga_planta REFERENCES config.planta(planta_id),
    categoria_id          INT NOT NULL CONSTRAINT FK_carga_categoria REFERENCES config.categoria(categoria_id),
    periodo_inicio        DATE NOT NULL,
    periodo_fin           DATE NOT NULL,
    usuario_id            INT NOT NULL,
    archivo_original_id   INT NULL CONSTRAINT FK_carga_original REFERENCES crudo.archivo(archivo_id),
    archivo_errores_id    INT NULL CONSTRAINT FK_carga_errores REFERENCES crudo.archivo(archivo_id),
    estructura_version_id INT NULL CONSTRAINT FK_carga_estructura REFERENCES config.estructura_version(estructura_version_id),
    regla_version_id      INT NULL CONSTRAINT FK_carga_regla REFERENCES config.regla_version(regla_version_id),
    sin_datos             BIT NOT NULL CONSTRAINT DF_carga_sin_datos DEFAULT 0,
    estado                VARCHAR(20) NOT NULL CONSTRAINT DF_carga_estado DEFAULT 'PENDIENTE'
        CONSTRAINT CK_carga_estado CHECK (estado IN
            ('PENDIENTE', 'PROCESANDO', 'VALIDADA', 'CON_ERRORES', 'FALLIDA', 'NO_EJECUTADA')),
    vigente               BIT NOT NULL CONSTRAINT DF_carga_vigente DEFAULT 1,
    reemplaza_carga_id    INT NULL CONSTRAINT FK_carga_reemplaza REFERENCES crudo.carga(carga_id),
    total_filas           INT NULL,
    filas_validas         INT NULL,
    filas_rechazadas      INT NULL,
    filas_con_advertencia INT NULL,
    mensaje               NVARCHAR(1000) NULL,
    creado_en             DATETIME2(0) NOT NULL CONSTRAINT DF_carga_creado DEFAULT SYSDATETIME(),
    procesado_en          DATETIME2(0) NULL,
    errores_descargados_en DATETIME2(0) NULL,
    CONSTRAINT CK_carga_periodo CHECK (periodo_inicio <= periodo_fin)
);
GO
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_carga_planta_categoria')
    CREATE INDEX IX_carga_planta_categoria ON crudo.carga(planta_id, categoria_id, periodo_inicio);
GO
IF OBJECT_ID(N'crudo.fila', N'U') IS NULL
CREATE TABLE crudo.fila (
    fila_id      BIGINT IDENTITY(1,1) CONSTRAINT PK_fila PRIMARY KEY,
    carga_id     INT NOT NULL CONSTRAINT FK_fila_carga REFERENCES crudo.carga(carga_id),
    numero_fila  INT NOT NULL,
    datos        NVARCHAR(MAX) NOT NULL CONSTRAINT CK_fila_datos CHECK (ISJSON(datos) = 1),
    es_valida    BIT NULL,
    CONSTRAINT UQ_fila_carga_numero UNIQUE (carga_id, numero_fila)
);
GO
IF OBJECT_ID(N'crudo.error_validacion', N'U') IS NULL
CREATE TABLE crudo.error_validacion (
    error_id      BIGINT IDENTITY(1,1) CONSTRAINT PK_error_validacion PRIMARY KEY,
    carga_id      INT NOT NULL CONSTRAINT FK_error_carga REFERENCES crudo.carga(carga_id),
    numero_fila   INT NULL,
    columna       NVARCHAR(150) NULL,
    regla_id      INT NULL CONSTRAINT FK_error_regla REFERENCES config.regla(regla_id),
    severidad     VARCHAR(12) NOT NULL CONSTRAINT CK_error_sev CHECK (severidad IN ('ERROR', 'ADVERTENCIA')),
    valor         NVARCHAR(500) NULL,
    motivo        NVARCHAR(500) NOT NULL,
    correccion    NVARCHAR(500) NULL
);
GO
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_error_carga')
    CREATE INDEX IX_error_carga ON crudo.error_validacion(carga_id, numero_fila);
GO

GO

-- Archivo: database/schema/08_depurado.sql
-- 08. Esquema depurado: modelo dimensional (estrella)
-- Solo datos válidos, en formato largo: una fila por planta, línea,
-- categoría, producto, análisis y fecha.
-- cumplimiento: C, NC o NA; cumplimiento_valor: C = 1, NC = 0, NA = NULL.
USE CalidadPronaca;
GO
IF OBJECT_ID(N'depurado.dim_fecha', N'U') IS NULL
CREATE TABLE depurado.dim_fecha (
    fecha_id     INT NOT NULL CONSTRAINT PK_dim_fecha PRIMARY KEY,   -- AAAAMMDD
    fecha        DATE NOT NULL CONSTRAINT UQ_dim_fecha UNIQUE,
    anio         SMALLINT NOT NULL,
    mes          TINYINT NOT NULL,
    nombre_mes   NVARCHAR(15) NOT NULL,
    semana_anio  TINYINT NOT NULL,
    trimestre    TINYINT NOT NULL,
    dia          TINYINT NOT NULL,
    dia_semana   TINYINT NOT NULL,   -- 1 = lunes ... 7 = domingo
    fin_de_semana BIT NOT NULL
);
GO
IF OBJECT_ID(N'depurado.dim_negocio', N'U') IS NULL
CREATE TABLE depurado.dim_negocio (
    negocio_id   INT NOT NULL CONSTRAINT PK_dim_negocio PRIMARY KEY,   -- mismo id de config.negocio
    nombre       NVARCHAR(100) NOT NULL
);
GO
IF OBJECT_ID(N'depurado.dim_planta', N'U') IS NULL
CREATE TABLE depurado.dim_planta (
    planta_id    INT NOT NULL CONSTRAINT PK_dim_planta PRIMARY KEY,   -- mismo id de config.planta
    nombre       NVARCHAR(100) NOT NULL
);
GO
IF OBJECT_ID(N'depurado.dim_linea', N'U') IS NULL
CREATE TABLE depurado.dim_linea (
    linea_id     INT NOT NULL CONSTRAINT PK_dim_linea PRIMARY KEY,
    nombre       NVARCHAR(100) NOT NULL
);
GO
IF OBJECT_ID(N'depurado.dim_clase_muestra', N'U') IS NULL
CREATE TABLE depurado.dim_clase_muestra (
    clase_muestra_id INT NOT NULL CONSTRAINT PK_dim_clase_muestra PRIMARY KEY,
    nombre           NVARCHAR(25) NOT NULL
);
GO
IF OBJECT_ID(N'depurado.dim_categoria', N'U') IS NULL
CREATE TABLE depurado.dim_categoria (
    categoria_id INT NOT NULL CONSTRAINT PK_dim_categoria PRIMARY KEY,
    nombre       NVARCHAR(100) NOT NULL
);
GO
IF OBJECT_ID(N'depurado.dim_analisis', N'U') IS NULL
CREATE TABLE depurado.dim_analisis (
    analisis_id  INT NOT NULL CONSTRAINT PK_dim_analisis PRIMARY KEY,
    categoria_id INT NOT NULL CONSTRAINT FK_dim_analisis_cat REFERENCES depurado.dim_categoria(categoria_id),
    nombre       NVARCHAR(100) NOT NULL,
    unidad       NVARCHAR(20) NULL
);
GO
IF OBJECT_ID(N'depurado.dim_producto', N'U') IS NULL
CREATE TABLE depurado.dim_producto (
    producto_id  INT NOT NULL CONSTRAINT PK_dim_producto PRIMARY KEY,
    codigo_sap   VARCHAR(30) NOT NULL,
    descripcion  NVARCHAR(200) NOT NULL
);
GO
IF OBJECT_ID(N'depurado.hecho_resultado', N'U') IS NULL
CREATE TABLE depurado.hecho_resultado (
    resultado_id       BIGINT IDENTITY(1,1) CONSTRAINT PK_hecho_resultado PRIMARY KEY,
    carga_id           INT NOT NULL CONSTRAINT FK_hr_carga REFERENCES crudo.carga(carga_id),
    numero_fila        INT NOT NULL,
    fecha_id           INT NOT NULL CONSTRAINT FK_hr_fecha REFERENCES depurado.dim_fecha(fecha_id),
    negocio_id         INT NULL CONSTRAINT FK_hr_negocio REFERENCES depurado.dim_negocio(negocio_id),
    planta_id          INT NOT NULL CONSTRAINT FK_hr_planta REFERENCES depurado.dim_planta(planta_id),
    linea_id           INT NULL CONSTRAINT FK_hr_linea REFERENCES depurado.dim_linea(linea_id),
    categoria_id       INT NOT NULL CONSTRAINT FK_hr_categoria REFERENCES depurado.dim_categoria(categoria_id),
    producto_id        INT NULL CONSTRAINT FK_hr_producto REFERENCES depurado.dim_producto(producto_id),
    clase_muestra_id   INT NULL CONSTRAINT FK_hr_clase REFERENCES depurado.dim_clase_muestra(clase_muestra_id),
    analisis_id        INT NOT NULL CONSTRAINT FK_hr_analisis REFERENCES depurado.dim_analisis(analisis_id),
    codigo_muestra     NVARCHAR(60) NULL,
    lote               NVARCHAR(60) NULL,
    fecha_analisis     DATE NULL,
    resultado_texto    NVARCHAR(100) NULL,
    resultado_numero   DECIMAL(18,6) NULL,
    cumplimiento       VARCHAR(2) NOT NULL CONSTRAINT CK_hr_cumpl CHECK (cumplimiento IN ('C', 'NC', 'NA')),
    cumplimiento_valor TINYINT NULL,
    dictamen_final     VARCHAR(2) NULL CONSTRAINT CK_hr_dictamen CHECK (dictamen_final IN ('C', 'NC')),
    vigente            BIT NOT NULL CONSTRAINT DF_hr_vigente DEFAULT 1,
    CONSTRAINT CK_hr_valor CHECK (
        (cumplimiento = 'C' AND cumplimiento_valor = 1) OR
        (cumplimiento = 'NC' AND cumplimiento_valor = 0) OR
        (cumplimiento = 'NA' AND cumplimiento_valor IS NULL))
);
GO
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_hr_filtros')
    CREATE INDEX IX_hr_filtros ON depurado.hecho_resultado(planta_id, categoria_id, fecha_id)
    INCLUDE (cumplimiento_valor, analisis_id, producto_id, linea_id) WHERE vigente = 1;
GO
-- Hecho de indicadores numéricos (categorías de tipo INDICADOR):
-- reemplaza Indices_Calidad e Indices_Costos del modelo de julio.
-- Una fila por fecha, planta, línea e índice (API, PPI, ICO, ICC...).
IF OBJECT_ID(N'depurado.dim_indicador', N'U') IS NULL
CREATE TABLE depurado.dim_indicador (
    indicador_id INT NOT NULL CONSTRAINT PK_dim_indicador PRIMARY KEY,   -- mismo id de config.analisis
    categoria_id INT NOT NULL CONSTRAINT FK_dim_ind_cat REFERENCES depurado.dim_categoria(categoria_id),
    nombre       NVARCHAR(150) NOT NULL,
    unidad       NVARCHAR(20) NULL
);
GO
IF OBJECT_ID(N'depurado.hecho_indicador', N'U') IS NULL
CREATE TABLE depurado.hecho_indicador (
    hecho_indicador_id BIGINT IDENTITY(1,1) CONSTRAINT PK_hecho_indicador PRIMARY KEY,
    carga_id      INT NOT NULL CONSTRAINT FK_hi_carga REFERENCES crudo.carga(carga_id),
    numero_fila   INT NOT NULL,
    fecha_id      INT NOT NULL CONSTRAINT FK_hi_fecha REFERENCES depurado.dim_fecha(fecha_id),
    negocio_id    INT NULL CONSTRAINT FK_hi_negocio REFERENCES depurado.dim_negocio(negocio_id),
    planta_id     INT NOT NULL CONSTRAINT FK_hi_planta REFERENCES depurado.dim_planta(planta_id),
    linea_id      INT NULL CONSTRAINT FK_hi_linea REFERENCES depurado.dim_linea(linea_id),
    indicador_id  INT NOT NULL CONSTRAINT FK_hi_indicador REFERENCES depurado.dim_indicador(indicador_id),
    valor         DECIMAL(18,6) NULL,
    comentario    NVARCHAR(500) NULL,
    vigente       BIT NOT NULL CONSTRAINT DF_hi_vigente DEFAULT 1
);
GO

GO

-- Archivo: database/schema/09_auditoria.sql
-- 09. Esquema auditoria: bitácora de acciones (RF-09, RNF-02)
-- Solo admite INSERT: los triggers impiden modificar o borrar.
USE CalidadPronaca;
GO
IF OBJECT_ID(N'auditoria.bitacora', N'U') IS NULL
CREATE TABLE auditoria.bitacora (
    bitacora_id    BIGINT IDENTITY(1,1) CONSTRAINT PK_bitacora PRIMARY KEY,
    fecha          DATETIME2(3) NOT NULL CONSTRAINT DF_bitacora_fecha DEFAULT SYSDATETIME(),
    usuario_id     INT NULL,
    usuario_correo NVARCHAR(254) NULL,
    modulo         VARCHAR(40) NOT NULL,
    accion         VARCHAR(60) NOT NULL,
    entidad        VARCHAR(60) NOT NULL,
    entidad_id     NVARCHAR(60) NULL,
    valor_anterior NVARCHAR(MAX) NULL,
    valor_nuevo    NVARCHAR(MAX) NULL,
    direccion_ip   VARCHAR(45) NULL
);
GO
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_bitacora_fecha')
    CREATE INDEX IX_bitacora_fecha ON auditoria.bitacora(fecha, modulo);
GO
CREATE OR ALTER TRIGGER auditoria.TR_bitacora_solo_insercion
ON auditoria.bitacora
INSTEAD OF UPDATE, DELETE
AS
BEGIN
    THROW 50001, N'La bitácora de auditoría no se puede modificar ni borrar.', 1;
END;
GO

GO

-- Archivo: database/schema/10_vistas_powerbi.sql
-- Vistas con los nombres del modelo de julio (InfoCalidad) para que el tablero
-- de Power BI existente se conecte a esta base sin cambiar sus relaciones ni
-- sus medidas. Las vistas de cada categoría (Antibioticos, Micotoxinas...) las
-- genera el sistema al publicar la estructura.
USE CalidadPronaca;
GO
CREATE OR ALTER VIEW dbo.Dim_Negocio AS
SELECT negocio_id AS ID_Negocio, nombre AS Nombre_Negocio FROM config.negocio;
GO
CREATE OR ALTER VIEW dbo.Dim_Planta AS
SELECT planta_id AS ID_Planta, nombre AS Nombre_Planta FROM config.planta;
GO
CREATE OR ALTER VIEW dbo.Dim_Linea AS
SELECT linea_id AS ID_Linea, nombre AS Nombre_Linea FROM config.linea;
GO
CREATE OR ALTER VIEW dbo.Dim_Clase_Muestra AS
SELECT clase_muestra_id AS ID_ClaseMuestra, nombre AS Nombre_ClaseMuestra FROM config.clase_muestra;
GO
CREATE OR ALTER VIEW dbo.Dim_TipoGranja AS
SELECT tipo_granja_id AS ID_Tipo, nombre AS Nombre_TipoGranja FROM config.tipo_granja;
GO
CREATE OR ALTER VIEW dbo.Dim_Fecha AS
SELECT
    fecha_id AS Id_Fecha,
    fecha AS Fecha,
    CAST(anio AS INT) AS [Año],
    CAST(mes AS INT) AS Mes,
    nombre_mes AS Nombre_Mes,
    CAST(semana_anio AS INT) AS [Semana_Año],
    CAST(dia AS INT) AS Dia,
    CAST(dia_semana AS INT) AS Dia_Semana,
    CAST(fin_de_semana AS INT) AS Fin_De_Semana
FROM depurado.dim_fecha;
GO
-- Cada carga procesada equivale a una ejecución del ETL de julio.
CREATE OR ALTER VIEW dbo.Logs_Ejecucion_ETL AS
SELECT
    carga_id AS ID_Log,
    CAST(procesado_en AS DATE) AS Fecha_Ejecucion,
    CAST(creado_en AS DATETIME) AS Hora_Inicio,
    CAST(procesado_en AS DATETIME) AS Hora_Fin,
    CAST(DATEDIFF(SECOND, creado_en, procesado_en) / 60.0 AS DECIMAL(10, 2)) AS Tiempo_Total_Minutos,
    1 AS Total_Archivos_Leidos,
    ISNULL(total_filas, 0) AS Total_Datos_Procesados,
    ISNULL(filas_validas, 0) AS Total_Datos_Buenos,
    ISNULL(filas_rechazadas, 0) AS Total_Datos_Malos,
    ISNULL(filas_validas, 0) AS Total_Enviados_SQL,
    CAST(procesado_en AS DATETIME) AS Fecha_Actualizacion
FROM crudo.carga
WHERE procesado_en IS NOT NULL;
GO

GO

-- Archivo: database/seeds/01_catalogos.sql
-- Datos iniciales: catálogos del modelo dimensional de julio
-- (negocios, plantas, líneas, clases de muestra y tipos de granja)
-- y las categorías de análisis e indicadores.
USE CalidadPronaca;
GO
MERGE config.negocio AS d
USING (VALUES
    (N'Consumo Ecuador'), (N'Nutrición, genética y capacidades técnicas'),
    (N'Internacionales'), (N'Consumo Panamá')
) AS o(nombre)
ON d.nombre = o.nombre
WHEN NOT MATCHED THEN INSERT (nombre) VALUES (o.nombre);
GO
MERGE config.planta AS d
USING (VALUES
    (N'Maquila Arroz'), (N'Aves Santo Domingo'), (N'Aves Bucay'), (N'Conservas Puembo'),
    (N'Maquila Conservas'), (N'Cerdos Santo Domingo'), (N'Embutidos Pifo'), (N'Embutidos Guayaquil'),
    (N'Embutidos Cuenca'), (N'Maquila Embutidos'), (N'Congelados Pifo'), (N'Maquila Productos del Mar'),
    (N'Mascotas Puembo'), (N'Mascotas Durán'), (N'Maquila Mascotas'), (N'Aves Yaruquí'),
    (N'Huevos Tambillo'), (N'Huevos Carcelén'), (N'ABA Tambillo'), (N'ABA Quevedo'),
    (N'ABA Durán'), (N'ABA Puembo'), (N'Maquila Palmito'), (N'Palmito Santo Domingo'),
    (N'ABA Panamá'), (N'Clasificadora Amador')
) AS o(nombre)
ON d.nombre = o.nombre
WHEN NOT MATCHED THEN INSERT (nombre) VALUES (o.nombre);
GO
MERGE config.linea AS d
USING (VALUES
    (N'Arroz'), (N'Aves'), (N'Conservas'), (N'Cerdos'), (N'Embutidos'), (N'Congelados'),
    (N'Platos Listos'), (N'Pescados y Mariscos'), (N'Mascotas'), (N'Pavos'), (N'Reses'),
    (N'Carne Reconstituída'), (N'Huevos'), (N'Nutrición y salud animal Ecuador'), (N'Palmito'),
    (N'Natural Heaven'), (N'Nutrición y salud animal Panamá'), (N'Genética avícola Ecuador'),
    (N'Exportaciones Proteína'), (N'Huevos Comerciales'), (N'Pavos y Huevos'), (N'Cordero')
) AS o(nombre)
ON d.nombre = o.nombre
WHEN NOT MATCHED THEN INSERT (nombre) VALUES (o.nombre);
GO
MERGE config.clase_muestra AS d
USING (VALUES
    (N'MP'), (N'PP'), (N'PT'), (N'A1'), (N'A2'), (N'A3'), (N'A4'), (N'Agua'), (N'Agua Enjuague'),
    (N'Aire'), (N'Gente'), (N'Línea'), (N'ME'), (N'Biomapa'), (N'Comedor'), (N'MASA')
) AS o(nombre)
ON d.nombre = o.nombre
WHEN NOT MATCHED THEN INSERT (nombre) VALUES (o.nombre);
GO
MERGE config.tipo_granja AS d
USING (VALUES (N'PROPIA'), (N'PAC')) AS o(nombre)
ON d.nombre = o.nombre
WHEN NOT MATCHED THEN INSERT (nombre) VALUES (o.nombre);
GO
MERGE config.categoria AS d
USING (VALUES
    (N'Antibióticos',       'CUMPLIMIENTO', 'SEMANAL',  5),
    (N'Físico-químico',     'CUMPLIMIENTO', 'SEMANAL',  5),
    (N'Metales pesados',    'CUMPLIMIENTO', 'EVENTUAL', NULL),
    (N'Micotoxinas',        'CUMPLIMIENTO', 'SEMANAL',  5),
    (N'Microbiología',      'CUMPLIMIENTO', 'SEMANAL',  5),
    (N'Pesticidas',         'CUMPLIMIENTO', 'EVENTUAL', NULL),
    (N'Índices de calidad', 'INDICADOR',    'SEMANAL',  1),
    (N'Índices de costos',  'INDICADOR',    'MENSUAL',  NULL)
) AS o(nombre, tipo, frecuencia, dia_limite)
ON d.nombre = o.nombre
WHEN NOT MATCHED THEN INSERT (nombre, tipo, frecuencia, dia_limite)
    VALUES (o.nombre, o.tipo, o.frecuencia, o.dia_limite);
GO
-- Datos de prueba: plantas que entregan cada categoría de análisis.
INSERT INTO config.planta_categoria (planta_id, categoria_id)
SELECT p.planta_id, c.categoria_id
FROM config.planta p
CROSS JOIN config.categoria c
WHERE p.nombre IN (N'ABA Puembo', N'ABA Durán', N'Aves Bucay', N'Aves Santo Domingo',
                   N'Aves Yaruquí', N'Embutidos Pifo')
  AND NOT EXISTS (SELECT 1 FROM config.planta_categoria x
                  WHERE x.planta_id = p.planta_id AND x.categoria_id = c.categoria_id);
GO

GO

-- Archivo: database/seeds/04_meta_parametros.sql
-- Datos iniciales: meta única de cumplimiento del 100 % (sin pantalla)
-- y parámetros del sistema.
USE CalidadPronaca;
GO
IF NOT EXISTS (SELECT 1 FROM config.meta_cumplimiento)
    INSERT INTO config.meta_cumplimiento (nombre, porcentaje) VALUES (N'Meta de cumplimiento', 100.00);
GO
MERGE config.parametro AS d
USING (VALUES
    ('retencion_archivos_dias',   N'730', N'Días que se conservan los archivos originales y de errores'),
    ('dias_gracia_entrega',       N'2',   N'Días de gracia después de la fecha límite de entrega'),
    ('horas_envio_errores',       N'24',  N'Horas sin descargar el archivo de errores antes de enviarlo por correo'),
    ('intentos_fallidos_bloqueo', N'3',   N'Intentos fallidos de inicio de sesión antes de bloquear la cuenta'),
    ('power_bi_url',              N'',    N'Enlace al tablero de Power BI de la empresa'),
    ('intervalo_envio_correos_segundos', N'30', N'Cada cuántos segundos se envían los correos pendientes'),
    ('intentos_envio_correo',     N'5',   N'Intentos de envío de un correo antes de marcarlo como fallido'),
    ('minutos_inactividad_sesion', N'15', N'Minutos sin actividad antes de cerrar la sesión'),
    ('segundos_aviso_inactividad', N'60', N'Segundos de aviso antes de cerrar la sesión por inactividad'),
    ('minutos_vigencia_codigo',   N'10',  N'Minutos de validez del código de recuperación de contraseña'),
    ('segundos_reenvio_codigo',   N'60',  N'Segundos de espera para reenviar el código de recuperación'),
    ('intentos_codigo_recuperacion', N'5', N'Intentos para escribir el código de recuperación antes de anularlo')
) AS o(clave, valor, descripcion)
ON d.clave = o.clave
WHEN NOT MATCHED THEN INSERT (clave, valor, descripcion) VALUES (o.clave, o.valor, o.descripcion);
GO

GO

-- Archivo: database/seeds/05_dim_fecha.sql
-- Calendario de depurado.dim_fecha de 2015 a 2060 (igual que Dim_Fecha
-- del modelo de julio). Se inserta en un solo paso con una CTE recursiva.
USE CalidadPronaca;
GO
SET NOCOUNT ON;
DECLARE @inicio DATE = '2015-01-01', @fin DATE = '2060-12-31';

WITH fechas AS (
    SELECT @inicio AS fecha
    UNION ALL
    SELECT DATEADD(DAY, 1, fecha) FROM fechas WHERE fecha < @fin
)
INSERT INTO depurado.dim_fecha
    (fecha_id, fecha, anio, mes, nombre_mes, semana_anio, trimestre, dia, dia_semana, fin_de_semana)
SELECT
    CONVERT(INT, CONVERT(CHAR(8), f.fecha, 112)),
    f.fecha,
    YEAR(f.fecha),
    MONTH(f.fecha),
    CHOOSE(MONTH(f.fecha), N'Enero', N'Febrero', N'Marzo', N'Abril', N'Mayo', N'Junio', N'Julio',
           N'Agosto', N'Septiembre', N'Octubre', N'Noviembre', N'Diciembre'),
    DATEPART(ISO_WEEK, f.fecha),
    DATEPART(QUARTER, f.fecha),
    DAY(f.fecha),
    (DATEDIFF(DAY, '19000101', f.fecha) % 7) + 1,
    CASE WHEN (DATEDIFF(DAY, '19000101', f.fecha) % 7) + 1 IN (6, 7) THEN 1 ELSE 0 END
FROM fechas f
WHERE NOT EXISTS (SELECT 1 FROM depurado.dim_fecha d WHERE d.fecha = f.fecha)
OPTION (MAXRECURSION 0);
GO

GO
