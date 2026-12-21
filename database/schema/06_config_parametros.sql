-- 06. Meta de cumplimiento y parámetros del sistema
-- meta_cumplimiento : meta única del 100 % (dato inicial, sin pantalla).
USE CalidadPronaca;
GO
-- La tabla de límites ya no se usa: el C/NC lo escribe la planta y el sistema solo revisa el dictamen.
IF OBJECT_ID(N'config.limite', N'U') IS NOT NULL
    DROP TABLE config.limite;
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
