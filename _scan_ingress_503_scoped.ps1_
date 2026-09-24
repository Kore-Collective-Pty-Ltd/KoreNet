$ErrorActionPreference = 'Stop'
$targetNamespaces = @('default','korenet','korenetprod')
$issues = @()
$kubectlArgs = @('--kubeconfig', './kubeconfig')

foreach ($ns in $targetNamespaces) {
  $svcMap = @{}
  $epMap = @{}

  try {
    $svcs = kubectl @kubectlArgs -n $ns get svc -o json | ConvertFrom-Json
    foreach ($s in $svcs.items) { $svcMap[$s.metadata.name] = $s }
  } catch {
    continue
  }

  try {
    $eps = kubectl @kubectlArgs -n $ns get endpoints -o json | ConvertFrom-Json
    foreach ($e in $eps.items) { $epMap[$e.metadata.name] = $e }
  } catch {}

  $ings = kubectl @kubectlArgs -n $ns get ingress -o json | ConvertFrom-Json
  foreach ($ing in $ings.items) {
    foreach ($r in @($ing.spec.rules)) {
      if (-not $r.http) { continue }
      foreach ($p in @($r.http.paths)) {
        $svcName = $p.backend.service.name
        if ([string]::IsNullOrWhiteSpace($svcName)) { continue }

        if (-not $svcMap.ContainsKey($svcName)) {
          $issues += [pscustomobject]@{
            namespace = $ns
            ingress = $ing.metadata.name
            host = $r.host
            path = $p.path
            service = $svcName
            status = 'MISSING_SERVICE'
          }
          continue
        }

        $svcType = $svcMap[$svcName].spec.type
        if ($svcType -eq 'ExternalName') {
          continue
        }

        if (-not $epMap.ContainsKey($svcName)) {
          $issues += [pscustomobject]@{
            namespace = $ns
            ingress = $ing.metadata.name
            host = $r.host
            path = $p.path
            service = $svcName
            status = 'MISSING_ENDPOINTS_OBJECT'
          }
          continue
        }

        $addr = 0
        foreach ($subset in @($epMap[$svcName].subsets)) {
          if ($subset.addresses) { $addr += @($subset.addresses).Count }
        }

        if ($addr -eq 0) {
          $issues += [pscustomobject]@{
            namespace = $ns
            ingress = $ing.metadata.name
            host = $r.host
            path = $p.path
            service = $svcName
            status = 'NO_ENDPOINT_ADDRESSES'
          }
        }
      }
    }
  }
}

$issues | Sort-Object namespace, ingress, service, path | ConvertTo-Json -Depth 5 | Set-Content -Encoding utf8 _ingress_503_candidates_scoped.json
Write-Output ('TOTAL_ISSUES=' + $issues.Count)
$issues | Group-Object status | Sort-Object Name | ForEach-Object { Write-Output ('STATUS=' + $_.Name + ' COUNT=' + $_.Count) }
$issues | Select-Object -First 40 | Format-Table -AutoSize
