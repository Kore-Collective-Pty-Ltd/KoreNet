param(
    [string]$SbConn = $env:AZURE_SERVICEBUS_CONNECTION_STRING
)

if ([string]::IsNullOrWhiteSpace($SbConn)) {
    throw "SbConn is empty: set AZURE_SERVICEBUS_CONNECTION_STRING (sourced from Azure Key Vault) or pass -SbConn. Never hardcode the Service Bus key."
}

$contexts = kubectl config get-contexts --no-headers |
    Where-Object { $_ -match "clusterUser" -and $_ -match "akskoreneet" } |
    ForEach-Object { $_.Trim() -replace "^\*\s+", "" -replace "\s+.*", "" }

Write-Host "Targeting $($contexts.Count) clusters..."

$success = 0
$failed = 0

foreach ($ctx in $contexts) {
    try {
        $yaml = kubectl create secret generic servicebus-connection `
            --from-literal="SERVICEBUS_CONNECTION_STRING=$SbConn" `
            --from-literal="SERVICE_BUS_CONNECTION_STRING=$SbConn" `
            --from-literal="AZURE_SERVICEBUS_CONNECTION_STRING=$SbConn" `
            --from-literal="AZURE_SERVICE_BUS_CONNECTION_STRING=$SbConn" `
            --namespace korenet --context $ctx `
            --dry-run=client -o yaml 2>&1
        
        $result = $yaml | kubectl apply -f - --context $ctx --namespace korenet 2>&1
        Write-Host "[$ctx] $result"
        $success++
    } catch {
        Write-Host "[$ctx] ERROR: $_"
        $failed++
    }
}

Write-Host "`nDone. Success: $success / Failed: $failed"
