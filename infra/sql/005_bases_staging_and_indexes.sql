:setvar DB_SCHEMA "dbo"

DECLARE @tables TABLE ([name] sysname);
INSERT INTO @tables ([name]) VALUES
('stg_sellin_25_26'), ('stg_sellin_23_24'), ('stg_sellout_opl'),
('stg_sellout_redes_valor'), ('stg_sellout_redes_qtd'), ('stg_estoque_redes'),
('stg_estoque_opl'), ('stg_positivacao_sellin'), ('stg_positivacao_sellout'),
('stg_positivacao_redes');

DECLARE @name sysname, @sql nvarchar(max);
DECLARE staging_cursor CURSOR LOCAL FAST_FORWARD FOR SELECT [name] FROM @tables;
OPEN staging_cursor;
FETCH NEXT FROM staging_cursor INTO @name;
WHILE @@FETCH_STATUS = 0
BEGIN
    SET @sql = N'
    IF OBJECT_ID(N''[$(DB_SCHEMA)].[' + @name + N']'', N''U'') IS NULL
    BEGIN
        CREATE TABLE [$(DB_SCHEMA)].[' + @name + N'] (
            [id] uniqueidentifier NOT NULL DEFAULT NEWID() PRIMARY KEY,
            [importacao_id] uniqueidentifier NOT NULL,
            [arquivo_origem] nvarchar(500) NOT NULL,
            [aba_origem] nvarchar(255) NULL,
            [linha_origem] int NOT NULL,
            [ano] int NULL, [mes] int NULL,
            [canal] nvarchar(255) NULL, [regional] nvarchar(255) NULL,
            [divisional] nvarchar(255) NULL, [uf] nvarchar(2) NULL,
            [rede] nvarchar(255) NULL, [grupo_cliente] nvarchar(255) NULL,
            [codigo_sku] nvarchar(100) NULL, [material] nvarchar(500) NULL,
            [marca] nvarchar(255) NULL, [submarca] nvarchar(255) NULL,
            [categoria] nvarchar(255) NULL,
            [valor_rs] decimal(18,4) NULL, [quantidade] decimal(18,4) NULL,
            [estoque] decimal(18,4) NULL, [positivacao] decimal(18,4) NULL,
            [origem] nvarchar(100) NULL, [raw_json] nvarchar(max) NULL,
            [criado_em] datetime2 NOT NULL DEFAULT SYSUTCDATETIME(),
            CONSTRAINT [fk_' + @name + N'_importacao] FOREIGN KEY ([importacao_id])
                REFERENCES [$(DB_SCHEMA)].[importacao_arquivo]([id])
        );
        CREATE INDEX [ix_' + @name + N'_importacao]
            ON [$(DB_SCHEMA)].[' + @name + N'] ([importacao_id], [ano], [mes]);
    END';
    EXEC sp_executesql @sql;
    FETCH NEXT FROM staging_cursor INTO @name;
END
CLOSE staging_cursor;
DEALLOCATE staging_cursor;
GO

IF COL_LENGTH('$(DB_SCHEMA).fato_estoque', 'regional_id') IS NULL
    ALTER TABLE [$(DB_SCHEMA)].[fato_estoque] ADD [regional_id] uniqueidentifier NULL;
IF COL_LENGTH('$(DB_SCHEMA).fato_estoque', 'uf_id') IS NULL
    ALTER TABLE [$(DB_SCHEMA)].[fato_estoque] ADD [uf_id] uniqueidentifier NULL;
IF COL_LENGTH('$(DB_SCHEMA).fato_positivacao', 'uf_id') IS NULL
    ALTER TABLE [$(DB_SCHEMA)].[fato_positivacao] ADD [uf_id] uniqueidentifier NULL;
IF COL_LENGTH('$(DB_SCHEMA).fato_positivacao', 'origem') IS NULL
    ALTER TABLE [$(DB_SCHEMA)].[fato_positivacao] ADD [origem] nvarchar(100) NULL;
IF COL_LENGTH('$(DB_SCHEMA).cenario_resultado_mensal', 'bloco') IS NULL
    ALTER TABLE [$(DB_SCHEMA)].[cenario_resultado_mensal]
        ADD [bloco] nvarchar(100) NOT NULL
        CONSTRAINT [df_resultado_mensal_bloco] DEFAULT 'RealFCT';
GO

CREATE INDEX [ix_resultado_cenario_medida_mes]
ON [$(DB_SCHEMA)].[cenario_resultado_mensal]
([cenario_id], [tipo_indicador], [tipo_medida], [ano], [mes]);
CREATE INDEX [ix_resultado_cenario_canal_mes]
ON [$(DB_SCHEMA)].[cenario_resultado_mensal] ([cenario_id], [canal_id], [ano], [mes]);
CREATE INDEX [ix_resultado_cenario_divisional_mes]
ON [$(DB_SCHEMA)].[cenario_resultado_mensal] ([cenario_id], [divisional_id], [ano], [mes]);
CREATE INDEX [ix_resultado_cenario_rede_mes]
ON [$(DB_SCHEMA)].[cenario_resultado_mensal] ([cenario_id], [rede_id], [ano], [mes]);
CREATE INDEX [ix_resultado_cenario_produto_mes]
ON [$(DB_SCHEMA)].[cenario_resultado_mensal] ([cenario_id], [produto_id], [ano], [mes]);
GO
