# Auditoria da planilha

Arquivo auditado: `Prévia Orçamento 2026 - Mai.26 (Final).xlsx`

Data da auditoria inicial: 2026-05-22

Metodo usado: leitura direta do arquivo `.xlsx` como Open XML, sem depender de Excel instalado. A aba principal `Previsão Vendas - Rede|UF|SKU` tem cerca de 1,16 GB descompactada dentro do workbook, entao a leitura foi feita por streaming.

## Abas encontradas

| Aba | Dimensao | Tamanho XML aprox. | Funcao provavel |
| --- | ---: | ---: | --- |
| Colaborativa Divisionais | A1:CA1866 | 11,99 MB | Entrada colaborativa por Canal + Divisional + SKU |
| Painel | B1:BW535 | 1,49 MB | Dashboard executivo |
| Gráfico | A1:S30 | ~0 MB | Apoio para visualizacoes |
| Previsão Vendas - SKU | B1:HR278 | 5,29 MB | Visao consolidada por SKU |
| Colaborativa Redes | A1:Y5506 | 4,74 MB | Entrada colaborativa por Rede + SKU |
| Previsão Vendas - Rede\|UF\|SKU | A1:MZ21974 | 1159,35 MB | Motor principal de calculo |
| SellIn R$\|Qtde | A1:AE433620 | 278,44 MB | Historico/fato de Sell-In |
| SellIn R$\|Qtde 23\|24 | A1:AE639856 | 409,23 MB | Historico complementar de Sell-In |
| SellOut R$\|Qtde - OPL | A1:T506364 | 213,97 MB | Historico/fato de Sell-Out OPL |
| SellOut R$ - Redes | A1:BT5157 | 11,48 MB | Historico Sell-Out Redes em valor |
| SellOut Qtde - Redes | A1:BT5157 | 10,36 MB | Historico Sell-Out Redes em quantidade |
| Estoque Qtde - Redes | A1:K2047 | 0,71 MB | Estoque Redes |
| Estoque Qtde - OPL | A1:K6244 | 2,08 MB | Estoque OPL |
| Meses Estoque | A1:P273 | 0,13 MB | Parametros de meses de estoque |
| Base IM | A1:AF533 | 1,00 MB | Parametros Base IM por material/canal/mes |
| Phase | A1:AL94 | 0,19 MB | Parametros de faseamento |
| DePara | A1:E257 | 0,06 MB | Mapeamento de SKU/material |
| Positivação | A1:Q69857 | 26,80 MB | Historico de positivacao |
| Positivação - Redes | A1:AF2312 | 2,29 MB | Positivacao Redes |
| Redes | B1:Z7765 | 12,75 MB | Relatorio analitico Redes |
| RegionalCentro-Norte | B1:Z8545 | 19,11 MB | Relatorio regional |
| Regional Nordeste | B1:Z8545 | 19,10 MB | Relatorio regional |
| Regional RJ-ES-MG \| OPL | B1:Z8545 | 19,05 MB | Relatorio regional OPL |
| Regional RJ-ES-MG \| ED | B1:Z6677 | 13,50 MB | Relatorio regional ED |
| Regional São Paulo | B1:Z6677 | 13,57 MB | Relatorio regional |
| Regional Sul | B1:Z6677 | 13,43 MB | Relatorio regional |

## Colunas principais identificadas

### Colaborativa Divisionais

Colunas principais da linha 1:

- Mês, Tipo, Medida, Ano, Descrição.
- Canal, Divisional, Material, Código.
- Jan a Dez, Ano, Média.
- Observação, Chave, Considerar Novo Valor.
- Blocos de Contribuição Comercial, Orçamento, Revisado e YTG.

A chave da aba aparece como concatenacao `Canal + Divisional + Código`, por exemplo `RedesRedes53662`.

### Colaborativa Redes

Cabecalho operacional na linha 3:

- Rede, Material, Cod.Barra avulso, Cod.Barra display, Código, Marca.
- Ajuste Comercial (Qtde) - SellOut por mes.
- YTG (Qtde) - SellOut.
- Ajuste Comercial (Qtde) - SellIn por mes.
- YTG (Qtde) - SellIn.

### Previsão Vendas - Rede|UF|SKU

A aba trabalha em granularidade operacional de canal, rede/UF, divisional e SKU. As formulas indicam uso de:

