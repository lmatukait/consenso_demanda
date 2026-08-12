# Deploy em Windows Server

## 1. Instalar Python

Instale Python 3.11+ e marque a opcao de adicionar ao PATH, ou disponibilize o launcher `py`.

## 2. Instalar Node.js

Instale Node.js LTS com npm.

## 3. Instalar ODBC Driver

Instale Microsoft ODBC Driver 18 for SQL Server no servidor da API.

## 4. Configurar .env

Crie `.env` na raiz do projeto a partir de `.env.example`. Nunca versionar `.env`.

Para SQL Login:

```text
DB_USE_WINDOWS_AUTH=false
DB_USER=...
DB_PASSWORD=...
```

Para autenticacao integrada:

```text
DB_USE_WINDOWS_AUTH=true
```

## 5. Criar banco

Crie o banco no SQL Server antes das migrations. O schema padrao e `dbo`, salvo ajuste em `DB_SCHEMA`.

## 6. Executar migrations

```powershell
.\scripts\windows\install_api.ps1
```

Ou somente:

```powershell
.\scripts\windows\migrate_db.ps1
```

## 7. Build do frontend

```powershell
.\scripts\windows\install_web.ps1
```

## 8. Backend como servico

Instale o NSSM e deixe `nssm.exe` no PATH.

```powershell
.\scripts\windows\create_api_service.ps1
Start-Service OrcamentoPortalApi
```

## 9. Frontend como servico

```powershell
.\scripts\windows\create_web_service.ps1
Start-Service OrcamentoPortalWeb
```

## 10. IIS como reverse proxy opcional

Instale IIS, URL Rewrite e ARR. Configure:

- `/api/*` para `http://localhost:8002/api/*`.
- demais rotas para `http://localhost:3000`.

## 11. Logs

Configure `LOG_DIR` no `.env`, por padrao `C:\OrcamentoPortal\logs`.

## 12. Uploads

Configure `UPLOAD_DIR`, por padrao `C:\OrcamentoPortal\uploads`.

## 13. Exports

Configure `EXPORT_DIR`, por padrao `C:\OrcamentoPortal\exports`.

## 14. Reiniciar servicos

```powershell
Restart-Service OrcamentoPortalApi
Restart-Service OrcamentoPortalWeb
```

## 15. Atualizar versao

1. Pare os servicos.
2. Atualize os arquivos do projeto.
3. Execute `install_api.ps1` e `install_web.ps1`.
4. Execute `migrate_db.ps1`.
5. Inicie os servicos.
