param(
    [string]$BaseUrl = "https://deployment-orchestrator.korenet.cloud",
    [string]$OutputPath = ".tmp/deployment-orchestrator-request.json",
    [string]$BearerToken,
    [string]$LickSignature,
    [switch]$Submit
)

$ErrorActionPreference = "Stop"

function New-Headers {
    param([string]$Token)

    $headers = @{ Accept = "application/json" }
    if ($Token) {
        $headers["Authorization"] = "Bearer $Token"
    }

    return $headers
}

function Ensure-Directory {
    param([string]$Path)

    $directory = Split-Path -Parent $Path
    if ($directory -and -not (Test-Path -LiteralPath $directory)) {
        New-Item -ItemType Directory -Path $directory -Force | Out-Null
    }
}

$normalizedBaseUrl = $BaseUrl.TrimEnd('/')
$headers = New-Headers -Token $BearerToken

Write-Host "Fetching preset plan from $normalizedBaseUrl ..."
$presetPlan = Invoke-RestMethod -Method Get -Uri "$normalizedBaseUrl/api/v1/deployment-orchestrator/preset-plan" -Headers $headers

if ($LickSignature) {
    $presetPlan.requestTemplate.lickSignature = $LickSignature
}

Ensure-Directory -Path $OutputPath
$presetPlan.requestTemplate | ConvertTo-Json -Depth 20 | Set-Content -LiteralPath $OutputPath -Encoding UTF8
Write-Host "Request template written to $OutputPath"

if (-not $Submit) {
    Write-Host "Submission skipped. Edit the request file if needed, then rerun with -Submit."
    return
}

$requestBody = Get-Content -LiteralPath $OutputPath -Raw
Write-Host "Submitting deployment request ..."
$submitHeaders = New-Headers -Token $BearerToken
$submitHeaders["Content-Type"] = "application/json"
$result = Invoke-RestMethod -Method Post -Uri "$normalizedBaseUrl/api/v1/deployment-orchestrator/deploy-all" -Headers $submitHeaders -Body $requestBody
$result | ConvertTo-Json -Depth 20