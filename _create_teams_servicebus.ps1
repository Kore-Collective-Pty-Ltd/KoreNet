$tok = az account get-access-token --resource "https://management.azure.com/" --query accessToken -o tsv
Write-Host "Token length: $($tok.Length)"
$sub = "5ebb02ce-71f3-409b-91d3-e33bd7352b03"
$base = "https://management.azure.com/subscriptions/$sub/resourceGroups/korenetprod/providers/Microsoft.ServiceBus/namespaces/korenet-servicebus-premium"
$ver = "api-version=2021-11-01"
$topicBody = '{"properties":{"defaultMessageTimeToLive":"P14D","maxSizeInMegabytes":5120}}'
$subBody    = '{"properties":{"maxDeliveryCount":10,"defaultMessageTimeToLive":"P14D","lockDuration":"PT30S"}}'
$headers    = @{ Authorization = "Bearer $tok"; "Content-Type" = "application/json" }

foreach ($topic in @("korenet-teams-events", "teams-case-updates")) {
    try {
        $r = Invoke-WebRequest -Uri "$base/topics/$topic`?$ver" -Method PUT -Headers $headers -Body $topicBody -UseBasicParsing
        Write-Host "CREATED topic '$topic': HTTP $($r.StatusCode)"
    } catch {
        Write-Host "ERROR topic '$topic': $($_.Exception.Response.StatusCode.value__) - $($_.ErrorDetails.Message)"
    }
}

try {
    $r = Invoke-WebRequest -Uri "$base/topics/korenet-teams-events/subscriptions/teams-integration?$ver" -Method PUT -Headers $headers -Body $subBody -UseBasicParsing
    Write-Host "CREATED subscription 'teams-integration': HTTP $($r.StatusCode)"
} catch {
    Write-Host "ERROR subscription: $($_.Exception.Response.StatusCode.value__) - $($_.ErrorDetails.Message)"
}
