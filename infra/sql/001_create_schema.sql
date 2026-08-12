:setvar DB_SCHEMA "dbo"

IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name = N'$(DB_SCHEMA)')
BEGIN
    EXEC(N'CREATE SCHEMA [$(DB_SCHEMA)]');
END
GO

CREATE TABLE [$(DB_SCHEMA)].[usuario] (
    [id] uniqueidentifier NOT NULL CONSTRAINT [df_usuario_id] DEFAULT NEWID(),
    [nome] nvarchar(255) NOT NULL,
    [email] nvarchar(255) NULL,
    [perfil] nvarchar(100) NULL,
    [ativo] bit NOT NULL CONSTRAINT [df_usuario_ativo] DEFAULT 1,
    [criado_em] datetime2 NOT NULL CONSTRAINT [df_usuario_criado_em] DEFAULT SYSUTCDATETIME(),
    CONSTRAINT [pk_usuario] PRIMARY KEY ([id]),
    CONSTRAINT [uq_usuario_email] UNIQUE ([email])
);
GO

CREATE TABLE [$(DB_SCHEMA)].[dim_regional] (
    [id] uniqueidentifier NOT NULL CONSTRAINT [df_dim_regional_id] DEFAULT NEWID(),
    [nome] nvarchar(255) NOT NULL,
    CONSTRAINT [pk_dim_regional] PRIMARY KEY ([id]),
    CONSTRAINT [uq_dim_regional_nome] UNIQUE ([nome])
);
GO

CREATE TABLE [$(DB_SCHEMA)].[dim_canal] (
    [id] uniqueidentifier NOT NULL CONSTRAINT [df_dim_canal_id] DEFAULT NEWID(),
    [nome] nvarchar(255) NOT NULL,
    CONSTRAINT [pk_dim_canal] PRIMARY KEY ([id]),
    CONSTRAINT [uq_dim_canal_nome] UNIQUE ([nome])
);
GO

CREATE TABLE [$(DB_SCHEMA)].[dim_marca] (
    [id] uniqueidentifier NOT NULL CONSTRAINT [df_dim_marca_id] DEFAULT NEWID(),
    [nome] nvarchar(255) NOT NULL,
    CONSTRAINT [pk_dim_marca] PRIMARY KEY ([id]),
    CONSTRAINT [uq_dim_marca_nome] UNIQUE ([nome])
);
GO

CREATE TABLE [$(DB_SCHEMA)].[dim_categoria] (
    [id] uniqueidentifier NOT NULL CONSTRAINT [df_dim_categoria_id] DEFAULT NEWID(),
    [nome] nvarchar(255) NOT NULL,
    CONSTRAINT [pk_dim_categoria] PRIMARY KEY ([id]),
    CONSTRAINT [uq_dim_categoria_nome] UNIQUE ([nome])
);
GO

CREATE TABLE [$(DB_SCHEMA)].[dim_divisional] (
    [id] uniqueidentifier NOT NULL CONSTRAINT [df_dim_divisional_id] DEFAULT NEWID(),
    [nome] nvarchar(255) NOT NULL,
    [regional_id] uniqueidentifier NULL,
    CONSTRAINT [pk_dim_divisional] PRIMARY KEY ([id]),
    CONSTRAINT [uq_dim_divisional_nome] UNIQUE ([nome]),
    CONSTRAINT [fk_dim_divisional_regional] FOREIGN KEY ([regional_id]) REFERENCES [$(DB_SCHEMA)].[dim_regional]([id])
);
GO

CREATE TABLE [$(DB_SCHEMA)].[dim_uf] (
    [id] uniqueidentifier NOT NULL CONSTRAINT [df_dim_uf_id] DEFAULT NEWID(),
    [sigla] nvarchar(2) NOT NULL,
    [nome] nvarchar(100) NULL,
    [regional_id] uniqueidentifier NULL,
    CONSTRAINT [pk_dim_uf] PRIMARY KEY ([id]),
    CONSTRAINT [uq_dim_uf_sigla] UNIQUE ([sigla]),
    CONSTRAINT [fk_dim_uf_regional] FOREIGN KEY ([regional_id]) REFERENCES [$(DB_SCHEMA)].[dim_regional]([id])
);
GO

