$token = (powershell -ExecutionPolicy Bypass -File "_gen_jwt.ps1")
$headers = @{ Authorization = "Bearer $token" }

Write-Host "=== PENDING PAYMENTS ==="
$r1 = Invoke-WebRequest -Uri 'http://localhost:18080/api/v1/payments/pending' -Method GET -Headers $headers -UseBasicParsing
$data1 = $r1.Content | ConvertFrom-Json
Write-Host "Total pending: $($data1.total)"
$data1.payments | ForEach-Object { Write-Host "  $($_.paymentId) | $($_.status) | $($_.amount) $($_.currency) | UETR: $($_.uetr)" }

Write-Host ""
Write-Host "=== PROCESSING PAYMENTS ==="
$r2 = Invoke-WebRequest -Uri 'http://localhost:18080/api/v1/payments/processing' -Method GET -Headers $headers -UseBasicParsing
$data2 = $r2.Content | ConvertFrom-Json
Write-Host "Total processing: $($data2.total)"
$data2.payments | ForEach-Object { Write-Host "  $($_.paymentId) | $($_.status) | $($_.amount) $($_.currency) | UETR: $($_.uetr)" }
