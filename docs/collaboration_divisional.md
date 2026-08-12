# Colaboração por Divisional

## Objetivo

A tela `/colaboracao/divisionais` reproduz a experiência das abas regionais da planilha em uma grade web parametrizada por cenário, ciclo, canal, divisional, marca e SKU.

A colaboração divisional é sempre feita em Sell-Out unidades (`sellout/qtde`). A tela não possui filtro de tipo ou unidade e sempre mostra o bloco completo de indicadores.

Ela mostra linhas de referência já calculadas ou importadas e uma linha editável de `Real + Colaboração Comercial - Ciclo Atual`.

## Relação com Colaborativa Divisionais

O preenchimento do usuário é gravado em duas estruturas:

- `colaboracao_ajuste_divisional`: histórico normalizado por ciclo, SKU, mês e indicador.
- `cenario_ajuste_divisional`: espelho operacional usado pelo motor de cálculo atual.

Assim não existe etapa manual de copiar valores das abas regionais para a aba consolidada.

## Ciclo Colaborativo

A tabela `colaboracao_ciclo` define:

- `ano`
- `mes_corte`
- `mes_inicio_editavel`
- `status`: `rascunho`, `aberto`, `fechado` ou `congelado`
- `bloqueado`

Somente ciclos `aberto` e não bloqueados permitem edição. Cenários congelados também bloqueiam a grade.

## Meses Editáveis

O backend marca cada célula como editável ou bloqueada:

- meses menores que `mes_inicio_editavel`: referência realizada, bloqueada;
- meses a partir de `mes_inicio_editavel`: editáveis somente quando ciclo e cenário permitem.

## Fontes das Linhas

As linhas de referência usam fontes existentes:

- SellOut Real: `fato_sellout`, incluindo os valores espelhados dos arquivos `sellin_*` quando o Canal Resumo é diferente de `Independente OL`, exceto para canal ou divisional `Redes`
- SellIn Real: `fato_sellin`
- Orçamento: `parametro_orcamento`
- Positivação: `fato_positivacao`
- Estoque: `fato_estoque`

As linhas ainda não disponíveis como fonte calculada isolada, como projeção estatística de mercado detalhada por SKU/divisional, devem ser conectadas depois pela camada adaptadora sem duplicar regras de cálculo.

## Observação e Considerar Novo Valor

A regra reaproveita `calcular_valor_aplicado`:

- `considerar_novo_valor = false`: usa `valor_base`;
- Observação igual a `Orçamento`: usa `valor_orcamento`;
- demais casos: usa `valor_contribuicao_comercial`.

O frontend exibe Observação como lista suspensa com `Contribuição Comercial` e `Orçamento`.

## Recalculo

Ao salvar:

1. O histórico mensal do ciclo é atualizado.
2. O espelho em `cenario_ajuste_divisional` é atualizado.
3. O log de alteração é registrado.
4. O serviço chama o recálculo de escopo para ano, mês, indicador e medida impactados.
5. O cache do Painel é invalidado pelo serviço de cálculo.

## Histórico por Célula

O endpoint `GET /api/cenarios/{cenario_id}/colaboracao/divisionais/historico`
retorna a linha do tempo de uma célula mensal por canal, divisional, SKU, ano e mês.

A tela consulta esse endpoint sob demanda quando o usuário passa o mouse sobre uma
célula da linha `Real + Colaboração Comercial`. O resultado é mantido em cache no
navegador durante a sessão da página, evitando carregar todo o histórico da grade.

O histórico é alimentado de duas formas:

- importação inicial do arquivo `Consolidado - Colaborativas Divisionais.xlsb`;
- salvamentos futuros feitos pelos usuários na tela de colaboração.

O importador `app.importers.collaboration_history` lê apenas linhas de
`Real + Colaboração Comercial`, cria ciclos fechados para o consolidado e grava os
valores em `colaboracao_ajuste_divisional` sem alterar o espelho operacional do
cenário corrente.

## Endpoints

- `GET /api/colaboracao/ciclos`
- `POST /api/colaboracao/ciclos`
- `PATCH /api/colaboracao/ciclos/{id}`
- `POST /api/colaboracao/ciclos/{id}/fechar`
- `POST /api/colaboracao/ciclos/{id}/congelar`
- `GET /api/cenarios/{cenario_id}/colaboracao/divisionais/grid`
- `PATCH /api/cenarios/{cenario_id}/colaboracao/divisionais/celulas`
- `PATCH /api/cenarios/{cenario_id}/colaboracao/divisionais/linha`
- `POST /api/cenarios/{cenario_id}/colaboracao/divisionais/simular`
- `POST /api/cenarios/{cenario_id}/colaboracao/divisionais/recalcular`
- `GET /api/cenarios/{cenario_id}/colaboracao/divisionais/historico`

## Exemplo de Payload

```json
{
  "ciclo_id": "00000000-0000-0000-0000-000000000000",
  "changes": [
    {
      "canal": "OPL",
      "divisional": "RegionalCentro-Norte",
      "codigo_sku": "123456",
      "material": "ABC CREME 1X20",
      "medida": "SellOut",
      "unidade": "Qtde",
      "ano": 2026,
      "mes": 5,
      "valor_contribuicao_comercial": 140
    }
  ],
  "usuario": "usuario.web"
}
```

## Pendências de Validação Humana

- Confirmar na planilha original a lista final de abas regionais e linhas por SKU.
- Conectar projeção estatística e projeção mercado na grade quando a fonte calculada estiver validada.
- Expandir permissões por perfil/divisional quando o módulo de usuários estiver completo.
- Evoluir simulação para retornar impacto detalhado contra orçamento, projeção e painel.