- Canal em coluna B.
- Rede/UF em coluna D.
- Divisional em coluna E.
- Código SKU em coluna G.
- Meses como blocos horizontais.
- Pesos de representatividade nas colunas de apoio.
- Bases externas como `Base IM`, `Phase`, `Colaborativa Divisionais`, `Colaborativa Redes` e arquivo de preco/orcamento.

## Formulas relevantes

### Regra de Observacao

Na `Colaborativa Divisionais`, foi encontrado o padrao:

```text
IF($X3="Orçamento",BS3,AM3)
```

O mesmo padrao se repete nos meses seguintes. A coluna `X` e `Observação`; quando ela e `Orçamento`, a formula usa o bloco de orçamento/revisado. Caso contrario, usa contribuicao comercial.

### Regra de Considerar Novo Valor

Na `Previsão Vendas - Rede|UF|SKU`, a regra consulta a coluna `Z` da `Colaborativa Divisionais` via chave:

```text
XLOOKUP($B14&$E14&$G14,'Colaborativa Divisionais'!$Y:$Y,'Colaborativa Divisionais'!$Z:$Z,"")="Sim"
```

Quando a resposta e `Sim`, o valor colaborativo entra na formula. Caso contrario, a formula usa a base/projecao padrao.

### Regra especial Canal = Redes

Na aba principal, ha formula explicita com a condicao:

```text
AND(
  XLOOKUP(chave,'Colaborativa Divisionais'!Y:Y,'Colaborativa Divisionais'!Z:Z,"")="Sim",
  XLOOKUP(chave,'Colaborativa Divisionais'!Y:Y,'Colaborativa Divisionais'!X:X,"")="",
  $B14="Redes"
)
```

Quando verdadeira, a formula calcula um peso de representatividade e multiplica o total da `Colaborativa Redes`:

```text
IFERROR($AD14/SUMIFS($AD:$AD,$G:$G,$G14,$D:$D,$D14),0)
* SUMIFS('Colaborativa Redes'!H:H,'Colaborativa Redes'!$E:$E,$G14,'Colaborativa Redes'!$A:$A,$D14)
```

Isso confirma a regra de negocio esperada: canal Redes pode consultar ajustes da `Colaborativa Redes`, desde que o ajuste divisional esteja habilitado e a observacao nao esteja apontando para orçamento.

### Painel

O painel usa filtros e agregacoes sobre abas de previsao. Exemplo de padrao:

```text
SUMIFS(IF($B$7="Unid.",'Previsão Vendas - SKU'!BV:BV,'Previsão Vendas - SKU'!CV:CV), ...)
```

Tambem usa funcoes modernas como `FILTER` e `XLOOKUP`, o que reforca a necessidade de traduzir a logica para backend em vez de executar formulas Excel em tempo real.

## Dependencias entre abas

- `Painel` depende de `Previsão Vendas - SKU`.
- `Previsão Vendas - SKU` e consolidacao derivada da granularidade principal.
- `Previsão Vendas - Rede|UF|SKU` depende de `Colaborativa Divisionais`, `Colaborativa Redes`, `Base IM`, `Phase`, bases historicas e preco/orcamento.
- `Colaborativa Divisionais` usa `SUMIFS` sobre `Previsão Vendas - Rede|UF|SKU`.
- `Base IM` valida totais contra `Previsão Vendas - Rede|UF|SKU`.
- `SellIn`, `SellOut`, `Estoque`, `Positivação`, `DePara`, `Phase` e `Meses Estoque` funcionam como fontes de dados e parametros.

## Regras implementadas no portal

- `calcular_valor_aplicado` em `apps/api/app/calculation/rules.py`.
- Normalizacao de `Observação = Orçamento`.
- `Considerar Novo Valor` como booleano.
- Funcao `deve_aplicar_ajuste_rede` para a regra especial do canal Redes.
- Testes unitarios iniciais em `apps/api/app/tests/test_calculation_rules.py`.

## Pendencias e ambiguidades

- Mapear todos os blocos mensais da aba principal para nomes canonicos de indicadores.
- Confirmar se comparacao de `Observação` deve aceitar somente valor exato `Orçamento` ou sinonimos usados pelos usuarios.
- Confirmar tratamento de celulas vazias nos blocos de contribuicao e orçamento: `NULL`, zero ou fallback para base.
- Auditar formulas de Sell-In, Sell-Out, estoque, giro, dias de estoque e positivacao em todos os blocos.
- Mapear dependencias externas aparentes, especialmente referencias como `[2]Preço Orçamento`.
- Definir estrategia de importacao incremental para abas com centenas de milhares de linhas.

