:setvar DB_SCHEMA "dbo"

CREATE INDEX [ix_fato_sellin_consulta]
ON [$(DB_SCHEMA)].[fato_sellin] ([ano], [mes], [produto_id], [canal_id]);
GO

CREATE INDEX [ix_fato_sellout_consulta]
ON [$(DB_SCHEMA)].[fato_sellout] ([ano], [mes], [produto_id], [canal_id]);
GO

CREATE INDEX [ix_fato_estoque_consulta]
ON [$(DB_SCHEMA)].[fato_estoque] ([ano], [mes], [produto_id], [canal_id]);
GO

CREATE INDEX [ix_fato_positivacao_consulta]
ON [$(DB_SCHEMA)].[fato_positivacao] ([ano], [mes], [produto_id], [canal_id]);
GO

CREATE INDEX [ix_ajuste_divisional_lookup]
ON [$(DB_SCHEMA)].[cenario_ajuste_divisional] ([cenario_id], [canal], [divisional], [codigo_sku], [ano], [mes]);
GO

CREATE INDEX [ix_ajuste_rede_lookup]
ON [$(DB_SCHEMA)].[cenario_ajuste_rede] ([cenario_id], [rede], [codigo_sku], [ano], [mes], [tipo_medida]);
GO

CREATE INDEX [ix_resultado_mensal_consulta]
ON [$(DB_SCHEMA)].[cenario_resultado_mensal] ([cenario_id], [ano], [mes], [tipo_indicador]);
GO

CREATE INDEX [ix_resultado_agregado_consulta]
ON [$(DB_SCHEMA)].[cenario_resultado_agregado] ([cenario_id], [ano], [mes], [nivel_agregacao]);
GO

CREATE INDEX [ix_cenario_log_alteracao]
ON [$(DB_SCHEMA)].[cenario_log_alteracao] ([cenario_id], [data_alteracao]);
GO

CREATE INDEX [ix_de_para_codigo_origem]
ON [$(DB_SCHEMA)].[de_para] ([codigo_origem]);
GO
