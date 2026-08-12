# Regras de calculo

## Valor aplicado

Funcao implementada:

```python
calcular_valor_aplicado(
    observacao,
    considerar_novo_valor,
    valor_contribuicao,
    valor_orcamento,
    valor_base,
)
```

Regra:

- Se `considerar_novo_valor` for falso, retorna `valor_base`.
- Se `observacao` for `Orçamento`, retorna `valor_orcamento`.
- Caso contrario, retorna `valor_contribuicao`.

## Observacao

Na planilha, `Observação = Orçamento` muda a fonte do valor aplicado para o bloco de orçamento/revisado. No portal, a coluna deve ser um select com pelo menos:

- Contribuição Comercial.
- Orçamento.

Internamente, pode ser tratada como `observacao`, `fonte_valor` ou `origem_valor`.

## Considerar Novo Valor

Na planilha, o valor textual `SIM` habilita a entrada colaborativa. No portal, isso vira booleano:

- `true`: usa ajuste colaborativo.
- `false`: ignora ajuste e usa base/projecao.

## Chave divisional

A chave preservada e:

```text
Canal + Divisional + Codigo
```

No banco, a unicidade operacional esta em:

```text
cenario_id + canal + divisional + codigo_sku + ano + mes
```

## Regra especial Redes

Quando:

- `considerar_novo_valor = true`;
- `canal = Redes`;
- `observacao != Orçamento`;

o motor pode aplicar valores da `Colaborativa Redes`, distribuindo para o nivel granular por peso de representatividade.

Funcao inicial implementada:

```python
deve_aplicar_ajuste_rede(canal, observacao, considerar_novo_valor)
```

## Real.+FCT e Real.+I.M.

- `Real.+FCT` usa, até o mês de corte do último ciclo aberto, exclusivamente os
  fatos realizados importados, sem ajuste divisional, colaboração ou residual.
- Na exibição em valor, os fatos de Sell-In e Sell-Out usam o `valor_rs` das
  mesmas bases do realizado em unidades. Os meses projetados convertem as
  unidades pelo preço de Sell-In ou Sell-Out de `Preço - Consenso Demanda.xlsx`.
- `Real.+I.M.` usa essa mesma série realizada pura até o corte e troca os meses
  seguintes pela `Base IM`.
- Como a Base IM não possui valor, sua conversão usa o preço implícito do
  orçamento detalhado por SKU, mês e grupo de canal: `Sell-Out R$ / Sell-Out Un`
  da aba `Previsão Vendas - Rede|UF|SKU`.
- O residual contém linhas da aba granular sem chave editável em Colaborativa
  Divisionais, como SKUs consolidados em `xxx`, Amazon e linhas especiais de
  pipeline. Ele fica persistido no cenário e não é relido durante a consulta.
- O bootstrap desse bloco é executado uma vez com:

```powershell
python -m app.importers.planning_residual --workbook "<arquivo Final.xlsx>" `
  --scenario-id "<cenario_id>"