## Aba Painel

Auditoria complementar feita em 2026-05-22 por leitura direta do XML da aba `Painel`.

### Blocos visuais encontrados

- Dimensao da aba: `B1:BW535`.
- Filtros principais no topo: `Canal`, `Divisional`, `Medida`, `Unid.`, `Tipo`, `Marca`, `SubMarca`, `Material`.
- Titulo dinamico em `B1`, concatenando filtros como `Canal | Unid. | Tipo`.
- Matriz executiva principal em `D18:Z32`.
- Cabecalho mensal em `D18:Z18`.
- Bloco de valores em `D19:Z26`.
- Bloco de comparativos percentuais em `D28:Q32`, com celula mesclada `C29:C32` identificando `26 vs 25`.
- Blocos auxiliares por canal/regional a partir de `D34`, incluindo `REDES`, `REALIZADO + FORECAST` e `ORCAMENTO`.

### Colunas principais da matriz

As colunas da matriz principal sao: `Ano/Mes`, `Jan` a `Dez`, `Total`, `Media`, `YTD`, `YTG`, `1o TRI`, `2o TRI`, `3o TRI` e `4o TRI`.

No Excel, as colunas `S` e `V` aparecem como separadores visuais entre `Media/YTD/YTG` e trimestres.

### Linhas principais

Linhas identificadas no bloco de valores:

- `2023`;
- `2024`;
- `2025`;
- `Real.+FCT`;
- `Real.+I.M.` na planilha; o nome legado `Real.+M.A` foi corrigido no portal;
- `2027`;
- `Colaborativa`;
- `Orc. 2026`.

A linha `Colaborativa` usa destaque verde claro. A linha `Orc. 2026` usa destaque amarelo.

### Formulas e origens

- `2023` e `2024`: usam `SUMIFS` nas abas historicas `SellIn R$|Qtde 23|24` ou bases de Sell-Out, conforme filtros de tipo e unidade.
- `2025`: usa `SUMIFS` em `SellIn R$|Qtde` e bases equivalentes de Sell-Out.
- `Real.+FCT` e `Real.+I.M.`: usam blocos da aba `Previsao Vendas - Rede|UF|SKU`, com filtros por canal, divisional, marca, submarca e material.
- `Colaborativa`: usa `SUMIFS` na aba `Colaborativa Divisionais`; as formulas zeram quando o tipo/unidade nao se aplica.
- `Orc. 2026`: usa blocos de orcamento na aba `Previsao Vendas - Rede|UF|SKU`.

### Regras de calculo confirmadas

- `Total`: soma de `Jan` a `Dez`, padrao `SUM(E:P)`.
- `Media`: media dos 12 meses, padrao `AVERAGE(E:P)`.
- `YTD`: na planilha auditada, o corte observado e abril: `SUM(Jan:Abr)`.
- `YTG`: soma dos meses restantes apos o corte: `SUM(Mai:Dez)`.
- `1o TRI`: `Jan + Fev + Mar`.
- `2o TRI`: `Abr + Mai + Jun`.
- `3o TRI`: `Jul + Ago + Set`.
- `4o TRI`: `Out + Nov + Dez`.
- Percentuais: padrao `IFERROR(valor_atual / valor_base - 1, 0)`; no portal foi ajustado para retornar `null` quando a base e zero/nula, evitando falsa variacao de 0%.

### Formatacao condicional

- Cabecalhos escuros com fonte clara.
- Linhas compactas, com bordas finas.
- Valores numericos alinhados a direita.
- `Total`, `Media`, `YTD`, `YTG` e trimestres possuem separacao visual.
- Percentuais positivos usam destaque verde; negativos usam vermelho/alaranjado; neutros ficam discretos.
- O portal representa a tendencia por icone `up`, `down` ou `neutral` retornado pelo backend.

### Regras implementadas a partir desta auditoria

