-- 07. Esquema crudo: lo que llegó, tal como llegó (la "L" de ELT)
-- archivo          : archivos originales y de errores (en la BD, no en disco)
-- carga            : cada carga de una planta/categoría/periodo y su estado
-- periodo_sin_datos: periodos en los que una planta declaró que no tuvo datos y por qué
-- solicitud_reapertura: pedidos para volver a abrir un periodo cerrado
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
-- Al dejar de conservarse un Excel se vacía su contenido y queda el registro del archivo.
IF COL_LENGTH(N'crudo.archivo', N'eliminado_en') IS NULL
    ALTER TABLE crudo.archivo ADD eliminado_en DATETIME2(0) NULL;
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
-- Carga histórica: ejecuta todo el archivo, por eso el periodo queda vacío
-- hasta conocer la primera y la última fecha del Excel.
IF COL_LENGTH(N'crudo.carga', N'historico') IS NULL
    ALTER TABLE crudo.carga ADD historico BIT NOT NULL CONSTRAINT DF_carga_historico DEFAULT 0;
GO
IF COLUMNPROPERTY(OBJECT_ID(N'crudo.carga'), N'periodo_inicio', 'AllowsNull') = 0
BEGIN
    DROP INDEX IX_carga_planta_categoria ON crudo.carga;
    ALTER TABLE crudo.carga DROP CONSTRAINT CK_carga_periodo;
    ALTER TABLE crudo.carga ALTER COLUMN periodo_inicio DATE NULL;
    ALTER TABLE crudo.carga ALTER COLUMN periodo_fin DATE NULL;
    ALTER TABLE crudo.carga ADD CONSTRAINT CK_carga_periodo CHECK (
        periodo_inicio <= periodo_fin
        AND (historico = 1 OR (periodo_inicio IS NOT NULL AND periodo_fin IS NOT NULL))
    );
    CREATE INDEX IX_carga_planta_categoria ON crudo.carga(planta_id, categoria_id, periodo_inicio);
END;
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
-- fecha_muestreo y vigente permiten que una carga nueva reemplace solo los días que cubre.
IF COL_LENGTH(N'crudo.fila', N'fecha_muestreo') IS NULL
    ALTER TABLE crudo.fila ADD fecha_muestreo DATE NULL;
GO
IF COL_LENGTH(N'crudo.fila', N'vigente') IS NULL
    ALTER TABLE crudo.fila ADD vigente BIT NOT NULL CONSTRAINT DF_fila_vigente DEFAULT 1;
GO
-- Avance de la ejecución, de 0 a 100.
IF COL_LENGTH(N'crudo.carga', N'avance') IS NULL
    ALTER TABLE crudo.carga ADD avance TINYINT NOT NULL CONSTRAINT DF_carga_avance DEFAULT 0;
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
-- Un periodo declarado sin datos no cuenta como entrega faltante. Al anularlo se conserva el registro.
IF OBJECT_ID(N'crudo.periodo_sin_datos', N'U') IS NULL
CREATE TABLE crudo.periodo_sin_datos (
    declaracion_id INT IDENTITY(1,1) CONSTRAINT PK_periodo_sin_datos PRIMARY KEY,
    planta_id      INT NOT NULL CONSTRAINT FK_sin_datos_planta REFERENCES config.planta(planta_id),
    categoria_id   INT NOT NULL CONSTRAINT FK_sin_datos_categoria REFERENCES config.categoria(categoria_id),
    periodo_inicio DATE NOT NULL,
    periodo_fin    DATE NOT NULL,
    motivo         NVARCHAR(500) NOT NULL,
    usuario_id     INT NOT NULL,
    creado_en      DATETIME2(0) NOT NULL CONSTRAINT DF_sin_datos_creado DEFAULT SYSUTCDATETIME(),
    anulado_en     DATETIME2(0) NULL,
    anulado_por    INT NULL,
    CONSTRAINT CK_sin_datos_periodo CHECK (periodo_inicio <= periodo_fin)
);
GO
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'UX_sin_datos_vigente')
    CREATE UNIQUE INDEX UX_sin_datos_vigente
        ON crudo.periodo_sin_datos(planta_id, categoria_id, periodo_inicio, periodo_fin)
        WHERE anulado_en IS NULL;
GO
-- Solicitudes para volver a abrir un periodo cerrado. Solo puede haber una pendiente por periodo.
IF OBJECT_ID(N'crudo.solicitud_reapertura', N'U') IS NULL
CREATE TABLE crudo.solicitud_reapertura (
    solicitud_id   INT IDENTITY(1,1) CONSTRAINT PK_solicitud_reapertura PRIMARY KEY,
    planta_id      INT NOT NULL CONSTRAINT FK_reapertura_planta REFERENCES config.planta(planta_id),
    categoria_id   INT NOT NULL CONSTRAINT FK_reapertura_categoria REFERENCES config.categoria(categoria_id),
    periodo_inicio DATE NOT NULL,
    periodo_fin    DATE NOT NULL,
    motivo         NVARCHAR(500) NOT NULL,
    estado         VARCHAR(20) NOT NULL CONSTRAINT DF_reapertura_estado DEFAULT 'PENDIENTE'
        CONSTRAINT CK_reapertura_estado CHECK (estado IN ('PENDIENTE', 'APROBADA', 'RECHAZADA', 'CANCELADA')),
    usuario_id     INT NOT NULL,
    creado_en      DATETIME2(0) NOT NULL CONSTRAINT DF_reapertura_creado DEFAULT SYSUTCDATETIME(),
    resuelto_en    DATETIME2(0) NULL,
    resuelto_por   INT NULL,
    respuesta      NVARCHAR(500) NULL,
    abierto_hasta  DATE NULL,
    CONSTRAINT CK_reapertura_periodo CHECK (periodo_inicio <= periodo_fin)
);
GO
-- Respuesta del administrador y último día en que la planta puede cargar el periodo aprobado.
IF COL_LENGTH(N'crudo.solicitud_reapertura', N'abierto_hasta') IS NULL
    ALTER TABLE crudo.solicitud_reapertura ADD respuesta NVARCHAR(500) NULL, abierto_hasta DATE NULL;
GO
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'UX_reapertura_pendiente')
    CREATE UNIQUE INDEX UX_reapertura_pendiente
        ON crudo.solicitud_reapertura(planta_id, categoria_id, periodo_inicio, periodo_fin)
        WHERE estado = 'PENDIENTE';
GO
