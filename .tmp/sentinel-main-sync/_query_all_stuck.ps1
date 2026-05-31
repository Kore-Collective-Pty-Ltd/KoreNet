$token = (powershell -ExecutionPolicy Bypass -File "_gen_jwt.ps1")
$headers = @{ Authorization = "Bearer $token" }

# Get all non-terminal stuck payments, sorted by amount descending
$url = 'http://localhost:18080/api/v1/payment-recovery/stuck-payments?olderThanMinutes=1&limit=100'
$r = Invoke-WebRequest -Uri $url -Method GET -Headers $headers -UseBasicParsing
$data = $r.Content | ConvertFrom-Json

Write-Host "Total stuck: $($data.total)"
Write-Host ""

# Show distinct statuses
$statuses = $data.stuckPayments | Group-Object status | Sort-Object Count -Descending
Write-Host "=== STATUS BREAKDOWN ==="
$statuses | ForEach-Object { Write-Host "  $($_.Name): $($_.Count) payments" }
Write-Host ""

# Show top 10 by amount
Write-Host "=== TOP 10 BY AMOUNT ==="
$data.stuckPayments | Sort-Object amount -Descending | Select-Object -First 10 | ForEach-Object {
    Write-Host "  PaymentId: $($_.paymentId)"
    Write-Host "  Amount: $($_.amount) $($_.currency)"
    Write-Host "  Status: $($_.status)"
    Write-Host "  UETR: $($_.uetr)"
    Write-Host "  BankSwift: $($_.bankSwift)"
    Write-Host "  StuckMinutes: $($_.stuckMinutes)"
    Write-Host "  ---"
}
