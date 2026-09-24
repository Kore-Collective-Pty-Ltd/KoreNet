$token = (powershell -ExecutionPolicy Bypass -File "_gen_jwt.ps1")
$headers = @{ Authorization = "Bearer $token" }

Write-Host "=== ALL NON-TERMINAL (olderThanMinutes=0) ==="
$r = Invoke-WebRequest -Uri 'http://localhost:18080/api/v1/payment-recovery/stuck-payments?olderThanMinutes=0&limit=200' -Method GET -Headers $headers -UseBasicParsing
$data = $r.Content | ConvertFrom-Json
Write-Host "Total: $($data.total)"
Write-Host ""

$data.stuckPayments | Group-Object status | Sort-Object Count -Descending | ForEach-Object {
    Write-Host "  STATUS '$($_.Name)': $($_.Count)"
}
Write-Host ""
$data.stuckPayments | Sort-Object amount -Descending | Select-Object -First 20 | ForEach-Object {
    Write-Host "  $($_.paymentId) | $($_.status) | $($_.amount) $($_.currency) | UETR: $($_.uetr) | Bank: $($_.bankSwift)"
}
