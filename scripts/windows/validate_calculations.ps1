param(
    [string]$WorkbookPath = "",
    [string]$ScenarioId = "",
    [string]$OutputPath = "",
    [switch]$SkipImportReconciliation
)

$ErrorActionPreference = "Stop"
$root = Resolve-Path (Join-Path $PSScriptRoot "..\..")
if (-not $WorkbookPath) {
    $WorkbookPath = Join-Path $root "Prévia Orçamento 2026 - Mai.26 (Final).xlsx"
}
if (-not $OutputPath) {
    $OutputPath = Join-Path $root "reports\reconciliation"
}
$python = Join-Path $root "apps\api\.venv\Scripts\python.exe"
if (-not (Test-Path $python)) { $python = "python" }

$arguments = @(
    "-m", "app.validation.reconciliation",
    "--workbook", $WorkbookPath,
    "--output", $OutputPath
)
if ($ScenarioId) {
    $arguments += @("--scenario-id", $ScenarioId)
}

Push-Location (Join-Path $root "apps\api")
try {
    & $python @arguments
    $calculationExitCode = $LASTEXITCODE
    if (-not $SkipImportReconciliation) {
        & $python -m app.validation.import_reconciliation `
            --workbook $WorkbookPath `
            --bases (Join-Path $root "bases") `
            --output $OutputPath
        if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    }
    exit $calculationExitCode
}
finally {
    Pop-Location
}