CREATE TABLE [$(DB_SCHEMA)].[dim_rede] (
    [id] uniqueidentifier NOT NULL CONSTRAINT [df_dim_rede_id] DEFAULT NEWID(),
    [nome] nvarchar(255) NOT NULL,
    [regional_id] uniqueidentifier NULL,
    CONSTRAINT [pk_dim_rede] PRIMARY KEY ([id]),
    CONSTRAINT [uq_dim_rede_nome] UNIQUE ([nome]),
    CONSTRAINT [fk_dim_rede_regional] FOREIGN KEY ([regional_id]) REFERENCES [$(DB_SCHEMA)].[dim_regional]([id])
);
GO

CREATE TABLE [$(DB_SCHEMA)].[dim_produto] (
    [id] uniqueidentifier NOT NULL CONSTRAINT [df_dim_produto_id] DEFAULT NEWID(),
    [codigo_sku] nvarchar(100) NOT NULL,
    [material] nvarchar(500) NULL,
    [codigo_barra_avulso] nvarchar(100) NULL,
    [codigo_barra_display] nvarchar(100) NULL,
    [marca_id] uniqueidentifier NULL,
    [categoria_id] uniqueidentifier NULL,
    [submarca] nvarchar(255) NULL,
    [lancamento] nvarchar(100) NULL,
    [classificacao] nvarchar(100) NULL,
    [ativo] bit NOT NULL CONSTRAINT [df_dim_produto_ativo] DEFAULT 1,
    CONSTRAINT [pk_dim_produto] PRIMARY KEY ([id]),
    CONSTRAINT [uq_dim_produto_codigo_sku] UNIQUE ([codigo_sku]),
    CONSTRAINT [fk_dim_produto_marca] FOREIGN KEY ([marca_id]) REFERENCES [$(DB_SCHEMA)].[dim_marca]([id]),
    CONSTRAINT [fk_dim_produto_categoria] FOREIGN KEY ([categoria_id]) REFERENCES [$(DB_SCHEMA)].[dim_categoria]([id])
);
GO

CREATE TABLE [$(DB_SCHEMA)].[dim_calendario] (
    [id] uniqueidentifier NOT NULL CONSTRAINT [df_dim_calendario_id] DEFAULT NEWID(),
    [ano] int NOT NULL,
    [mes] int NOT NULL,
    [nome_mes] nvarchar(30) NOT NULL,
    [data_inicio] date NOT NULL,
    [data_fim] date NOT NULL,
    CONSTRAINT [pk_dim_calendario] PRIMARY KEY ([id]),
    CONSTRAINT [uq_dim_calendario_ano_mes] UNIQUE ([ano], [mes])
);
GO

CREATE TABLE [$(DB_SCHEMA)].[importacao_arquivo] (
    [id] uniqueidentifier NOT NULL CONSTRAINT [df_importacao_arquivo_id] DEFAULT NEWID(),
    [nome_arquivo] nvarchar(500) NOT NULL,
    [caminho_arquivo] nvarchar(max) NULL,
    [status] nvarchar(50) NOT NULL,
    [iniciado_em] datetime2 NOT NULL CONSTRAINT [df_importacao_arquivo_iniciado_em] DEFAULT SYSUTCDATETIME(),
    [finalizado_em] datetime2 NULL,
    [usuario] nvarchar(255) NULL,
    [total_linhas] int NULL,
    [total_erros] int NULL,
    [mensagem] nvarchar(max) NULL,
    CONSTRAINT [pk_importacao_arquivo] PRIMARY KEY ([id]),
    CONSTRAINT [ck_importacao_status] CHECK ([status] IN ('pendente','processando','concluida','concluida_com_erros','erro'))
);
GO

CREATE TABLE [$(DB_SCHEMA)].[importacao_erro] (
    [id] uniqueidentifier NOT NULL CONSTRAINT [df_importacao_erro_id] DEFAULT NEWID(),
    [importacao_id] uniqueidentifier NOT NULL,
    [aba] nvarchar(255) NULL,
    [linha] int NULL,
    [coluna] nvarchar(255) NULL,
    [mensagem] nvarchar(max) NOT NULL,
    [criado_em] datetime2 NOT NULL CONSTRAINT [df_importacao_erro_criado_em] DEFAULT SYSUTCDATETIME(),
    CONSTRAINT [pk_importacao_erro] PRIMARY KEY ([id]),
    CONSTRAINT [fk_importacao_erro_arquivo] FOREIGN KEY ([importacao_id]) REFERENCES [$(DB_SCHEMA)].[importacao_arquivo]([id])
);
GO

