:setvar DB_SCHEMA "dbo"

IF COL_LENGTH('$(DB_SCHEMA).cenario_ajuste_divisional', 'tipo_indicador') IS NULL
BEGIN
    ALTER TABLE [$(DB_SCHEMA)].[cenario_ajuste_divisional]
    ADD [tipo_indicador] nvarchar(100) NOT NULL
        CONSTRAINT [df_ajuste_divisional_tipo_indicador] DEFAULT N'sellout';
END
GO

IF COL_LENGTH('$(DB_SCHEMA).cenario_ajuste_divisional', 'tipo_medida') IS NULL
BEGIN
    ALTER TABLE [$(DB_SCHEMA)].[cenario_ajuste_divisional]
    ADD [tipo_medida] nvarchar(100) NOT NULL
        CONSTRAINT [df_ajuste_divisional_tipo_medida] DEFAULT N'qtde';
END
GO

IF COL_LENGTH('$(DB_SCHEMA).cenario_ajuste_divisional', 'material') IS NULL
BEGIN
    ALTER TABLE [$(DB_SCHEMA)].[cenario_ajuste_divisional]
    ADD [material] nvarchar(500) NULL;
END
GO

IF COL_LENGTH('$(DB_SCHEMA).cenario_ajuste_divisional', 'descricao') IS NULL
BEGIN
    ALTER TABLE [$(DB_SCHEMA)].[cenario_ajuste_divisional]
    ADD [descricao] nvarchar(500) NULL;
END
GO

IF EXISTS (
    SELECT 1
    FROM sys.indexes
    WHERE [name] = N'ix_ajuste_divisional_lookup'
      AND [object_id] = OBJECT_ID(N'[$(DB_SCHEMA)].[cenario_ajuste_divisional]')
)
BEGIN
    DROP INDEX [ix_ajuste_divisional_lookup]
    ON [$(DB_SCHEMA)].[cenario_ajuste_divisional];
END
GO

IF EXISTS (
    SELECT 1
    FROM sys.key_constraints
    WHERE [name] = N'uq_ajuste_divisional_chave_mes'
      AND [parent_object_id] = OBJECT_ID(N'[$(DB_SCHEMA)].[cenario_ajuste_divisional]')
)
BEGIN
    ALTER TABLE [$(DB_SCHEMA)].[cenario_ajuste_divisional]
    DROP CONSTRAINT [uq_ajuste_divisional_chave_mes];
END
GO

IF NOT EXISTS (
    SELECT 1
    FROM sys.key_constraints
    WHERE [name] = N'uq_ajuste_divisional_chave_mes'
      AND [parent_object_id] = OBJECT_ID(N'[$(DB_SCHEMA)].[cenario_ajuste_divisional]')
)
BEGIN
    ALTER TABLE [$(DB_SCHEMA)].[cenario_ajuste_divisional]
    ADD CONSTRAINT [uq_ajuste_divisional_chave_mes]
    UNIQUE (
        [cenario_id],
        [tipo_indicador],
        [tipo_medida],
        [canal],
        [divisional],
        [codigo_sku],
        [ano],
        [mes]
    );
END
GO

IF NOT EXISTS (
    SELECT 1
    FROM sys.indexes
    WHERE [name] = N'ix_ajuste_divisional_lookup'
      AND [object_id] = OBJECT_ID(N'[$(DB_SCHEMA)].[cenario_ajuste_divisional]')
)
BEGIN
    CREATE INDEX [ix_ajuste_divisional_lookup]
    ON [$(DB_SCHEMA)].[cenario_ajuste_divisional] (
        [cenario_id],
        [tipo_indicador],
        [tipo_medida],
        [canal],
        [divisional],
        [codigo_sku],
        [ano],
        [mes]
    );
END
GO
