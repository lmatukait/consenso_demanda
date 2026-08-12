param(
    [switch]$SkipDbCheck,
    [switch]$SkipMigrations
)

$ErrorActionPreference = "Stop"

$RepoRoot = Resolve-Path (Join-Path $PSScriptRoot "..\..")
$ApiDir = Join-Path $RepoRoot "apps\api"
$EnvPath = Join-Path $RepoRoot ".env"
$VenvDir = Join-Path $ApiDir ".venv"
$VenvPython = Join-Path $VenvDir "Scripts\python.exe"

function Test-PythonCandidate([string]$Exe, [string[]]$Args) {
    try {
        & $Exe @Args -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 11) else 1)" *> $null
        return $LASTEXITCODE -eq 0
    }
    catch {
        return $false
    }
}

function Get-PythonCommand {
    $py = Get-Command py -ErrorAction SilentlyContinue
    if ($py) {
        foreach ($version in @("-3.12", "-3.11", "-3.13", "-3.14", "-3")) {
            if (Test-PythonCandidate -Exe $py.Source -Args @($version)) {
                return [PSCustomObject]@{
                    Exe = $py.Source
                    Args = @($version)
                    Display = "py $version"
                }
            }
        }
    }

    foreach ($commandName in @("python", "python3")) {
        $python = Get-Command $commandName -ErrorAction SilentlyContinue
        if ($python -and (Test-PythonCandidate -Exe $python.Source -Args @())) {
            return [PSCustomObject]@{
                Exe = $python.Source
                Args = @()
                Display = $python.Source
            }
        }
    }

    throw "Python 3.11+ nao encontrado no PATH."
}

function Invoke-NativeCommand {
    param(
        [Parameter(Mandatory = $true)]
        [string]$FilePath,

        [Parameter(Mandatory = $true)]
        [string[]]$ArgumentList,

        [Parameter(Mandatory = $true)]
        [string]$ErrorMessage
    )

    & $FilePath @ArgumentList
    if ($LASTEXITCODE -ne 0) {
        throw $ErrorMessage
    }
}

function Read-EnvFileValue([string]$Key) {
    if (-not (Test-Path $EnvPath)) {
        return $null
    }

    $line = Get-Content $EnvPath | Where-Object { $_ -match "^$Key=" } | Select-Object -First 1
    if (-not $line) {
        return $null
    }

    return $line.Substring($Key.Length + 1).Trim('"')
}

if (-not (Test-Path $EnvPath)) {
    throw "Arquivo .env nao encontrado em $EnvPath. Crie-o a partir de .env.example antes de instalar a API."
}

$pythonCommand = Get-PythonCommand
if (-not (Test-Path $VenvPython)) {
    $pythonExe = $pythonCommand.Exe
    $pythonArgs = @($pythonCommand.Args)
    Write-Host "Criando ambiente virtual com $($pythonCommand.Display)..."
    Invoke-NativeCommand `
        -FilePath $pythonExe `
        -ArgumentList ($pythonArgs + @("-m", "venv", $VenvDir)) `
        -ErrorMessage "Falha ao criar ambiente virtual em $VenvDir usando $($pythonCommand.Display)."
}

if (-not (Test-Path $VenvPython)) {
    throw "Ambiente virtual criado de forma incompleta: $VenvPython nao foi encontrado. Remova a pasta $VenvDir e execute novamente."
}

Invoke-NativeCommand `
    -FilePath $VenvPython `
    -ArgumentList @("-m", "pip", "install", "--upgrade", "pip") `
    -ErrorMessage "Falha ao atualizar pip no ambiente virtual."
Push-Location $ApiDir
try {
    Invoke-NativeCommand `
        -FilePath $VenvPython `
        -ArgumentList @("-m", "pip", "install", "-e", ".[dev]") `
        -ErrorMessage "Falha ao instalar dependencias da API."

    foreach ($key in @("UPLOAD_DIR", "LOG_DIR", "EXPORT_DIR")) {
        $path = Read-EnvFileValue $key
        if ($path) {
            New-Item -ItemType Directory -Force -Path $path | Out-Null
        }
    }

    if (-not $SkipDbCheck) {
        Invoke-NativeCommand `
            -FilePath $VenvPython `
            -ArgumentList @("-m", "app.cli.check_db") `
            -ErrorMessage "Falha ao validar conexao com SQL Server. Confira o .env ou rode com -SkipDbCheck para diagnosticos sem validacao."
    }

    if (-not $SkipMigrations) {
        Invoke-NativeCommand `
            -FilePath $VenvPython `
            -ArgumentList @("-m", "alembic", "upgrade", "head") `
            -ErrorMessage "Falha ao executar migrations Alembic."
    }
}
finally {
    Pop-Location
}

Write-Host "API instalada com sucesso."