CREATE TABLE [$(DB_SCHEMA)].[fato_sellin] (
    [id] uniqueidentifier NOT NULL CONSTRAINT [df_fato_sellin_id] DEFAULT NEWID(),
    [produto_id] uniqueidentifier NULL,
    [rede_id] uniqueidentifier NULL,
    [canal_id] uniqueidentifier NULL,
    [regional_id] uniqueidentifier NULL,
    [divisional_id] uniqueidentifier NULL,
    [uf_id] uniqueidentifier NULL,
    [ano] int NOT NULL,
    [mes] int NOT NULL,
    [valor_rs] decimal(18,4) NULL,
    [quantidade] decimal(18,4) NULL,
    [origem_aba] nvarchar(255) NULL,
    [importacao_id] uniqueidentifier NULL,
    CONSTRAINT [pk_fato_sellin] PRIMARY KEY ([id]),
    CONSTRAINT [fk_fato_sellin_produto] FOREIGN KEY ([produto_id]) REFERENCES [$(DB_SCHEMA)].[dim_produto]([id]),
    CONSTRAINT [fk_fato_sellin_rede] FOREIGN KEY ([rede_id]) REFERENCES [$(DB_SCHEMA)].[dim_rede]([id]),
    CONSTRAINT [fk_fato_sellin_canal] FOREIGN KEY ([canal_id]) REFERENCES [$(DB_SCHEMA)].[dim_canal]([id]),
    CONSTRAINT [fk_fato_sellin_regional] FOREIGN KEY ([regional_id]) REFERENCES [$(DB_SCHEMA)].[dim_regional]([id]),
    CONSTRAINT [fk_fato_sellin_divisional] FOREIGN KEY ([divisional_id]) REFERENCES [$(DB_SCHEMA)].[dim_divisional]([id]),
    CONSTRAINT [fk_fato_sellin_uf] FOREIGN KEY ([uf_id]) REFERENCES [$(DB_SCHEMA)].[dim_uf]([id]),
    CONSTRAINT [fk_fato_sellin_importacao] FOREIGN KEY ([importacao_id]) REFERENCES [$(DB_SCHEMA)].[importacao_arquivo]([id])
);
GO

CREATE TABLE [$(DB_SCHEMA)].[fato_sellout] (
    [id] uniqueidentifier NOT NULL CONSTRAINT [df_fato_sellout_id] DEFAULT NEWID(),
    [produto_id] uniqueidentifier NULL,
    [rede_id] uniqueidentifier NULL,
    [canal_id] uniqueidentifier NULL,
    [regional_id] uniqueidentifier NULL,
    [divisional_id] uniqueidentifier NULL,
    [uf_id] uniqueidentifier NULL,
    [ano] int NOT NULL,
    [mes] int NOT NULL,
    [valor_rs] decimal(18,4) NULL,
    [quantidade] decimal(18,4) NULL,
    [origem_aba] nvarchar(255) NULL,
    [importacao_id] uniqueidentifier NULL,
    CONSTRAINT [pk_fato_sellout] PRIMARY KEY ([id]),
    CONSTRAINT [fk_fato_sellout_produto] FOREIGN KEY ([produto_id]) REFERENCES [$(DB_SCHEMA)].[dim_produto]([id]),
    CONSTRAINT [fk_fato_sellout_rede] FOREIGN KEY ([rede_id]) REFERENCES [$(DB_SCHEMA)].[dim_rede]([id]),
    CONSTRAINT [fk_fato_sellout_canal] FOREIGN KEY ([canal_id]) REFERENCES [$(DB_SCHEMA)].[dim_canal]([id]),
    CONSTRAINT [fk_fato_sellout_regional] FOREIGN KEY ([regional_id]) REFERENCES [$(DB_SCHEMA)].[dim_regional]([id]),
    CONSTRAINT [fk_fato_sellout_divisional] FOREIGN KEY ([divisional_id]) REFERENCES [$(DB_SCHEMA)].[dim_divisional]([id]),
    CONSTRAINT [fk_fato_sellout_uf] FOREIGN KEY ([uf_id]) REFERENCES [$(DB_SCHEMA)].[dim_uf]([id]),
    CONSTRAINT [fk_fato_sellout_importacao] FOREIGN KEY ([importacao_id]) REFERENCES [$(DB_SCHEMA)].[importacao_arquivo]([id])
);
GO

