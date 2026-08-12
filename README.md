# Orcamento Portal

Portal web para substituir a planilha `Prévia Orçamento 2026 - Mai.26 (Final).xlsx` nas simulacoes executivas de orcamento comercial.

## Estrutura

```text
apps/
  api/        FastAPI, SQLAlchemy, Alembic e motor de calculo
  web/        Next.js, React e TypeScript
docs/         arquitetura, banco, regras e deploy
infra/sql/    scripts SQL manuais para SQL Server
scripts/windows/
```

## Configuracao

Crie `.env` na raiz a partir de `.env.example`. O arquivo real nao deve ser versionado.

Variaveis principais:

- `DB_DRIVER=ODBC Driver 18 for SQL Server`
- `DB_HOST`
- `DB_NAME`
- `DB_SCHEMA=dbo`
- `DB_USE_WINDOWS_AUTH=true|false`

Com `DB_USE_WINDOWS_AUTH=true`, a API usa `Trusted_Connection=yes` e ignora `DB_USER`/`DB_PASSWORD`.

## Rodar no Windows

API:

```powershell
.\scripts\windows\install_api.ps1
.\scripts\windows\run_api.ps1
```

Frontend:

```powershell
.\scripts\windows\install_web.ps1
.\scripts\windows\run_web.ps1
```

Migrations:

```powershell
.\scripts\windows\migrate_db.ps1
```

Importar a planilha:

```powershell
.\scripts\windows\import_excel.ps1 `
  -FilePath ".\Prévia Orçamento 2026 - Mai.26 (Final).xlsx" `
  -Usuario "usuario@empresa.com"
```

Importar as bases operacionais separadas:

```powershell
.\scripts\windows\import_bases.ps1 -Usuario "usuario@empresa.com"
```

Validar cálculos e cargas:

```powershell
.\scripts\windows\validate_calculations.ps1
```

## Health checks

```powershell
Invoke-RestMethod http://localhost:8002/api/health
Invoke-RestMethod http://localhost:8002/api/health/db
```

## Endpoints principais

- `GET /api/cenarios`
- `POST /api/cenarios`
- `POST /api/cenarios/{id}/duplicar`
- `PUT /api/cenarios/{id}`
- `POST /api/cenarios/{id}/calcular`
- `POST /api/cenarios/{id}/recalcular`
- `POST /api/cenarios/{id}/recalcular-escopo`
- `GET /api/cenarios/{id}/dashboard`
- `POST /api/importacoes/excel`
- `POST /api/importacoes/bases`
- `GET /api/importacoes/{id}/status`

## Testes

```powershell
cd apps\api
.\.venv\Scripts\python.exe -m pytest
```

## Documentacao

- `docs/architecture.md`
- `docs/db_model.md`
- `docs/calculation_rules.md`
- `docs/api.md`
- `docs/setup.md`
- `docs/windows_deploy.md`
- `docs/workbook_audit.md`
