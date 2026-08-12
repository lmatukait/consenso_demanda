# Importação das bases separadas

## Arquivos obrigatórios

A pasta configurada por `BASES_DIR` deve conter:

`sellin_25_26.xlsx`, `sellin_23_24.xlsx`, `sellout_opl.xlsx`,
`sellout_redes.xlsx`, `sellout_qtd_redes.xlsx`, `estoque_redes.xlsx`,
`estoque_opl.xlsx`, `positivacao_sellin.xlsx`, `positivacao_sellout.xlsx` e
`positivacao_redes.xlsx`, além das fontes operacionais `base_im.xlsx`,
`phase.xlsx`, `meses_estoque.xlsx`, `orcamento.xlsb` e
`Preço - Consenso Demanda.xlsx`.

A importação é recusada antes da carga se qualquer arquivo estiver ausente.

## Significado e colunas mínimas

| Arquivo | Conteúdo | Colunas mínimas |
| --- | --- | --- |
| `sellin_25_26.xlsx` | Sell-In em valor e quantidade de 2025/2026 | ano, mês, código SKU |
| `sellin_23_24.xlsx` | Sell-In histórico em valor e quantidade | ano, mês, código SKU |
| `sellout_opl.xlsx` | Sell-Out OPL em valor e quantidade | ano, mês, código SKU |
| `sellout_redes.xlsx` | Sell-Out Redes em R$, formato wide | código SKU e colunas mensais |
| `sellout_qtd_redes.xlsx` | Sell-Out Redes em quantidade, formato wide | código SKU e colunas mensais |
| `estoque_redes.xlsx` | Estoque Redes em quantidade, formato wide | código SKU e colunas mensais |
| `estoque_opl.xlsx` | Estoque OPL em quantidade | ano, mês, código SKU |
| `positivacao_sellin.xlsx` | Positivação originada de Sell-In | ano, mês, código SKU |
| `positivacao_sellout.xlsx` | Positivação originada de Sell-Out OPL | ano, mês, código SKU |
| `positivacao_redes.xlsx` | Positivação de Redes, formato wide | código SKU e colunas mensais |
| `base_im.xlsx` | Base mensal de IM por SKU e canal para 2026/2027 | material, código, canal e colunas mensais |
| `phase.xlsx` | Distribuição mensal por marca para projeções | duas linhas de cabeçalho com ano/mês e marca |
| `meses_estoque.xlsx` | Estoque-alvo mensal por divisional, canal e marca | divisional, canal, marca, curva e Jan-Dez |
| `orcamento.xlsb` | Orçamento 2026 em quantidade e R$, nos grãos SKU e Rede/UF/SKU | abas `Previsão Vendas - SKU` e `Previsão Vendas - Rede\|UF\|SKU` |
| `Preço - Consenso Demanda.xlsx` | Preços mensais de Sell-In e Sell-Out por canal, UF, rede e SKU | canal, UF, rede, código, mês, Sell In e Sell Out |

As medidas são reconhecidas por aliases de `valor/faturamento`, `quantidade/qtde`,
`estoque` e `positivação`. UF, regional, divisional, canal, grupo de cliente, rede,
material, marca, submarca e categoria são carregados quando presentes.

## Normalização

O importador:

- ignora caixa, espaços e acentos nos cabeçalhos;
- aceita aliases como `CodMaterial`, `Cód Produto`, `Código` e `SAP`;
- converte números como `1.234,56` e `-547,58`;
- converte meses textuais e cabeçalhos como `Jan/26`;
- transforma arquivos wide em linhas `ano | mes | valor`;
- ignora colunas extras e linhas vazias;
- preenche Canal = Redes ou OPL e origem da positivação quando aplicável.

Nas linhas dos arquivos `sellin_*`, o canal `Independente OL` é normalizado para
`OPL` e permanece somente como Sell-In. Linhas cujo Canal Resumo é diferente de
`Independente OL` também são gravadas em `fato_sellout`, exceto quando o canal ou
a divisional é `Redes`. O espelhamento preserva os mesmos
valores e dimensões.

Cada linha normalizada é gravada na staging correspondente e depois na dimensão/fato.
O nome do arquivo é salvo em `origem_aba`, permitindo substituição idempotente da
carga anterior daquele arquivo.

As fontes operacionais adicionais são gravadas em `stg_base_im`,
`stg_phase`, `stg_meses_estoque`, `stg_orcamento` e `stg_preco`, com destino em
`parametro_base_im`, `parametro_phase`, `parametro_meses_estoque`,
`parametro_orcamento` e `parametro_preco`. A carga de `orcamento.xlsb` também sincroniza
`valor_orcamento` dos ajustes colaborativos compatíveis.

## Execução

Via API:

```powershell
.\scripts\windows\import_bases.ps1 -Usuario "usuario@empresa.com"
```

Via CLI:

```powershell
.\scripts\windows\import_bases.ps1 -Cli -Usuario "usuario@empresa.com"
```

Ou diretamente:

```powershell
cd apps\api
python -m app.importers.bases.import_all --folder ..\..\bases
```

## Status e erros

- `GET /api/importacoes/{id}/status`
- `GET /api/importacoes/{id}/erros`

Status possíveis: `pendente`, `processando`, `concluida`,
`concluida_com_erros` e `erro`.

## Validação da carga

```powershell
.\scripts\windows\validate_calculations.ps1
```

Os arquivos `reports/reconciliation/import_*.csv` comparam totais por ano, mês e
campo de valor. Divergências de granularidade mais fina devem ser investigadas a
partir da staging e dos filtros documentados no relatório.