CREATE TABLE [$(DB_SCHEMA)].[fato_estoque] (
    [id] uniqueidentifier NOT NULL CONSTRAINT [df_fato_estoque_id] DEFAULT NEWID(),
    [produto_id] uniqueidentifier NULL,
    [rede_id] uniqueidentifier NULL,
    [canal_id] uniqueidentifier NULL,
    [divisional_id] uniqueidentifier NULL,
    [ano] int NOT NULL,
    [mes] int NOT NULL,
    [quantidade] decimal(18,4) NULL,
    [origem_aba] nvarchar(255) NULL,
    [importacao_id] uniqueidentifier NULL,
    CONSTRAINT [pk_fato_estoque] PRIMARY KEY ([id]),
    CONSTRAINT [fk_fato_estoque_produto] FOREIGN KEY ([produto_id]) REFERENCES [$(DB_SCHEMA)].[dim_produto]([id]),
    CONSTRAINT [fk_fato_estoque_rede] FOREIGN KEY ([rede_id]) REFERENCES [$(DB_SCHEMA)].[dim_rede]([id]),
    CONSTRAINT [fk_fato_estoque_canal] FOREIGN KEY ([canal_id]) REFERENCES [$(DB_SCHEMA)].[dim_canal]([id]),
    CONSTRAINT [fk_fato_estoque_divisional] FOREIGN KEY ([divisional_id]) REFERENCES [$(DB_SCHEMA)].[dim_divisional]([id]),
    CONSTRAINT [fk_fato_estoque_importacao] FOREIGN KEY ([importacao_id]) REFERENCES [$(DB_SCHEMA)].[importacao_arquivo]([id])
);
GO

CREATE TABLE [$(DB_SCHEMA)].[fato_positivacao] (
    [id] uniqueidentifier NOT NULL CONSTRAINT [df_fato_positivacao_id] DEFAULT NEWID(),
    [produto_id] uniqueidentifier NULL,
    [rede_id] uniqueidentifier NULL,
    [canal_id] uniqueidentifier NULL,
    [regional_id] uniqueidentifier NULL,
    [divisional_id] uniqueidentifier NULL,
    [ano] int NOT NULL,
    [mes] int NOT NULL,
    [quantidade] decimal(18,4) NULL,
    [origem_aba] nvarchar(255) NULL,
    [importacao_id] uniqueidentifier NULL,
    CONSTRAINT [pk_fato_positivacao] PRIMARY KEY ([id]),
    CONSTRAINT [fk_fato_positivacao_produto] FOREIGN KEY ([produto_id]) REFERENCES [$(DB_SCHEMA)].[dim_produto]([id]),
    CONSTRAINT [fk_fato_positivacao_rede] FOREIGN KEY ([rede_id]) REFERENCES [$(DB_SCHEMA)].[dim_rede]([id]),
    CONSTRAINT [fk_fato_positivacao_canal] FOREIGN KEY ([canal_id]) REFERENCES [$(DB_SCHEMA)].[dim_canal]([id]),
    CONSTRAINT [fk_fato_positivacao_regional] FOREIGN KEY ([regional_id]) REFERENCES [$(DB_SCHEMA)].[dim_regional]([id]),
    CONSTRAINT [fk_fato_positivacao_divisional] FOREIGN KEY ([divisional_id]) REFERENCES [$(DB_SCHEMA)].[dim_divisional]([id]),
    CONSTRAINT [fk_fato_positivacao_importacao] FOREIGN KEY ([importacao_id]) REFERENCES [$(DB_SCHEMA)].[importacao_arquivo]([id])
);
GO

CREATE TABLE [$(DB_SCHEMA)].[parametro_phase] (
    [id] uniqueidentifier NOT NULL CONSTRAINT [df_parametro_phase_id] DEFAULT NEWID(),
    [canal_id] uniqueidentifier NULL,
    [divisional_id] uniqueidentifier NULL,
    [marca_id] uniqueidentifier NULL,
    [categoria_id] uniqueidentifier NULL,
    [ano] int NOT NULL,
    [mes] int NOT NULL,
    [percentual] decimal(18,8) NOT NULL,
    [importacao_id] uniqueidentifier NULL,
    CONSTRAINT [pk_parametro_phase] PRIMARY KEY ([id]),
    CONSTRAINT [fk_parametro_phase_canal] FOREIGN KEY ([canal_id]) REFERENCES [$(DB_SCHEMA)].[dim_canal]([id]),
    CONSTRAINT [fk_parametro_phase_divisional] FOREIGN KEY ([divisional_id]) REFERENCES [$(DB_SCHEMA)].[dim_divisional]([id]),
    CONSTRAINT [fk_parametro_phase_marca] FOREIGN KEY ([marca_id]) REFERENCES [$(DB_SCHEMA)].[dim_marca]([id]),
    CONSTRAINT [fk_parametro_phase_categoria] FOREIGN KEY ([categoria_id]) REFERENCES [$(DB_SCHEMA)].[dim_categoria]([id]),
    CONSTRAINT [fk_parametro_phase_importacao] FOREIGN KEY ([importacao_id]) REFERENCES [$(DB_SCHEMA)].[importacao_arquivo]([id])
);
GO

