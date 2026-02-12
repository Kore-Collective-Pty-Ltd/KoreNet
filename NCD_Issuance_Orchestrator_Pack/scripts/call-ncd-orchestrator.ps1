param(
  [Parameter(Mandatory=$true)][string]$Endpoint,
  [Parameter(Mandatory=$true)][string]$PayloadFile,
  [string]$OutFile = "response.json",
  [string]$CorrelationId = ""
)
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
