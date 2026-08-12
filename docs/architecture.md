# Arquitetura

## Visao geral

O portal substitui a planilha por uma aplicacao web com frontend Next.js, backend FastAPI e SQL Server. O Excel passa a ser fonte de importacao e auditoria; as regras de negocio ficam no backend Python.

## Frontend

- Next.js + React + TypeScript em `apps/web`.
- Tela inicial orientada ao Painel executivo.
- Componentes para KPIs, filtros, graficos e tabelas colaborativas.
- Build `standalone` para facilitar execucao como servico no Windows.

## Backend

- FastAPI em `apps/api`.
- Configuracao via `.env`, sem credenciais fixas.
- SQLAlchemy + pyodbc para SQL Server.
- Alembic para migrations.
- Motor de calculo separado em `app/calculation`.

## Banco

- SQL Server como banco principal.
- Schema padrao `dbo`, configuravel via `DB_SCHEMA`.
- Meses armazenados em linhas, nunca como colunas Jan/Fev/Mar em tabelas de fatos.
- IDs principais como `uniqueidentifier`.
- Valores financeiros e quantitativos como `decimal(18,4)` ou maior.

## Motor de calculo

O motor deve:

- carregar dados historicos e parametros;
- aplicar ajustes de redes e divisionais;
- respeitar `Observação` e `Considerar Novo Valor`;
- aplicar regra especial do canal Redes;
- gerar resultados mensais e agregados para dashboards.

## Cache

Redis nao e obrigatorio na primeira versao. A arquitetura deve permitir cache em memoria em desenvolvimento e Redis futuramente, sem acoplar a regra de negocio.

## Fluxo de simulacao

1. Usuario seleciona ou duplica um cenario.
2. Usuario edita ajustes colaborativos.
3. API valida se o cenario esta editavel.
4. API grava somente os ajustes mensais alterados e recalcula `valor_final_aplicado`.
5. Cache do painel do cenario e invalidado.
6. Frontend recarrega a matriz executiva ja filtrada.
7. Recalculo completo para resultados mensais/agregados permanece como acao explicita.
8. Alteracoes sao registradas em log.

## Performance em reuniao

- A leitura de `/painel/matriz` nao dispara recalculo completo.
- A grade `Colaborativa Divisionais` mostra Jan-Dez, mas persiste meses como linhas normalizadas.
- O envio de alteracoes e feito em lote, preservando edicao em massa.
- O cache em memoria e chaveado por cenario, filtros, medida, unidade e mes de corte.
- A invalidacao ocorre por cenario quando ajustes de redes ou divisionais sao salvos.

## Windows Server

Scripts PowerShell em `scripts/windows` fazem instalacao, migracao e execucao. Servicos podem ser registrados com NSSM.
