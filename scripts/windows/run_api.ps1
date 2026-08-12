param(
    [string]$HostAddress = "0.0.0.0",
    [int]$Port = 8002,
    [switch]$StopExisting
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

function Get-PortListeners([int]$LocalPort) {
    Get-NetTCPConnection -LocalPort $LocalPort -State Listen -ErrorAction SilentlyContinue |
        Select-Object -Property LocalAddress, LocalPort, OwningProcess -Unique
}

function Format-PortListeners($Listeners) {
    $rows = foreach ($listener in $Listeners) {
        $process = Get-Process -Id $listener.OwningProcess -ErrorAction SilentlyContinue
        $processName = if ($process) { $process.ProcessName } else { "processo nao encontrado" }
        "PID $($listener.OwningProcess) ($processName) em $($listener.LocalAddress):$($listener.LocalPort)"
    }

    return ($rows -join [Environment]::NewLine)
}

$listeners = @(Get-PortListeners -LocalPort $Port)
if ($listeners.Count -gt 0) {
    if ($StopExisting) {
        foreach ($processId in ($listeners | Select-Object -ExpandProperty OwningProcess -Unique)) {
            $process = Get-Process -Id $processId -ErrorAction SilentlyContinue
            if ($process) {
                Write-Host "Encerrando processo que usa a porta $Port`: PID $processId ($($process.ProcessName))..."
                Stop-Process -Id $processId -Force
            }
        }

        Start-Sleep -Seconds 1
        $listeners = @(Get-PortListeners -LocalPort $Port)
        if ($listeners.Count -gt 0) {
            throw "A porta $Port continua ocupada:`n$(Format-PortListeners -Listeners $listeners)"
        }
    }
    else {
        $details = Format-PortListeners -Listeners $listeners
        throw @"
A porta $Port ja esta em uso:
$details

Opcoes:
- rode em outra porta: scripts\windows\run_api.ps1 -Port 8003
- encerre manualmente o processo acima
- ou rode: scripts\windows\run_api.ps1 -StopExisting
"@
    }
}

Push-Location $ApiDir
try {
    & $VenvPython -m uvicorn app.main:app --host $HostAddress --port $Port
}
finally {
    Pop-Location
}
