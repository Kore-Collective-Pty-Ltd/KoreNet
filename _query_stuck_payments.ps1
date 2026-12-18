$token = powershell -ExecutionPolicy Bypass -File "_gen_jwt.ps1"
$headers = @{ Authorization = "Bearer $token" }

# Query stuck payments
$stuckResponse = Invoke-WebRequest -Uri 'http://localhost:18080/api/v1/payment-recovery/stuck-payments?olderThanMinutes=60&limit=20' `
    -Method GET -Headers $headers -UseBasicParsing
Write-Host "Status: $($stuckResponse.StatusCode)"
$stuckResponse.Content | ConvertFrom-Json | ConvertTo-Json -Depth 5
