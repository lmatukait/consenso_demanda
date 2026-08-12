param(
    [string]$ServiceName = "OrcamentoPortalApi",
    [string]$DisplayName = "Orcamento Portal API"
)

$ErrorActionPreference = "Stop"

$RepoRoot = Resolve-Path (Join-Path $PSScriptRoot "..\..")
$RunScript = Join-Path $RepoRoot "scripts\windows\run_api.ps1"
$nssm = Get-Command nssm.exe -ErrorAction SilentlyContinue
$powershell = Get-Command pwsh.exe -ErrorAction SilentlyContinue
if (-not $powershell) {
    $powershell = Get-Command powershell.exe -ErrorAction Stop
}

if (-not $nssm) {
    throw "NSSM nao encontrado no PATH. Instale o NSSM ou registre manualmente usando $RunScript."
}

& $nssm.Source install $ServiceName $powershell.Source "-NoProfile -ExecutionPolicy Bypass -File `"$RunScript`""
& $nssm.Source set $ServiceName DisplayName $DisplayName
& $nssm.Source set $ServiceName AppDirectory $RepoRoot
& $nssm.Source set $ServiceName Start SERVICE_AUTO_START

Write-Host "Servico $ServiceName registrado. Use 'Start-Service $ServiceName' para iniciar."
