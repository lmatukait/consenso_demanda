# Modelo de banco

## Padroes

- Banco principal: Microsoft SQL Server.
- Schema padrao: `dbo`.
- IDs principais: `uniqueidentifier`.
- Datas: `datetime2`.
- Valores: `decimal(18,4)` ou `decimal(18,8)` para percentuais.
- Meses ficam normalizados em linhas: `ano`, `mes`, `valor`.

## Dimensoes

- `dim_produto`: SKU, material, codigos de barra, marca, categoria, submarca, lancamento e classificacao.
- `dim_rede`: redes comerciais.
- `dim_canal`: canais como Redes, OPL, ED.
- `dim_regional`: regionais.
- `dim_divisional`: divisionais, opcionalmente ligadas a regional.
- `dim_uf`: UFs, opcionalmente ligadas a regional.
- `dim_calendario`: ano, mes e datas de inicio/fim.
- `dim_marca`: marcas.
- `dim_categoria`: categorias.

## Fatos

- `fato_sellin`: Sell-In em valor e quantidade.
- `fato_sellout`: Sell-Out em valor e quantidade.
- `fato_estoque`: estoque em quantidade.
- `fato_positivacao`: positivacao.

Cada fato possui chaves opcionais para produto, rede, canal, regional, divisional, UF, ano, mes e importacao.

## Parametros

- `parametro_phase`: percentuais de faseamento.
- `parametro_base_im`: valores da Base IM por produto/canal/mes.
- `de_para`: mapeamentos de codigo/material observados na planilha.

## Cenarios

- `cenario`: entidade principal, com status `rascunho`, `em_analise`, `aprovado` ou `congelado`.
- `cenario_versao`: snapshots/logica de versionamento.
- `cenario_ajuste_rede`: ajuste mensal por rede, SKU e tipo de medida.
- `cenario_ajuste_divisional`: ajuste mensal por canal, divisional e SKU.
  Tambem possui `tipo_indicador`, `tipo_medida`, `material` e `descricao` para preservar os campos funcionais da aba colaborativa.
- `cenario_resultado_mensal`: resultados calculados em granularidade mensal.
- `cenario_resultado_agregado`: resultados por nivel agregado.
- `cenario_log_alteracao`: historico de alteracoes por campo.

## Importacoes

- `importacao_arquivo`: metadados de processamento do Excel.
- `importacao_erro`: erros por aba, linha e coluna.

## Auditoria

- `usuario`: usuarios reconhecidos pela aplicacao.
- `log_auditoria`: trilha generica de eventos.

## Indices principais

- `cenario_ajuste_divisional`: `cenario_id, canal, divisional, codigo_sku, ano, mes`.
  Na versao atual, a chave efetiva inclui tambem `tipo_indicador` e `tipo_medida`.
- `cenario_ajuste_rede`: `cenario_id, rede, codigo_sku, ano, mes, tipo_medida`.
- Fatos: `ano, mes, produto_id, canal_id`.
- Resultados: `cenario_id, ano, mes, tipo_indicador`.
- Logs: `cenario_id, data_alteracao`.

## Scripts

- Migration Alembic: `apps/api/migrations/versions/0001_initial_schema.py`.
- SQL manual: `infra/sql/001_create_schema.sql`, `002_create_indexes.sql`, `003_seed_initial_data.sql`.
## Colaboração por Divisional

A migration `0006_colaboracao_divisional` adiciona:

- `colaboracao_ciclo`: ciclo colaborativo com ano, mês de corte, mês inicial editável, status e bloqueio.
- `colaboracao_ajuste_divisional`: histórico normalizado por cenário, ciclo, indicador, medida, canal, divisional, SKU, ano e mês.

O motor de cálculo continua consumindo `cenario_ajuste_divisional`. Ao salvar na tela
regional, o serviço grava o histórico no ciclo e espelha o valor atual em
`cenario_ajuste_divisional`, preservando compatibilidade com o cálculo existente.
