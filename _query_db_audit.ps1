$token = (powershell -ExecutionPolicy Bypass -File "_gen_jwt.ps1")
$headers = @{ Authorization = "Bearer $token" }

Write-Host "=== DB STATUS AUDIT ==="
$r = Invoke-WebRequest -Uri 'http://localhost:18080/api/v1/payment-recovery/db-status-audit' -Method GET -Headers $headers -UseBasicParsing
$data = $r.Content | ConvertFrom-Json
$data.statuses | Sort-Object count -Descending | ForEach-Object {
    Write-Host "  '$($_.status)': count=$($_.count), maxAmount=$($_.maxAmount), totalAmount=$($_.totalAmount)"
}

Write-Host ""
Write-Host "=== TOP 20 NON-TERMINAL BY AMOUNT (RAW SQL) ==="
$r2 = Invoke-WebRequest -Uri 'http://localhost:18080/api/v1/payment-recovery/top-payments-raw?limit=20' -Method GET -Headers $headers -UseBasicParsing
$data2 = $r2.Content | ConvertFrom-Json
Write-Host "Total non-terminal: $($data2.total)"
$data2.payments | ForEach-Object {
    Write-Host "  PaymentId: $($_.paymentId) | UETR: $($_.uetr) | Status: $($_.status) | Amount: $($_.amount) $($_.currency) | Bank: $($_.bankSwift)"
}
