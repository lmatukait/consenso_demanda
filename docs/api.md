# API

Base local: `http://localhost:8002/api`

## Implementado

### GET /api/health

Resposta:

```json
{
  "status": "ok",
  "app": "orcamento-portal-api"
}
```

### GET /api/health/db

Testa a conexao com SQL Server usando `.env`.

Sucesso:

```json
{
  "status": "ok",
  "database": "connected"
}
```

Erro:

```json
{
  "detail": "database_unavailable"
}
```

Credenciais e connection string completa nao sao expostas.

### Cenarios

- `GET /api/cenarios`
- `POST /api/cenarios`
- `POST /api/cenarios/{id}/duplicar`
- `GET /api/cenarios/{id}`
- `PUT /api/cenarios/{id}`
- `DELETE /api/cenarios/{id}`
- `POST /api/cenarios/{id}/calcular`
- `POST /api/cenarios/{id}/recalcular`
- `POST /api/cenarios/{id}/recalcular-escopo`
- `POST /api/cenarios/{id}/aprovar`
- `POST /api/cenarios/{id}/congelar`
- `GET /api/cenarios/{id}/dashboard`
- `GET /api/cenarios/{id}/painel/matriz`
- `GET /api/cenarios/{id}/comparar/{outro_cenario_id}`

### Ajustes

- `GET /api/cenarios/{id}/ajustes/divisionais`
- `PUT /api/cenarios/{id}/ajustes/divisionais`
- `GET /api/cenarios/{id}/ajustes/redes`
- `PUT /api/cenarios/{id}/ajustes/redes`

### Importacoes

- `POST /api/importacoes/excel`
- `POST /api/importacoes/bases`
- `GET /api/importacoes/{id}/status`
- `GET /api/importacoes/{id}/erros`

### Dimensoes

- `GET /api/dimensoes/produtos`
- `GET /api/dimensoes/redes`
- `GET /api/dimensoes/canais`
- `GET /api/dimensoes/divisionais`
- `GET /api/dimensoes/regionais`

## Exemplos de payload

### Criar cenario

```json
{
  "nome": "Cenário Conservador",
  "descricao": "Simulação de redução de sell-out",
  "criado_por": "usuario@empresa.com"
}
```

### Ajuste divisional

```json
{
  "usuario": "usuario@empresa.com",
  "ajustes": [
    {
      "tipo_indicador": "sellout",
      "tipo_medida": "qtde",
      "canal": "Redes",
      "divisional": "Redes",
      "codigo_sku": "53662",
      "ano": 2026,
      "mes": 5,
      "valor_contribuicao_comercial": 11287,
      "valor_orcamento": 11417.4235,
      "valor_base": 10000,
      "observacao": "Contribuição Comercial",
      "considerar_novo_valor": true
    }
  ]
}
```

### Matriz do Painel

```powershell
Invoke-RestMethod `
  "http://localhost:8002/api/cenarios/{cenario_id}/painel/matriz?ano=2026&mes_corte=4&medida=sellout&unidade=qtde"
```

Resposta resumida:

```json
{
  "columns": [
    { "key": "label", "label": "Ano/Mes" },
    { "key": "jan", "label": "Jan" },
    { "key": "total", "label": "Total" }
  ],
  "value_rows": [],
  "variation_rows": [],
  "metadata": {
    "scenario_id": "...",
    "mes_corte": 4,
    "filtros": {},
    "ultima_atualizacao": "2026-05-22T12:00:00"
  }
}
```

### Importar Excel

Enviar `multipart/form-data` com campo `file`.

```powershell
.\scripts\windows\import_excel.ps1 `
  -FilePath ".\Prévia Orçamento 2026 - Mai.26 (Final).xlsx" `
  -Usuario "usuario@empresa.com"
```

No PowerShell 7 tambem e possivel usar `Invoke-RestMethod -Form`. No Windows PowerShell 5.1, use o script acima ou `curl.exe`:

```powershell
curl.exe -X POST `
  -F "file=@.\Prévia Orçamento 2026 - Mai.26 (Final).xlsx" `
  "http://localhost:8002/api/importacoes/excel?usuario=usuario%40empresa.com"
```
## Colaboração por Divisional

Rotas de ciclo:

- `GET /api/colaboracao/ciclos`
- `POST /api/colaboracao/ciclos`
- `PATCH /api/colaboracao/ciclos/{id}`
- `POST /api/colaboracao/ciclos/{id}/fechar`
- `POST /api/colaboracao/ciclos/{id}/congelar`

Rotas da grade regional:

- `GET /api/cenarios/{cenario_id}/colaboracao/divisionais/grid`
- `PATCH /api/cenarios/{cenario_id}/colaboracao/divisionais/celulas`
- `PATCH /api/cenarios/{cenario_id}/colaboracao/divisionais/linha`
- `POST /api/cenarios/{cenario_id}/colaboracao/divisionais/simular`
- `POST /api/cenarios/{cenario_id}/colaboracao/divisionais/recalcular`
- `GET /api/cenarios/{cenario_id}/colaboracao/divisionais/historico`

A grade retorna colunas Jan-Dez, total Ano, Média, Observação e Considerar Novo Valor.
Somente células marcadas pelo backend como `editable=true` devem ser editadas pelo frontend.

O histórico recebe `canal`, `divisional`, `codigo_sku`, `ano` e `mes` como query
params e retorna os valores salvos em ciclos colaborativos anteriores e atuais.
