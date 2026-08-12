# Estratégia de performance

## Recálculo incremental

Ao salvar ajustes divisionais ou de redes, o backend identifica os escopos
`cenario_id + ano + mes + indicador + medida`. Apenas esses resultados mensais e
seus derivados de giro/dias de estoque são removidos e reconstruídos.

O recálculo completo permanece disponível em:

- `POST /api/cenarios/{id}/recalcular`
- `POST /api/cenarios/{id}/calcular` por compatibilidade.

O recálculo de escopo pode ser chamado em:

- `POST /api/cenarios/{id}/recalcular-escopo`.

## Cache

O Painel usa cache em memória por cenário, filtros, medida, unidade, ano e mês de
corte. O cache do cenário é invalidado após recálculo incremental ou completo.

Em implantação com mais de um processo, substituir o dicionário local por Redis ou
outro cache compartilhado.

## Índices

A migration `0003_bases_staging` adiciona índices por:

- cenário, indicador, medida, ano e mês;
- cenário e dimensões principais;
- canal, divisional, rede, produto e UF nas tabelas fato;
- importação, ano e mês nas tabelas de staging.

## Medição

Os serviços registram:

- tempo total do recálculo completo;
- quantidade de escopos e tempo do recálculo incremental.

Os logs não incluem valores comerciais nem credenciais.

## Limites

O recálculo incremental atual recompõe totais mensais globais. A próxima evolução é
persistir e recalcular o grão completo canal/divisional/rede/UF/SKU, necessário para
distribuição de Redes por peso e rankings detalhados.
## Grade de colaboração divisional

A grade regional é paginada por grupos de SKU/canal/divisional e filtra no backend por
cenário, ciclo, canal, divisional, marca, SKU e busca textual.

Tipo e unidade não são filtros nessa tela: a colaboração é sempre Sell-Out em unidades
e o bloco completo de indicadores é exibido por padrão.

Diretrizes aplicadas:

- não carregar todos os SKUs de uma vez;
- salvar células em lote;
- recalcular escopos impactados após persistência;
- reutilizar fatos e parâmetros existentes para linhas de referência;
- manter o valor oficial no backend, com total/média temporários no frontend apenas para feedback.

Próximas otimizações:

- cachear linhas de referência por ciclo/filtro;
- substituir a paginação simples por virtualização quando o volume exigir;
- evoluir o recálculo incremental para granularidade completa canal/divisional/SKU.
