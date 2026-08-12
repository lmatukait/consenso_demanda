param(
    [string]$Usuario = "",
    [string]$ApiBaseUrl = "http://127.0.0.1:8002/api",
    [string[]]$Files = @(),
    [switch]$Cli
)

$ErrorActionPreference = "Stop"
$root = Resolve-Path (Join-Path $PSScriptRoot "..\..")

if ($Cli) {
    $python = Join-Path $root "apps\api\.venv\Scripts\python.exe"
    if (-not (Test-Path $python)) { $python = "python" }
    Push-Location (Join-Path $root "apps\api")
    try {
        $arguments = @(
            "-m", "app.importers.bases.import_all",
            "--folder", (Join-Path $root "bases"),
            "--usuario", $Usuario
        )
        if ($Files.Count -gt 0) {
            $arguments += "--files"
            $arguments += $Files
        }
        & $python @arguments
        exit $LASTEXITCODE
    }
    finally {
        Pop-Location
    }
}

$query = if ($Usuario) { "?usuario=$([uri]::EscapeDataString($Usuario))" } else { "" }
Invoke-RestMethod -Method Post -Uri "$ApiBaseUrl/importacoes/bases$query"
