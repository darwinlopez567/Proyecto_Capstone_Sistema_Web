-- =============================================================
-- 08. Esquema depurado: modelo dimensional (estrella)
--     Solo datos válidos, en formato largo: una fila por planta, línea,
--     categoría, producto, análisis y fecha.
--     cumplimiento: C, NC o NA; cumplimiento_valor: C = 1, NC = 0, NA = NULL.
--     % cumplimiento = SUM(cumplimiento_valor) / COUNT(cumplimiento_valor)
--     (COUNT ignora los NULL, así los N/A no cuentan).
--     Lo leen los gráficos del sistema y el tablero de Power BI.
--     Reemplaza las tablas anchas del modelo de julio (una tabla por categoría
--     con una columna por análisis) por un único hecho en formato largo, así
--     una categoría o análisis nuevo no requiere cambiar la base de datos.
-- =============================================================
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
