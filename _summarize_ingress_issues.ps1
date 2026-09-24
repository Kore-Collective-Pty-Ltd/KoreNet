$data = Get-Content .\_ingress_503_candidates_scoped.json -Raw | ConvertFrom-Json

'---MISSING_SERVICE---'
$data | Where-Object { $_.status -eq 'MISSING_SERVICE' } |
  Select-Object namespace, ingress, host, path, service |
  Format-Table -AutoSize

'---MISSING_ENDPOINTS_OBJECT---'
$data | Where-Object { $_.status -eq 'MISSING_ENDPOINTS_OBJECT' } |
  Select-Object namespace, ingress, host, path, service |
  Format-Table -AutoSize

'---TOP_NO_ENDPOINTS_BY_SERVICE---'
$data | Where-Object { $_.status -eq 'NO_ENDPOINT_ADDRESSES' } |
  Group-Object service |
  Sort-Object Count -Descending |
  Select-Object -First 30 Name, Count |
  Format-Table -AutoSize
