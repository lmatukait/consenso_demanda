$ErrorActionPreference = "Stop"

$RepoRoot = Resolve-Path (Join-Path $PSScriptRoot "..\..")
$WebDir = Join-Path $RepoRoot "apps\web"

function Enable-NodePath {
    $nodeDir = "C:\Program Files\nodejs"
    if ((-not (Get-Command npm -ErrorAction SilentlyContinue)) -and (Test-Path (Join-Path $nodeDir "npm.cmd"))) {
        $env:Path = "$nodeDir;$env:Path"
    }
}

Enable-NodePath
$npm = Get-Command npm -ErrorAction SilentlyContinue
if (-not $npm) {
    throw "npm nao encontrado no PATH. Instale Node.js LTS antes de instalar o frontend."
}

Push-Location $WebDir
try {
    npm install
    npm run build
}
finally {
    Pop-Location
}

Write-Host "Frontend instalado e compilado com sucesso."
