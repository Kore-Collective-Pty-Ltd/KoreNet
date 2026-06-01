$token = (powershell -ExecutionPolicy Bypass -File "_gen_jwt.ps1")
$headers = @{ Authorization = "Bearer $token" }

# Query RAIL_DISPATCH specifically
$url = 'http://localhost:18080/api/v1/payment-recovery/stuck-payments?olderThanMinutes=1&limit=50&status=RAIL_DISPATCH'
try {
    $r = Invoke-WebRequest -Uri $url -Method GET -Headers $headers -UseBasicParsing
    Write-Host "Status: $($r.StatusCode)"
    $r.Content | ConvertFrom-Json | ConvertTo-Json -Depth 5
} catch {
    Write-Host "Error: $_"
    
    # Fall back to all non-terminal
    $url2 = 'http://localhost:18080/api/v1/payment-recovery/stuck-payments?olderThanMinutes=1&limit=50'
    $r2 = Invoke-WebRequest -Uri $url2 -Method GET -Headers $headers -UseBasicParsing
    Write-Host "All stuck (status $($r2.StatusCode)):"
    $data = $r2.Content | ConvertFrom-Json
    Write-Host "Total: $($data.total)"
    $data.stuckPayments | ForEach-Object { Write-Host "$($_.paymentId) | $($_.status) | $($_.amount) $($_.currency) | UETR: $($_.uetr)" }
}
