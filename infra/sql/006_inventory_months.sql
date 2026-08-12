:setvar DB_SCHEMA "dbo"

CREATE TABLE [$(DB_SCHEMA)].[stg_meses_estoque] (
    [id] uniqueidentifier NOT NULL DEFAULT NEWID() PRIMARY KEY,
    [importacao_id] uniqueidentifier NOT NULL,
    [arquivo_origem] nvarchar(500) NOT NULL,
    [aba_origem] nvarchar(255) NULL,
    [linha_origem] int NOT NULL,
    [divisional] nvarchar(255) NOT NULL,
    [canal] nvarchar(255) NOT NULL,
    [marca] nvarchar(255) NOT NULL,
    [curva] nvarchar(50) NULL,
    [mes] int NOT NULL,
    [meses_estoque] decimal(18,4) NOT NULL,
    CONSTRAINT [fk_stg_meses_estoque_importacao]
        FOREIGN KEY ([importacao_id])
        REFERENCES [$(DB_SCHEMA)].[importacao_arquivo]([id])
);

CREATE INDEX [ix_stg_meses_estoque_importacao]
ON [$(DB_SCHEMA)].[stg_meses_estoque] ([importacao_id], [mes]);

CREATE TABLE [$(DB_SCHEMA)].[parametro_meses_estoque] (
    [id] uniqueidentifier NOT NULL DEFAULT NEWID() PRIMARY KEY,
    [divisional_id] uniqueidentifier NOT NULL,
    [canal_id] uniqueidentifier NOT NULL,
    [marca_id] uniqueidentifier NOT NULL,
    [curva] nvarchar(50) NULL,
    [mes] int NOT NULL,
    [meses_estoque] decimal(18,4) NOT NULL,
    [importacao_id] uniqueidentifier NULL,
    CONSTRAINT [fk_parametro_meses_estoque_divisional]
        FOREIGN KEY ([divisional_id])
        REFERENCES [$(DB_SCHEMA)].[dim_divisional]([id]),
    CONSTRAINT [fk_parametro_meses_estoque_canal]
        FOREIGN KEY ([canal_id])
        REFERENCES [$(DB_SCHEMA)].[dim_canal]([id]),
    CONSTRAINT [fk_parametro_meses_estoque_marca]
        FOREIGN KEY ([marca_id])
        REFERENCES [$(DB_SCHEMA)].[dim_marca]([id]),
    CONSTRAINT [fk_parametro_meses_estoque_importacao]
        FOREIGN KEY ([importacao_id])
        REFERENCES [$(DB_SCHEMA)].[importacao_arquivo]([id])
);

CREATE INDEX [ix_parametro_meses_estoque_consulta]
ON [$(DB_SCHEMA)].[parametro_meses_estoque]
([divisional_id], [canal_id], [marca_id], [mes]);
