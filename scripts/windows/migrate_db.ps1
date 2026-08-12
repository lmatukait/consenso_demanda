param(
    [string]$Revision = "head"
)

$ErrorActionPreference = "Stop"

$RepoRoot = Resolve-Path (Join-Path $PSScriptRoot "..\..")
$ApiDir = Join-Path $RepoRoot "apps\api"
$EnvPath = Join-Path $RepoRoot ".env"
$VenvPython = Join-Path $ApiDir ".venv\Scripts\python.exe"

if (-not (Test-Path $EnvPath)) {
    throw "Arquivo .env nao encontrado em $EnvPath."
}

if (-not (Test-Path $VenvPython)) {
    throw "Ambiente virtual nao encontrado. Execute scripts\windows\install_api.ps1 primeiro."
}

Push-Location $ApiDir
try {
    & $VenvPython -m alembic upgrade $Revision
}
finally {
    Pop-Location
}
