# Setup local em Windows

## Pre-requisitos

- Python 3.11 ou superior.
- Node.js LTS.
- Microsoft ODBC Driver 18 for SQL Server.
- Acesso ao SQL Server.

## Configuracao

1. Copie `.env.example` para `.env`.
2. Preencha `DB_HOST`, `DB_NAME` e a autenticacao.
3. Se usar Windows Auth, defina `DB_USE_WINDOWS_AUTH=true` e deixe usuario/senha vazios.
4. Ajuste `UPLOAD_DIR`, `LOG_DIR` e `EXPORT_DIR` se necessario.

## API

```powershell
.\scripts\windows\install_api.ps1
.\scripts\windows\run_api.ps1
```

Health checks:

```powershell
Invoke-RestMethod http://localhost:8002/api/health
Invoke-RestMethod http://localhost:8002/api/health/db
```

## Frontend

```powershell
.\scripts\windows\install_web.ps1
.\scripts\windows\run_web.ps1
```

Acesse `http://localhost:3000`.

## Migrations

```powershell
.\scripts\windows\migrate_db.ps1
```

## Importacao da planilha

No Windows PowerShell 5.1, `Invoke-RestMethod` nao possui o parametro `-Form`. Use o script do projeto:

```powershell
.\scripts\windows\import_excel.ps1 `
  -FilePath ".\Prévia Orçamento 2026 - Mai.26 (Final).xlsx" `
  -Usuario "usuario@empresa.com"
```

## Testes

```powershell
cd apps\api
.\.venv\Scripts\python.exe -m pytest
```

## SQL manual

Os scripts ficam em `infra/sql`. Eles usam variavel SQLCMD `DB_SCHEMA`; no SSMS, habilite SQLCMD Mode antes de executar.


## Bases Qlik

- Sell-in UN ou R$ - [Painel Performance](https://bikleyhertz.us.qlikcloud.com/sense/app/eb8e2e79-f16a-4b05-aac6-6f0676b67ed5/sheet/XgPUV/)
- Sell-out OPL UN ou R$ - [Painel Performance](https://bikleyhertz.us.qlikcloud.com/sense/app/eb8e2e79-f16a-4b05-aac6-6f0676b67ed5/sheet/XgPUV/)
- Sell-out Redes UN ou R$ - [Mapas de Redes](https://bikleyhertz.us.qlikcloud.com/sense/app/3a29cc22-6211-4ff1-8cbf-60a937107337/sheet/09a86fa5-3528-43e3-a740-5096913b7385/)
- Estoque OPL - [Painel Performance](https://bikleyhertz.us.qlikcloud.com/sense/app/eb8e2e79-f16a-4b05-aac6-6f0676b67ed5/sheet/XgPUV/)
- Estoque Redes - [Mapas de Redes](https://bikleyhertz.us.qlikcloud.com/sense/app/3a29cc22-6211-4ff1-8cbf-60a937107337/sheet/09a86fa5-3528-43e3-a740-5096913b7385/)
- Positivação Sell-in e Sell-out OPL - [Painel Performance](https://bikleyhertz.us.qlikcloud.com/sense/app/eb8e2e79-f16a-4b05-aac6-6f0676b67ed5/sheet/XgPUV/)
- Positivação Redes - [Relatórios Redes](https://bikleyhertz.us.qlikcloud.com/sense/app/9a9d34a0-b89c-4482-80c3-2c88903bf7b0/sheet/7315e8dc-9bbc-4176-a623-8181cca444f5/)