CREATE TABLE [$(DB_SCHEMA)].[parametro_base_im] (
    [id] uniqueidentifier NOT NULL CONSTRAINT [df_parametro_base_im_id] DEFAULT NEWID(),
    [produto_id] uniqueidentifier NULL,
    [canal_id] uniqueidentifier NULL,
    [ano] int NOT NULL,
    [mes] int NOT NULL,
    [valor] decimal(18,4) NULL,
    [importacao_id] uniqueidentifier NULL,
    CONSTRAINT [pk_parametro_base_im] PRIMARY KEY ([id]),
    CONSTRAINT [fk_parametro_base_im_produto] FOREIGN KEY ([produto_id]) REFERENCES [$(DB_SCHEMA)].[dim_produto]([id]),
    CONSTRAINT [fk_parametro_base_im_canal] FOREIGN KEY ([canal_id]) REFERENCES [$(DB_SCHEMA)].[dim_canal]([id]),
    CONSTRAINT [fk_parametro_base_im_importacao] FOREIGN KEY ([importacao_id]) REFERENCES [$(DB_SCHEMA)].[importacao_arquivo]([id])
);
GO

CREATE TABLE [$(DB_SCHEMA)].[de_para] (
    [id] uniqueidentifier NOT NULL CONSTRAINT [df_de_para_id] DEFAULT NEWID(),
    [codigo_origem] nvarchar(100) NOT NULL,
    [codigo_destino] nvarchar(100) NULL,
    [material] nvarchar(500) NULL,
    [marca] nvarchar(255) NULL,
    [observacao] nvarchar(500) NULL,
    CONSTRAINT [pk_de_para] PRIMARY KEY ([id])
);
GO

CREATE TABLE [$(DB_SCHEMA)].[cenario] (
    [id] uniqueidentifier NOT NULL CONSTRAINT [df_cenario_id] DEFAULT NEWID(),
    [nome] nvarchar(255) NOT NULL,
    [descricao] nvarchar(max) NULL,
    [status] nvarchar(50) NOT NULL CONSTRAINT [df_cenario_status] DEFAULT 'rascunho',
    [criado_por] nvarchar(255) NULL,
    [criado_em] datetime2 NOT NULL CONSTRAINT [df_cenario_criado_em] DEFAULT SYSUTCDATETIME(),
    [atualizado_em] datetime2 NULL,
    [cenario_base_id] uniqueidentifier NULL,
    [bloqueado] bit NOT NULL CONSTRAINT [df_cenario_bloqueado] DEFAULT 0,
    CONSTRAINT [pk_cenario] PRIMARY KEY ([id]),
    CONSTRAINT [ck_cenario_status] CHECK ([status] IN ('rascunho','em_analise','aprovado','congelado')),
    CONSTRAINT [fk_cenario_base] FOREIGN KEY ([cenario_base_id]) REFERENCES [$(DB_SCHEMA)].[cenario]([id])
);
GO

CREATE TABLE [$(DB_SCHEMA)].[cenario_versao] (
    [id] uniqueidentifier NOT NULL CONSTRAINT [df_cenario_versao_id] DEFAULT NEWID(),
    [cenario_id] uniqueidentifier NOT NULL,
    [numero_versao] int NOT NULL,
    [descricao] nvarchar(max) NULL,
    [criado_por] nvarchar(255) NULL,
    [criado_em] datetime2 NOT NULL CONSTRAINT [df_cenario_versao_criado_em] DEFAULT SYSUTCDATETIME(),
    [metadata_json] nvarchar(max) NULL,
    CONSTRAINT [pk_cenario_versao] PRIMARY KEY ([id]),
    CONSTRAINT [fk_cenario_versao_cenario] FOREIGN KEY ([cenario_id]) REFERENCES [$(DB_SCHEMA)].[cenario]([id])
);
GO

