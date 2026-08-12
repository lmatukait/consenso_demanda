param(
    [Parameter(Mandatory = $true)]
    [string]$ScenarioId,
    [string]$ApiBaseUrl = "http://127.0.0.1:8002/api"
)

$ErrorActionPreference = "Stop"
Invoke-RestMethod -Method Post -Uri "$ApiBaseUrl/cenarios/$ScenarioId/recalcular"