- Endpoint `GET /api/cenarios/{cenario_id}/painel/matriz`.
- ViewModel de matriz com `columns`, `value_rows`, `variation_rows` e `metadata`.
- Calculo backend para meses, total, media, YTD, YTG, trimestres e percentuais.
- Formatacao backend em milhoes, milhares e percentuais no padrao brasileiro.
- Cache em memoria por cenario/filtros/medida/unidade/mes de corte.
- Invalidacao do cache apos salvar ajustes colaborativos e apos recalcular o cenario.

### Pendencias especificas da aba Painel

- Completar a materialização granular de `Real.+FCT` e `Real.+I.M.` quando Phase,
  Base IM, estoque projetado e os demais parâmetros tiverem fontes operacionais.
- Replicar blocos auxiliares abaixo da matriz principal por regional/canal/rede em uma segunda etapa.
- Confirmar se o mes de corte deve vir de parametro de cenario, calendario de fechamento ou entrada manual da tela.

## Auditoria aprofundada de 2026-06-11

### Estado de cálculo do workbook

- modo de cálculo: manual;
- `calcChain.xml`: presente;
- links externos: dois;
- existem fórmulas com `#REF!`, inclusive em blocos auxiliares de dias de estoque;
- há valores cacheados disponíveis para a matriz principal e para grande parte da
  aba de previsão.

Consequência: caches válidos podem ser usados como expectativa, mas células com
dependência externa, `#REF!` ou cache ausente exigem expectativa derivada e validação
humana.

## Lógica da aba Previsão Vendas - Rede|UF|SKU

Dimensão auditada: `A1:MZ21974`, com 364 colunas.

### Identificação e grão

As colunas principais são:

- A Nome Centro;
- B Canal;
- C UF;
- D Rede/centro;
- E Divisional;
- F Material;
- G Código SKU;
- H Marca;
- I Submarca;
- J Categoria;
- K Lançamento;
- L Classificação.

O grão é canal + UF/centro + rede + divisional + SKU, com séries mensais em blocos
horizontais.

### Fontes e regras por canal

- Sell-In histórico: abas `SellIn R$|Qtde` e `SellIn R$|Qtde 23|24`.
- Sell-Out OPL: `SellOut R$|Qtde - OPL`.
- Sell-Out Redes: abas separadas de R$ e quantidade.
- Estoque: abas OPL e Redes; ED retorna zero no bloco de estoque.
- Positivação: abas geral e Redes.
- ED usa Sell-In como proxy de Sell-Out em blocos específicos.
- Redes distribui valores por peso de UF/rede e representatividade do SKU.
- OPL usa UF/divisional/SKU e regras de estoque alvo.

### Pesos, lançamentos e Pipeline

- `AD` calcula peso histórico de Sell-Out.
- `AE` calibra o peso por canal/divisional.
- `AF`, `AG`, `AI` e `AK` calculam representatividade por SKU e divisional.
- `AH` e `AJ` tratam pesos de lançamento.
- registros classificados como `Pipeline` possuem apoio específico para ED.
- lançamentos usam Phase e podem adicionar médias históricas em meses posteriores.

### Blocos de quantidade

- `AM:AX`: realizado e previsão de Sell-Out 2026.
- `BA:BJ`: previsão complementar/YTG de Sell-Out.
- `BM:CG`: estoque realizado e projetado.
- `CI:CL`: Sell-In realizado.
- `CM:DF`: Sell-In projetado e estoque alvo.
- `DI:DT`: Phase 2026.
- `DV:EE`: Phase 2027.
- `EH:ES`: Sell-In Real.+FCT em quantidade.
- `EU:FD`: projeção 2027 em quantidade.
- `GF:GQ`: Sell-Out Real.+FCT em quantidade.
- `GS:HB`: projeção 2027 de Sell-Out em quantidade.

### Blocos em R$

- `FG:FR`: Sell-In Real.+FCT em R$.
- `FT:GC`: projeção 2027 de Sell-In em R$.
- `HE:HP`: Sell-Out Real.+FCT em R$.
- `HR:IA`: projeção 2027 de Sell-Out em R$.
- `ID:IO` e `IR:JC`: preços mensais/consensados.
- parte do preço depende do arquivo externo `Preço Orçamento`.

### Base IM, colaborativas e orçamento

- `MO:MZ` contém o estudo/Base IM usado pela linha `Real.+I.M.`.
- a regra `Considerar Novo Valor = Sim` é consultada pela chave
  Canal + Divisional + SKU.
