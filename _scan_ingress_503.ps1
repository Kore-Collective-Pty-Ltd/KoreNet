$ErrorActionPreference = 'Stop'
$ing = kubectl get ingress -A -o json | ConvertFrom-Json
$rows = @()

foreach ($item in $ing.items) {
  $ns = $item.metadata.namespace
  $ingName = $item.metadata.name

  foreach ($r in @($item.spec.rules)) {
    if ($null -eq $r.http -or $null -eq $r.http.paths) { continue }

    foreach ($p in @($r.http.paths)) {
      $svc = $p.backend.service.name
      if ([string]::IsNullOrWhiteSpace($svc)) { continue }

      $port = if ($p.backend.service.port.number) { [string]$p.backend.service.port.number } else { [string]$p.backend.service.port.name }
      $path = $p.path

      kubectl -n $ns get svc $svc -o name 1>$null 2>$null
      if (-not $?) {
        $rows += [pscustomobject]@{
          namespace = $ns
          ingress = $ingName
          host = $r.host
          path = $path
          service = $svc
          port = $port
          status = 'MISSING_SERVICE'
        }
        continue
      }

      $epJson = kubectl -n $ns get endpoints $svc -o json 2>$null
      if (-not $?) {
        $rows += [pscustomobject]@{
          namespace = $ns
          ingress = $ingName
          host = $r.host
          path = $path
          service = $svc
          port = $port
          status = 'MISSING_ENDPOINTS_OBJECT'
        }
        continue
      }

      $ep = $epJson | ConvertFrom-Json
      $addrCount = 0
      foreach ($s in @($ep.subsets)) {
        if ($s -and $s.addresses) { $addrCount += @($s.addresses).Count }
      }

      if ($addrCount -eq 0) {
        $rows += [pscustomobject]@{
          namespace = $ns
          ingress = $ingName
          host = $r.host
          path = $path
          service = $svc
          port = $port
          status = 'NO_ENDPOINT_ADDRESSES'
        }
      }
    }
  }
}

$rows | Sort-Object namespace, ingress, service, path | ConvertTo-Json -Depth 6 | Set-Content -Encoding utf8 _ingress_503_candidates.json

Write-Output ('TOTAL_ISSUES=' + $rows.Count)
$rows | Group-Object status | Sort-Object Name | ForEach-Object { Write-Output ('STATUS=' + $_.Name + ' COUNT=' + $_.Count) }
$rows | Select-Object -First 40 | Format-Table -AutoSize
