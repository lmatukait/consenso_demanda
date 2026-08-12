# Auditoria da implementação atual

Data: 2026-06-11

## Visão geral

O projeto é um monorepo simples com:

- backend FastAPI, SQLAlchemy e Alembic em `apps/api`;
- frontend Next.js/React em `apps/web`;
- SQL Server configurado por `.env`;
- scripts operacionais PowerShell em `scripts/windows`;
- planilha original e bases operacionais separadas na raiz do projeto.

## Backend existente

O backend já possuía modelos de dimensões, fatos, cenários, ajustes colaborativos,
resultados mensais/agregados, importações e auditoria. Também já existiam endpoints
de cenários, ajustes, Painel, dimensões e importação do workbook completo.

O motor anterior agregava fatos somente por ano/mês/indicador/medida. Embora a
tabela `cenario_resultado_mensal` tivesse FKs para o grão detalhado, o cálculo
gravava apenas linhas globais, sem `produto_id`, canal, divisional, rede ou UF.

## Frontend existente

O frontend já renderizava:

- seleção e duplicação de cenários;
- matriz do Painel;
- grade colaborativa de divisionais;
- grade colaborativa de redes;
- salvamento em lote e recálculo completo manual.

As regras principais eram calculadas no backend. A tela ainda mantém cálculos
visuais de prévia para edição, mas o valor persistido e o Painel são obtidos pela API.

## Pontos corretos encontrados

- `Observação = Orçamento` é normalizada sem diferenciar caixa, espaços ou acentos.
- `Considerar Novo Valor = false` preserva o valor base.
- A chave divisional preserva canal + divisional + SKU + ano + mês.
- Cenários congelados ou bloqueados não podem ser editados.
- Total, média em 12 meses, YTD, YTG e trimestres já tinham testes unitários.
- A API não depende do Excel instalado e usa `openpyxl`.
- Credenciais são lidas do `.env`; o `.env.example` foi sanitizado nesta etapa.

## Divergências encontradas

- A importação operacional dependia do workbook completo.
- Não havia staging para as dez bases separadas.
- Salvar uma colaborativa apenas invalidava cache; os resultados persistidos não
  eram recalculados até a ação manual.
- `Real.+FCT` e `Real.+I.M.` usavam a mesma série no portal.
- O nome `Real.+M.A` divergia da linha `Real.+I.M.` da planilha.
- O resultado mensal não identificava explicitamente o bloco de cálculo.
- O cálculo completo continua global; o grão físico detalhado previsto pela tabela
  ainda precisa ser materializado para paridade integral da aba de previsão.
- O ajuste de Redes era somado como total. A distribuição granular por peso da
  planilha ainda depende da materialização detalhada.

## Alterações desta etapa

- Importador da pasta `bases/` com validação prévia de todos os arquivos.
- Normalização de cabeçalhos, números brasileiros, meses em texto e formato wide.
- Dez tabelas de staging e carga para fatos/dimensões.
- Recálculo incremental por ano/mês/indicador/medida após alterações colaborativas.
- Campo `bloco` em `cenario_resultado_mensal`.
- Linha `Real.+I.M.` separada, usando Base IM depois do mês de corte.
- CLI de reconciliação do Painel e das cargas separadas.
- Relatórios CSV/Markdown e tolerâncias configuráveis.
- Índices adicionais para filtros e agregações no SQL Server.

## Riscos técnicos

- A planilha está com cálculo manual, dois links externos e fórmulas com `#REF!`.
  Valores cacheados não devem ser tratados como verdade absoluta nesses pontos.
- A carga completa contém mais de um milhão de linhas; a primeira importação pode
  ser longa e deve ser executada fora do horário crítico.
- O cache do Painel ainda é local ao processo. Em múltiplos workers será necessário
  Redis ou cache compartilhado.
- O arquivo `sellin_25_26.xlsx` presente na auditoria contém somente 2026. A ausência
  de 2025 deve aparecer na reconciliação e ser validada com a área responsável.

## Validação executada

Em 2026-06-11, a migração foi aplicada ao SQL Server configurado, as dez bases foram
importadas sem erros de linha e o recálculo completo do cenário base terminou em
6,03 segundos. Foram processados 379 indicadores mensais, 18.792 ajustes divisionais
e 69.216 ajustes de redes.

A suíte final possui 45 testes aprovados. Ruff, TypeScript e ESLint também passaram.
A reconciliação registrou 160 comparações do Painel: 6 aprovadas, 8 médias e 146
altas. Os desvios permanecem visíveis porque dependem de correção ou validação das
fontes, não de arredondamento do motor.

## Próximos ajustes recomendados

1. Materializar `cenario_resultado_mensal` no grão canal/divisional/rede/UF/SKU.
2. Traduzir os blocos completos de Phase, estoque projetado, preço e orçamento.
3. Aplicar o peso de representatividade de Redes no grão, em vez de overlay global.
4. Validar com negócio os `#REF!`, links externos e períodos faltantes.
5. Medir importação e recálculo em ambiente SQL Server representativo.
