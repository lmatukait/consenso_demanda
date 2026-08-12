param(
    [int]$Port = 3000,
    [string]$HostName = "0.0.0.0"
)

$ErrorActionPreference = "Stop"

$RepoRoot = Resolve-Path (Join-Path $PSScriptRoot "..\..")
$WebDir = Join-Path $RepoRoot "apps\web"
$StandaloneDir = Join-Path $WebDir ".next\standalone"
$StandaloneServer = Join-Path $StandaloneDir "server.js"
$StaticSource = Join-Path $WebDir ".next\static"
$StaticTargetRoot = Join-Path $StandaloneDir ".next"
$StaticTarget = Join-Path $StaticTargetRoot "static"

function Enable-NodePath {
    $nodeDir = "C:\Program Files\nodejs"
    if ((-not (Get-Command npm -ErrorAction SilentlyContinue)) -and (Test-Path (Join-Path $nodeDir "npm.cmd"))) {
        $env:Path = "$nodeDir;$env:Path"
    }
}

Enable-NodePath
$node = Get-Command node -ErrorAction SilentlyContinue
if (-not $node) {
    throw "node nao encontrado no PATH. Instale Node.js LTS antes de iniciar o frontend."
}

if (-not (Test-Path $StandaloneServer)) {
    throw "Build standalone nao encontrado. Execute 'npm run build' em $WebDir antes de iniciar o frontend."
}

if (Test-Path $StaticSource) {
    if (-not (Test-Path $StaticTargetRoot)) {
        New-Item -ItemType Directory -Path $StaticTargetRoot | Out-Null
    }
    if (Test-Path $StaticTarget) {
        Remove-Item -LiteralPath $StaticTarget -Recurse -Force
    }
    Copy-Item -LiteralPath $StaticSource -Destination $StaticTarget -Recurse -Force
}

$env:PORT = "$Port"
$env:HOSTNAME = "$HostName"
Push-Location $StandaloneDir
try {
    & $node.Source $StandaloneServer
}
finally {
    Pop-Location
}
