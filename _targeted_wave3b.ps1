$ErrorActionPreference = 'Stop'

$targets = @(
  @{ service = 'exchange-dashboard'; targetNs = 'default' },
  @{ service = 'korechain-api'; targetNs = 'default' },
  @{ service = 'kors-golive'; targetNs = 'default' },
  @{ service = 'fabric-data'; targetNs = 'default' }
)

function Get-ShimName([string]$serviceName) {
  $base = ($serviceName.ToLower() -replace '[^a-z0-9-]', '-')
  if ($base.Length -gt 59) {
    $base = $base.Substring(0, 59)
  }
  return "$base-xns"
}

$created = 0
$updated = 0
$patched = 0

foreach ($t in $targets) {
  $svcJson = kubectl --kubeconfig ./kubeconfig -n korenet get svc $t.service -o json 2>$null
  if ($LASTEXITCODE -ne 0 -or [string]::IsNullOrWhiteSpace($svcJson)) {
    continue
  }

  $svc = $svcJson | ConvertFrom-Json
  $shim = Get-ShimName $t.service

  $portsYaml = @()
  foreach ($p in @($svc.spec.ports)) {
    $name = if ($p.name) { $p.name } else { "p$($p.port)" }
    $targetPort = if ($p.targetPort) { $p.targetPort } else { $p.port }
    $proto = if ($p.protocol) { $p.protocol } else { 'TCP' }
    $portsYaml += "  - name: $name`n    port: $($p.port)`n    targetPort: $targetPort`n    protocol: $proto"
  }

  if ($portsYaml.Count -eq 0) {
    $portsYaml = @(
      '  - name: http',
      '    port: 80',
      '    targetPort: 80',
      '    protocol: TCP'
    )
  }

  $manifest = @"
apiVersion: v1
kind: Service
metadata:
  name: $shim
  namespace: korenet
spec:
  type: ExternalName
  externalName: $($t.service).$($t.targetNs).svc.cluster.local
  ports:
$($portsYaml -join "`n")
"@

  $applyOut = $manifest | kubectl --kubeconfig ./kubeconfig apply -f -
  if (($applyOut | Out-String) -match ' created') {
    $created++
  } else {
    $updated++
  }
}

$ings = kubectl --kubeconfig ./kubeconfig -n korenet get ingress -o json | ConvertFrom-Json
foreach ($ing in $ings.items) {
  $ops = @()
  for ($ri = 0; $ri -lt @($ing.spec.rules).Count; $ri++) {
    $r = $ing.spec.rules[$ri]
    if (-not $r.http) { continue }

    for ($pi = 0; $pi -lt @($r.http.paths).Count; $pi++) {
      $p = $r.http.paths[$pi]
      if (-not $p.backend.service) { continue }

      foreach ($t in $targets) {
        if ($p.backend.service.name -eq $t.service) {
          $ops += [pscustomobject]@{
            op = 'replace'
            path = "/spec/rules/$ri/http/paths/$pi/backend/service/name"
            value = (Get-ShimName $t.service)
          }
        }
      }
    }
  }

  if ($ops.Count -gt 0) {
    $patchJson = ConvertTo-Json -InputObject @($ops) -Compress -Depth 8
    kubectl --kubeconfig ./kubeconfig -n korenet patch ingress $ing.metadata.name --type=json -p="$patchJson" | Out-Null
    if ($LASTEXITCODE -eq 0) {
      $patched++
    }
  }
}

Write-Output ("SUMMARY SHIM_CREATED=$created SHIM_UPDATED=$updated ING_PATCHED=$patched")
