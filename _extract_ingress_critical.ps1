$data = Get-Content .\_ingress_503_candidates_scoped.json -Raw | ConvertFrom-Json
$critical = @($data | Where-Object { $_.status -in @('MISSING_SERVICE','MISSING_ENDPOINTS_OBJECT') })
$json = if ($critical.Count -eq 0) { '[]' } else { $critical | ConvertTo-Json -Depth 5 }
Set-Content .\_ingress_critical_missing.json -Value $json -Encoding utf8
Get-Content .\_ingress_critical_missing.json