- se a observação for `Orçamento`, a Colaborativa Divisional seleciona o bloco de
  orçamento; caso contrário, seleciona contribuição comercial.
- para Redes com novo valor habilitado e observação não orçamentária, o valor da
  Colaborativa Redes é distribuído por peso de representatividade.
- os blocos de orçamento usados pelo Painel começam em `JG` para Sell-In quantidade
  e `KW` para Sell-Out quantidade, com blocos equivalentes em R$.

### Estoque e dias de estoque

O estoque projetado segue, em termos funcionais:

```text
estoque_final = max(estoque_inicial + sellin_projetado - sellout_projetado, 0)
```

O Sell-In projetado OPL/Redes considera meses de estoque alvo e média móvel de
Sell-Out. Portanto, a fórmula simples `(estoque / sellout) * 30` do portal é apenas
um indicador resumido, não uma tradução integral do bloco de planejamento.

## Lógica da aba Painel

### Filtros

Canal, Divisional, Medida, Unidade, Tipo, Marca, Submarca e Material. Filtros vazios
usam critérios de não vazio nas fórmulas `SUMIFS`.

### Linhas e origens

- 2023/2024: históricos 23|24 e bases de Sell-Out.
- 2025: base atual de Sell-In e bases equivalentes de Sell-Out.
- Real.+FCT: `EH/FG` para Sell-In e `GF/HE` para Sell-Out.
- Real.+I.M.: realizado igual ao FCT e estudo IM para projeção.
- 2027: `EU/FT` para Sell-In e `GS/HR` para Sell-Out.
- Colaborativa: `Colaborativa Divisionais`, aplicável principalmente a Sell-Out em
  quantidade.
- Orç. 2026: blocos de orçamento, incluindo `JG/JU` e `KW/LK`.

### Agregações

- Total: soma Jan-Dez.
- Média: `AVERAGE(Jan:Dez)`, portanto 12 meses, incluindo zeros.
- YTD: Jan-Abr no workbook auditado.
- YTG: Mai-Dez.
- Trimestres: Jan-Mar, Abr-Jun, Jul-Set e Out-Dez.
- Percentual: `valor_atual / valor_base - 1`.

A planilha usa `IFERROR(...,0)` para divisões inválidas. O portal retorna `null`
quando a base é zero/nula, decisão mantida para não representar ausência de base
como variação neutra.

### Formatação e tendências

- valores em milhões e milhares;
- percentuais em formato decimal bruto no backend;
- verde para positivo, vermelho/alaranjado para negativo;
- linhas Colaborativa e Orçamento com destaques próprios.

## Bases substituídas

As dez bases em `bases/` substituem operacionalmente as abas históricas. Phase,
Base IM, DePara, Meses Estoque e preços continuam sendo parâmetros que precisam de
fonte operacional própria antes que o workbook possa ser totalmente retirado do
processo de preparação do cenário.
## Abas regionais de colaboração

Implementação atual auditada por estrutura funcional:

- abas previstas: `RegionalCentro-Norte`, `Regional Nordeste`, `Regional RJ-ES-MG | OPL`, `Regional RJ-ES-MG | ED`, `Regional São Paulo`, `Regional Sul` e `Redes`, quando aplicável;
- colunas esperadas: Tipo, Medida, Ano, Descrição, Canal, Divisional, Material, Código, Jan-Dez, Ano, Média, Observação;
- linhas de referência iniciais no portal: SellOut Real, SellIn Real, Orçamento, Positivação e Estoque, usando fontes normalizadas existentes;
- linha editável inicial: `Real + Colaboração Comercial - Ciclo Atual`;
- meses realizados são bloqueados pelo `mes_inicio_editavel` do ciclo;
- Observação seleciona entre Contribuição Comercial e Orçamento;
- Considerar Novo Valor é booleano e controla se o ajuste entra no cálculo;
- a tela grava no histórico de ciclo e espelha em `cenario_ajuste_divisional`, eliminando cópia manual para Colaborativa Divisionais.

Pendências de auditoria fina:

- confirmar a lista final de linhas de projeção estatística e mercado por aba regional;
- mapear fórmulas específicas de positivação, giro e dias de estoque quando diferirem das fontes calculadas atuais;
- validar se a aba `Redes` deve ter o mesmo bloco colaborativo regional ou regras próprias.