CREATE TABLE [$(DB_SCHEMA)].[cenario_ajuste_divisional] (
    [id] uniqueidentifier NOT NULL CONSTRAINT [df_cenario_ajuste_divisional_id] DEFAULT NEWID(),
    [cenario_id] uniqueidentifier NOT NULL,
    [canal] nvarchar(255) NOT NULL,
    [divisional] nvarchar(255) NOT NULL,
    [codigo_sku] nvarchar(100) NOT NULL,
    [ano] int NOT NULL,
    [mes] int NOT NULL,
    [valor_contribuicao_comercial] decimal(18,4) NULL,
    [valor_orcamento] decimal(18,4) NULL,
    [observacao] nvarchar(100) NULL,
    [considerar_novo_valor] bit NOT NULL CONSTRAINT [df_ajuste_divisional_considerar] DEFAULT 0,
    [valor_base] decimal(18,4) NULL,
    [valor_final_aplicado] decimal(18,4) NULL,
    [usuario_alteracao] nvarchar(255) NULL,
    [data_alteracao] datetime2 NULL,
    CONSTRAINT [pk_cenario_ajuste_divisional] PRIMARY KEY ([id]),
    CONSTRAINT [fk_ajuste_divisional_cenario] FOREIGN KEY ([cenario_id]) REFERENCES [$(DB_SCHEMA)].[cenario]([id]),
    CONSTRAINT [uq_ajuste_divisional_chave_mes] UNIQUE ([cenario_id], [canal], [divisional], [codigo_sku], [ano], [mes])
);
GO

CREATE TABLE [$(DB_SCHEMA)].[cenario_ajuste_rede] (
    [id] uniqueidentifier NOT NULL CONSTRAINT [df_cenario_ajuste_rede_id] DEFAULT NEWID(),
    [cenario_id] uniqueidentifier NOT NULL,
    [rede] nvarchar(255) NOT NULL,
    [codigo_sku] nvarchar(100) NOT NULL,
    [ano] int NOT NULL,
    [mes] int NOT NULL,
    [tipo_medida] nvarchar(100) NOT NULL,
    [valor] decimal(18,4) NULL,
    [usuario_alteracao] nvarchar(255) NULL,
    [data_alteracao] datetime2 NULL,
    CONSTRAINT [pk_cenario_ajuste_rede] PRIMARY KEY ([id]),
    CONSTRAINT [fk_ajuste_rede_cenario] FOREIGN KEY ([cenario_id]) REFERENCES [$(DB_SCHEMA)].[cenario]([id]),
    CONSTRAINT [uq_ajuste_rede_chave_mes] UNIQUE ([cenario_id], [rede], [codigo_sku], [ano], [mes], [tipo_medida])
);
GO

CREATE TABLE [$(DB_SCHEMA)].[cenario_resultado_mensal] (
    [id] uniqueidentifier NOT NULL CONSTRAINT [df_cenario_resultado_mensal_id] DEFAULT NEWID(),
    [cenario_id] uniqueidentifier NOT NULL,
    [produto_id] uniqueidentifier NULL,
    [rede_id] uniqueidentifier NULL,
    [canal_id] uniqueidentifier NULL,
    [regional_id] uniqueidentifier NULL,
    [divisional_id] uniqueidentifier NULL,
    [uf_id] uniqueidentifier NULL,
    [ano] int NOT NULL,
    [mes] int NOT NULL,
    [tipo_indicador] nvarchar(100) NOT NULL,
    [tipo_medida] nvarchar(100) NOT NULL,
    [valor] decimal(18,4) NULL,
    [valor_base] decimal(18,4) NULL,
    [variacao_abs] decimal(18,4) NULL,
    [variacao_pct] decimal(18,8) NULL,
    [calculado_em] datetime2 NOT NULL CONSTRAINT [df_resultado_mensal_calculado_em] DEFAULT SYSUTCDATETIME(),
    CONSTRAINT [pk_cenario_resultado_mensal] PRIMARY KEY ([id]),
    CONSTRAINT [fk_resultado_mensal_cenario] FOREIGN KEY ([cenario_id]) REFERENCES [$(DB_SCHEMA)].[cenario]([id]),
    CONSTRAINT [fk_resultado_mensal_produto] FOREIGN KEY ([produto_id]) REFERENCES [$(DB_SCHEMA)].[dim_produto]([id]),
    CONSTRAINT [fk_resultado_mensal_rede] FOREIGN KEY ([rede_id]) REFERENCES [$(DB_SCHEMA)].[dim_rede]([id]),
    CONSTRAINT [fk_resultado_mensal_canal] FOREIGN KEY ([canal_id]) REFERENCES [$(DB_SCHEMA)].[dim_canal]([id]),
    CONSTRAINT [fk_resultado_mensal_regional] FOREIGN KEY ([regional_id]) REFERENCES [$(DB_SCHEMA)].[dim_regional]([id]),
    CONSTRAINT [fk_resultado_mensal_divisional] FOREIGN KEY ([divisional_id]) REFERENCES [$(DB_SCHEMA)].[dim_divisional]([id]),
    CONSTRAINT [fk_resultado_mensal_uf] FOREIGN KEY ([uf_id]) REFERENCES [$(DB_SCHEMA)].[dim_uf]([id])
);
GO

