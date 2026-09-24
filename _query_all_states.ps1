$token = (powershell -ExecutionPolicy Bypass -File "_gen_jwt.ps1")
$headers = @{ Authorization = "Bearer $token" }

# Check if there's a $25M payment (around 25000000) in settled records
$r = Invoke-WebRequest -Uri 'http://localhost:18080/api/v1/payment-recovery/db-status-audit' -Method GET -Headers $headers -UseBasicParsing

# Use raw SQL via the top-payments endpoint but for ALL amounts
# Also check the rails service for stuck dispatches directly
Write-Host "Checking rails module for RAIL_DISPATCH state..."
$r2 = Invoke-WebRequest -Uri 'http://localhost:18080/api/v1/payment-recovery/top-payments-raw?limit=50' -Method GET -Headers $headers -UseBasicParsing
$d = $r2.Content | ConvertFrom-Json
Write-Host "Non-terminal: $($d.total)"

# Check GFO endpoint for failed/blocked
Write-Host ""
Write-Host "=== GFO: blocked ==="
$r3 = Invoke-WebRequest -Uri 'http://localhost:18080/api/v1/payments/blocked' -Method GET -Headers $headers -UseBasicParsing
$d3 = $r3.Content | ConvertFrom-Json
Write-Host "Blocked count: $($d3.total)"

Write-Host ""
Write-Host "=== GFO: failed ==="
$r4 = Invoke-WebRequest -Uri 'http://localhost:18080/api/v1/payments/failed' -Method GET -Headers $headers -UseBasicParsing
$d4 = $r4.Content | ConvertFrom-Json
Write-Host "Failed count: $($d4.total)"

Write-Host ""
Write-Host "=== GFO: incomplete ==="
$r5 = Invoke-WebRequest -Uri 'http://localhost:18080/api/v1/payments/incomplete' -Method GET -Headers $headers -UseBasicParsing
$d5 = $r5.Content | ConvertFrom-Json
Write-Host "Incomplete count: $($d5.total)"
$d5.items | Sort-Object amount -Descending | Select-Object -First 5 | ForEach-Object {
    Write-Host "  $($_.paymentId) | $($_.status) | $($_.amount) $($_.currency)"
}
