param(
  [string]$Endpoint = "",
  [Parameter(Mandatory=$true)][string]$PayloadFile,
  [string]$OutFile = "response.json",
  [string]$CorrelationId = "",
  [string]$Environment = "production",
  [string]$ConfigFile = ""
)

if ([string]::IsNullOrWhiteSpace($ConfigFile)) {
  if ($Environment -eq "production") {
    $ConfigFile = Join-Path $PSScriptRoot "..\config\production.json"
  }
}

if ([string]::IsNullOrWhiteSpace($Endpoint)) {
  if ([string]::IsNullOrWhiteSpace($ConfigFile) -or -not (Test-Path $ConfigFile)) {
    throw "Endpoint was not provided and config file was not found. Set -Endpoint or provide -ConfigFile."
  }

  $config = Get-Content $ConfigFile -Raw | ConvertFrom-Json
  if ($config.logicApp.manualInvokeEndpoint) {
    $Endpoint = $config.logicApp.manualInvokeEndpoint
  } elseif ($config.logicApp.endpoint) {
    $Endpoint = $config.logicApp.endpoint
  } else {
    throw "Config file does not contain logicApp.manualInvokeEndpoint or logicApp.endpoint."
  }
}

if (-not (Test-Path $PayloadFile)) {
  throw "Payload file does not exist: $PayloadFile"
}

if ([string]::IsNullOrWhiteSpace($CorrelationId)) {
  $CorrelationId = "KORE-NCD-" + (Get-Date -Format "yyyyMMdd-HHmmss")
}
$body = Get-Content $PayloadFile -Raw
$headers = @{
  "Content-Type"     = "application/json"
  "x-correlation-id" = $CorrelationId
}
$max = 3
for ($i=1; $i -le $max; $i++) {
  try {
    $resp = Invoke-RestMethod -Method POST -Uri $Endpoint -Headers $headers -Body $body -TimeoutSec 120
    $resp | ConvertTo-Json -Depth 20 | Out-File $OutFile -Encoding utf8
    Write-Host "OK correlationId=$CorrelationId -> $OutFile"
    exit 0
  } catch {
    Write-Host "Attempt $i failed: $($_.Exception.Message)"
    if ($i -eq $max) { throw }
    Start-Sleep -Seconds (2 * $i)
  }
}