CREATE TABLE [$(DB_SCHEMA)].[cenario_resultado_agregado] (
    [id] uniqueidentifier NOT NULL CONSTRAINT [df_cenario_resultado_agregado_id] DEFAULT NEWID(),
    [cenario_id] uniqueidentifier NOT NULL,
    [nivel_agregacao] nvarchar(100) NOT NULL,
    [chave_agregacao] nvarchar(500) NOT NULL,
    [ano] int NOT NULL,
    [mes] int NOT NULL,
    [tipo_indicador] nvarchar(100) NOT NULL,
    [tipo_medida] nvarchar(100) NOT NULL,
    [valor] decimal(18,4) NULL,
    [calculado_em] datetime2 NOT NULL CONSTRAINT [df_resultado_agregado_calculado_em] DEFAULT SYSUTCDATETIME(),
    CONSTRAINT [pk_cenario_resultado_agregado] PRIMARY KEY ([id]),
    CONSTRAINT [fk_resultado_agregado_cenario] FOREIGN KEY ([cenario_id]) REFERENCES [$(DB_SCHEMA)].[cenario]([id])
);
GO

CREATE TABLE [$(DB_SCHEMA)].[cenario_log_alteracao] (
    [id] uniqueidentifier NOT NULL CONSTRAINT [df_cenario_log_alteracao_id] DEFAULT NEWID(),
    [cenario_id] uniqueidentifier NOT NULL,
    [entidade] nvarchar(100) NOT NULL,
    [entidade_id] uniqueidentifier NULL,
    [campo] nvarchar(255) NOT NULL,
    [valor_anterior] nvarchar(max) NULL,
    [valor_novo] nvarchar(max) NULL,
    [usuario] nvarchar(255) NULL,
    [data_alteracao] datetime2 NOT NULL CONSTRAINT [df_cenario_log_data_alteracao] DEFAULT SYSUTCDATETIME(),
    CONSTRAINT [pk_cenario_log_alteracao] PRIMARY KEY ([id]),
    CONSTRAINT [fk_cenario_log_cenario] FOREIGN KEY ([cenario_id]) REFERENCES [$(DB_SCHEMA)].[cenario]([id])
);
GO

CREATE TABLE [$(DB_SCHEMA)].[log_auditoria] (
    [id] uniqueidentifier NOT NULL CONSTRAINT [df_log_auditoria_id] DEFAULT NEWID(),
    [usuario_id] uniqueidentifier NULL,
    [usuario_nome] nvarchar(255) NULL,
    [entidade] nvarchar(100) NOT NULL,
    [entidade_id] uniqueidentifier NULL,
    [acao] nvarchar(100) NOT NULL,
    [campo] nvarchar(255) NULL,
    [valor_anterior] nvarchar(max) NULL,
    [valor_novo] nvarchar(max) NULL,
    [metadata_json] nvarchar(max) NULL,
    [data_evento] datetime2 NOT NULL CONSTRAINT [df_log_auditoria_data_evento] DEFAULT SYSUTCDATETIME(),
    CONSTRAINT [pk_log_auditoria] PRIMARY KEY ([id]),
    CONSTRAINT [fk_log_auditoria_usuario] FOREIGN KEY ([usuario_id]) REFERENCES [$(DB_SCHEMA)].[usuario]([id])
);
GO
