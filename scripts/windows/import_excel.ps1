param(
    [Parameter(Mandatory = $true)]
    [string]$FilePath,

    [string]$Usuario,

    [string]$CenarioId,

    [string]$BaseUrl = "http://localhost:8002/api"
)

$ErrorActionPreference = "Stop"

Add-Type -AssemblyName System.Net.Http

$resolvedFile = Resolve-Path $FilePath
$fileInfo = Get-Item $resolvedFile

if ($fileInfo.Extension.ToLowerInvariant() -ne ".xlsx") {
    throw "Arquivo deve ter extensao .xlsx: $($fileInfo.FullName)"
}

$query = New-Object System.Collections.Generic.List[string]
if ($Usuario) {
    $query.Add("usuario=$([System.Uri]::EscapeDataString($Usuario))")
}
if ($CenarioId) {
    $query.Add("cenario_id=$([System.Uri]::EscapeDataString($CenarioId))")
}

$url = "$($BaseUrl.TrimEnd('/'))/importacoes/excel"
if ($query.Count -gt 0) {
    $url = $url + "?" + ($query -join "&")
}

$client = New-Object System.Net.Http.HttpClient
$client.Timeout = [System.TimeSpan]::FromHours(2)
$form = New-Object System.Net.Http.MultipartFormDataContent
$stream = $null
$fileContent = $null

try {
    $stream = [System.IO.File]::OpenRead($fileInfo.FullName)
    $fileContent = New-Object System.Net.Http.StreamContent($stream)
    $fileContent.Headers.ContentType = [System.Net.Http.Headers.MediaTypeHeaderValue]::Parse("application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    $form.Add($fileContent, "file", $fileInfo.Name)

    Write-Host "Enviando $($fileInfo.Name) para $url ..."
    $response = $client.PostAsync($url, $form).GetAwaiter().GetResult()
    $body = $response.Content.ReadAsStringAsync().GetAwaiter().GetResult()

    if (-not $response.IsSuccessStatusCode) {
        throw "Falha no envio. HTTP $([int]$response.StatusCode) $($response.ReasonPhrase): $body"
    }

    $importacao = $body | ConvertFrom-Json
    $importacaoId = $importacao.id
    Write-Host "Arquivo enviado com sucesso. ID da importacao: $importacaoId"
    Write-Host "Aguardando processamento..."

    $status = $importacao.status
    $totalLinhas = 0
    $totalErros = 0

    $statusUrl = "$($BaseUrl.TrimEnd('/'))/importacoes/$importacaoId/status"

    while ($status -eq "pendente" -or $status -eq "processando") {
        Start-Sleep -Seconds 5
        $statusResponse = $client.GetAsync($statusUrl).GetAwaiter().GetResult()
        if (-not $statusResponse.IsSuccessStatusCode) {
            throw "Erro ao obter status da importacao. HTTP $([int]$statusResponse.StatusCode)"
        }
        $statusBody = $statusResponse.Content.ReadAsStringAsync().GetAwaiter().GetResult()
        $importacao = $statusBody | ConvertFrom-Json
        $status = $importacao.status
        $totalLinhas = if ($importacao.total_linhas) { $importacao.total_linhas } else { 0 }
        $totalErros = if ($importacao.total_erros) { $importacao.total_erros } else { 0 }
        Write-Host "Status: $status | Linhas processadas: $totalLinhas | Erros: $totalErros"
    }

    if ($status -eq "erro") {
        Write-Error "A importacao falhou com erro: $($importacao.mensagem)"
    } elseif ($status -eq "concluida_com_erros") {
        Write-Warning "A importacao concluiu com erros ($totalErros erros)."
        Write-Host "Consulte os erros via endpoint de erros: $($BaseUrl.TrimEnd('/'))/importacoes/$importacaoId/erros"
    } else {
        Write-Host "Importacao concluida com sucesso! Total de linhas: $totalLinhas"
    }

    $importacao
}
finally {
    if ($fileContent) {
        $fileContent.Dispose()
    }
    if ($stream) {
        $stream.Dispose()
    }
    $form.Dispose()
    $client.Dispose()
}
