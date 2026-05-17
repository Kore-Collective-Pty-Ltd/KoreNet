# Emergency PNR kill-switch — emits pnr.kill.armed, freezes executions (intake continues).
param(
    [string]$ArmedBy = $env:USERNAME,
    [string]$Reason = "Operator emergency halt per Day-0 runbook",
    [string]$ApiBaseUrl = "",
    [string]$BearerToken = ""
)

$ErrorActionPreference = "Stop"
if (-not $ApiBaseUrl) {
    Write-Error "ApiBaseUrl required (e.g. https://api.korenet.cloud or kors-golive internal URL)"
}

$body = @{
    armedBy = $ArmedBy
    reason = $Reason
} | ConvertTo-Json

$headers = @{ "Content-Type" = "application/json" }
if ($BearerToken) { $headers["Authorization"] = "Bearer $BearerToken" }

$result = Invoke-RestMethod -Method Post -Uri "$ApiBaseUrl/api/v1/pnr/kill/arm" -Headers $headers -Body $body
Write-Host "Kill-switch armed. correlationId=$($result.correlationId) goLiveRevoked=$($result.goLiveRevoked)"
Write-Host "Verify: GET $ApiBaseUrl/api/v1/pnr/kill/status and EventBus pnr.kill.armed"
if (-not $result.eventBusPublished) {
    Write-Warning "EventBus publish returned false — check Service Bus connection and hub queue config"
}
