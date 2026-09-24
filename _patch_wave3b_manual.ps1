$ErrorActionPreference = 'Stop'

$map = @{
  'exchange-dashboard' = 'exchange-dashboard-xns'
  'korechain-api' = 'korechain-api-xns'
  'kors-golive' = 'kors-golive-xns'
  'fabric-data' = 'fabric-data-xns'
}

$ingresses = @('exchange-dashboard', 'korechain-api', 'kors-golive', 'fabric-data')
$patched = 0
$failed = 0

foreach ($name in $ingresses) {
  $ing = kubectl --kubeconfig ./kubeconfig -n korenet get ingress $name -o json | ConvertFrom-Json
  $ops = @()

  for ($ri = 0; $ri -lt @($ing.spec.rules).Count; $ri++) {
    $rule = $ing.spec.rules[$ri]
    if (-not $rule.http) { continue }

    for ($pi = 0; $pi -lt @($rule.http.paths).Count; $pi++) {
      $svc = $rule.http.paths[$pi].backend.service.name
      if ($map.ContainsKey($svc)) {
        $ops += [pscustomobject]@{
          op = 'replace'
          path = "/spec/rules/$ri/http/paths/$pi/backend/service/name"
          value = $map[$svc]
        }
      }
    }
  }

  if ($ops.Count -eq 0) {
    continue
  }

  $patchJson = if ($ops.Count -eq 1) {
    '[' + (($ops[0] | ConvertTo-Json -Compress -Depth 8)) + ']'
  } else {
    $ops | ConvertTo-Json -Compress -Depth 8
  }
  $patchOut = kubectl --kubeconfig ./kubeconfig -n korenet patch ingress $name --type=json -p="$patchJson" 2>&1

  if ($LASTEXITCODE -eq 0) {
    $patched++
  } else {
    $failed++
    Write-Output ("PATCH_FAIL ingress=$name error=$($patchOut | Out-String)")
  }
}

Write-Output ("PATCH_SUMMARY patched=$patched failed=$failed")