```

- Recálculos completos ou incrementais substituem somente o bloco `RealFCT` e
  preservam `ResidualPlanejamento`.
- A Base IM considera somente os canais operacionais `INDEPENDENTE` e `REDES`.
  Linhas com canal de apoio, como `-`, não entram no agregado do Painel.
- A planilha chama a linha de `Real.+I.M.`; o nome antigo `Real.+M.A` foi removido.

## Projeção 2027

A planilha não aplica uma única regra de Phase para todos os canais:

- `ED` usa Sell-In 2027 faseado por marca, com estoque-alvo e acréscimos de
  lançamento;
- `OPL` e `Redes` usam a Base IM 2027 distribuída por pesos granulares de
  canal, divisional, rede, UF e SKU;
- o Phase 2027 cobre janeiro a outubro e redistribui 100% do total nesses dez
  meses.

O cálculo simplificado que aplica Phase diretamente sobre o orçamento 2026 não é
equivalente. A implementação definitiva requer importar `Meses Estoque`,
materializar os pesos de representatividade e calcular a projeção no grão mensal.

## Recálculo após colaboração

Salvar uma célula colaborativa agora dispara recálculo por ano, mês, indicador e
medida, atualiza resultados persistidos, derivados e invalida o cache do Painel.

## Pendências

- Mapear cada bloco de colunas da aba principal para indicador canonico.
- Confirmar tratamento de celulas vazias.
- Validar formulas de giro, dias de estoque, YGO/YTG e positivacao contra amostras reais da planilha.
- Materializar o cálculo completo por canal, divisional, rede, UF e SKU.
- Distribuir Colaborativa Redes usando os pesos granulares da aba de previsão.
- Confirmar fórmulas com links externos e referências quebradas no workbook.

## Implementacao atual do motor

O endpoint `POST /api/cenarios/{id}/calcular`:

- agrega fatos importados de Sell-In, Sell-Out, estoque e positivacao por ano/mes;
- aplica ajustes divisionais como delta entre `valor_final_aplicado` e `valor_base`;
- aplica ajustes de redes quando existe ajuste divisional habilitado para Canal = Redes e Observação diferente de Orçamento;
- calcula `giro` como `sellout_qtde / estoque`;
- calcula `dias_estoque` como `(estoque / sellout_qtde) * 30`;
- grava resultados em `cenario_resultado_mensal` e `cenario_resultado_agregado`.

## Painel dinamico

O endpoint `GET /api/cenarios/{id}/painel/matriz` nao deve disparar recalcule completo do cenario. Para baixa latencia em reuniao, ele monta a matriz com a seguinte ordem de fontes:

- resultados mensais ja persistidos, quando existirem;
- fatos historicos importados, como fallback para linhas historicas;
- `valor_base`, `valor_final_aplicado` e `valor_orcamento` da `Colaborativa Divisionais` para linhas de cenario e orcamento;
- ajustes aplicaveis da `Colaborativa Redes` somente quando a regra especial de Canal = Redes permitir;
- cache em memoria por cenario, filtros, medida, unidade e mes de corte.
- a chave do cache inclui a data da importacao concluida mais recente, para que
  reimportacoes feitas pelo CLI sejam refletidas sem reutilizar fatos antigos.

Alteracoes salvas em `Colaborativa Divisionais` ou `Colaborativa Redes` invalidam o cache do painel. O recalcule completo permanece como acao explicita pelo endpoint `/calcular`.

## Colaborativa Divisionais em matriz

A tela `Colaborativa Divisionais` replica o formato operacional da planilha com uma linha por:

```text
tipo_indicador + tipo_medida + canal + divisional + codigo_sku + ano
```

Os meses Jan-Dez aparecem como colunas visuais, mas o envio ao backend continua normalizado em linhas mensais. Para o mes de corte atual `4`, os meses Jan-Abr ficam bloqueados como realizados/base e os meses Mai-Dez ficam editaveis.

Ao salvar:

- cada celula mensal alterada vira um item de `cenario_ajuste_divisional`;
- cada mes editavel permite selecionar `Colaborativa`, `Orcamento` ou `IM`;
- somente a origem `Colaborativa` permite editar manualmente o valor;
- `Orcamento` grava a observacao correspondente e mantem o valor orcamentario bloqueado;
- `IM` desabilita o novo valor e grava como base o IM rateado da propria linha;
- o backend recalcula `valor_final_aplicado` pela regra oficial;
- o cache do painel do cenario e invalidado;
- o frontend recarrega `/api/cenarios/{id}/painel/matriz`.

Como `base_im.xlsx` possui grao SKU + grupo de canal + mes, o valor exibido na
celula divisional e rateado entre as linhas equivalentes pela participacao da
contribuicao comercial. `ED` e `OPL` compartilham o total `INDEPENDENTE`; `REDES`
usa o total `REDES`. Se todos os pesos forem zero, o total e dividido igualmente.
O rateio preserva exatamente o total da Base IM e evita repeti-lo em cada divisional.

Essa abordagem evita recalcular a planilha inteira a cada leitura do painel. O proximo passo de performance e mover o agrupamento da grade colaborativa para um endpoint paginado/pivotado no backend, mantendo debounce ou botao `Aplicar alteracoes` para edicoes em massa.
## Regras da colaboração por Divisional

A tela regional salva valores em ciclo colaborativo, mas o cálculo permanece apoiado em
`cenario_ajuste_divisional`.

Fluxo:

1. usuário edita apenas meses futuros do ciclo aberto;
2. backend grava `colaboracao_ajuste_divisional`;
3. backend espelha a posição corrente em `cenario_ajuste_divisional`;
4. `valor_final_aplicado` é calculado por `calcular_valor_aplicado`;
5. recálculo de escopo atualiza resultados mensais e invalida o cache do Painel.

Regra oficial:

- se `considerar_novo_valor=false`, usar `valor_base`;
- se Observação normalizada for `orcamento`, usar `valor_orcamento`;
- caso contrário, usar `valor_contribuicao_comercial`.
