-- =============================================================
-- 09. Esquema auditoria: bitácora de acciones (RF-09, RNF-02)
--     Solo admite INSERT: los triggers impiden modificar o borrar.
-- =============================================================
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
