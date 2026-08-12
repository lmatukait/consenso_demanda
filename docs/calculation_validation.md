# Validação de cálculos

## Metodologia

A planilha original é referência funcional e oráculo de comparação, não fonte
operacional. A validação usa:

1. valores cacheados lidos com `data_only=True`;
2. fórmulas lidas sem solicitar recálculo ao Excel;
3. resultados produzidos pelo backend;
4. comparação com tolerâncias configuráveis;
5. relatórios CSV e resumo Markdown.

## Tolerâncias

- `RECONCILIATION_ABS_TOLERANCE=0.01`
- `RECONCILIATION_RELATIVE_TOLERANCE=0.0001`
- `RECONCILIATION_PERCENT_TOLERANCE=0.0001`

Uma comparação é aceita quando atende à tolerância absoluta ou relativa.

## Execução

Somente auditoria do workbook e reconciliação das bases:

```powershell
.\scripts\windows\validate_calculations.ps1
```

Incluindo o Painel de um cenário:

```powershell
.\scripts\windows\validate_calculations.ps1 -ScenarioId "<guid>"
```

## Relatórios

- `painel_reconciliation.csv`
- `reconciliation_summary.md`
- `import_sellin.csv`
- `import_sellout.csv`
- `import_estoque.csv`
- `import_positivacao.csv`
- `import_summary.md`

Severidades do Painel:

- `ok`: dentro da tolerância;
- `media`: divergência material de até 5%;
- `alta`: valor ausente, base zero incompatível ou divergência acima de 5%.

## Limitações conhecidas

O workbook auditado está em modo de cálculo manual, possui `calcChain`, dois links
externos e fórmulas com `#REF!`. Nesses casos, o cache pode estar defasado ou ser
inválido. O resumo registra essas condições para impedir que um problema da planilha
seja classificado automaticamente como erro do portal.

## Execução de referência em 2026-06-11

A migração `0003_bases_staging` foi aplicada no SQL Server configurado e as dez bases
foram carregadas sem erros de linha. A carga gerou 1.618.670 linhas normalizadas
nas fontes, persistidas nas respectivas tabelas de staging e fatos.

O recálculo completo do cenário `Cenário Base 2026` terminou em 6,03 segundos e
processou 379 indicadores mensais, 18.792 ajustes divisionais e 69.216 ajustes de
redes.

A reconciliação do Painel produziu 160 comparações: 6 dentro da tolerância, 8 de
severidade média e 146 de severidade alta. Essas diferenças não foram mascaradas:
os relatórios registram as causas prováveis por bloco. As principais evidências são:

- `sellin_25_26.xlsx` contém apenas 2026, embora o nome e a aba original cubram 2025/2026;
- as bases de Redes têm estrutura e totais diferentes das abas históricas;
- Phase, preços, Base IM, meses de estoque e parte do orçamento ainda dependem de
  blocos internos ou links externos do workbook;
- o workbook contém 53 referências `#REF!` e dois links externos.

Por isso, igualar automaticamente o portal aos valores cacheados da planilha
introduziria dados sem fonte verificável. A pendência exige validação das bases e dos
parâmetros com a área responsável.
