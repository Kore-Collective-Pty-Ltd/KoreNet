# Emergency PNR kill-switch \x9d emits pnr.kill.armed, freezes executions (intake continues).
param(
    [string]$ArmedBy = $env:USERNAME,
    [string]$Reason = "Operator emergency halt per Day-0 runbook",
    [Parameter(Mandatory = $true)]
    [string]$ApiBaseUrl,
    [string]$BearerToken = "",
    [string]$ApiKey = ""
)

$ErrorActionPreference = "Stop"

$base = $ApiBaseUrl.Trim().TrimEnd('/')
if ([string]::IsNullOrWhiteSpace($base)) {
    throw "ApiBaseUrl is required (e.g. https://api.korenet.cloud or https://kors-golive.korenet.cloud)"
}

$body = @{
    armedBy = $ArmedBy
    reason = $Reason
} | ConvertTo-Json

$headers = @{ "Content-Type" = "application/json"; "Accept" = "application/json" }
if ($BearerToken) {
    $headers["Authorization"] = "Bearer $BearerToken"
} elseif ($env:SENTINEL_BEARER) {
    $headers["Authorization"] = "Bearer $env:SENTINEL_BEARER"
}
if ($ApiKey) {
    $headers["X-API-Key"] = $ApiKey
} elseif ($env:CRM_API_KEY) {
    $headers["X-API-Key"] = $env:CRM_API_KEY
}

$result = Invoke-RestMethod -Method Post -Uri "$base/api/v1/pnr/kill/arm" -Headers $headers -Body $body
Write-Host "Kill-switch armed. correlationId=$($result.correlationId) goLiveRevoked=$($result.goLiveRevoked)"
Write-Host "Verify: GET $base/api/v1/pnr/kill/status and EventBus pnr.kill.armed"
if (-not $result.eventBusPublished) {
    Write-Warning "EventBus publish returned false [byte 0x9d] check Service Bus connection and hub queue config"
}
