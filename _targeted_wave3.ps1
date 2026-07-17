$ErrorActionPreference = 'Stop'

# Durable fix for recurring pay-recon backend name drift.
@"
apiVersion: v1
kind: Service
metadata:
  name: http
  namespace: korenet
spec:
  selector:
    app.kubernetes.io/instance: korenet-akskoreneet
    app.kubernetes.io/name: payment-reconciliation
  ports:
  - name: http
    port: 5000
    targetPort: 5000
"@ | kubectl --kubeconfig ./kubeconfig apply -f -

$targets = @(
  @{ ns = 'korenet'; service = 'customer-portal'; targetNs = 'default' },
  @{ ns = 'korenet'; service = 'elite-bank'; targetNs = 'default' },
  @{ ns = 'korenet'; service = 'fabric-data'; targetNs = 'default' },
  @{ ns = 'korenet'; service = 'unify'; targetNs = 'default' },
  @{ ns = 'korenet'; service = 'exchange-dashboard'; targetNs = 'default' },
  @{ ns = 'korenet'; service = 'korechain-api'; targetNs = 'default' },
  @{ ns = 'korenet'; service = 'kors-golive'; targetNs = 'default' },
  @{ ns = 'korenetprod'; service = 'lickcli'; targetNs = 'default' },
  @{ ns = 'korenetprod'; service = 'sentinelcli'; targetNs = 'default' }
)

function Get-ShimName([string]$serviceName) {
  $base = ($serviceName.ToLower() -replace '[^a-z0-9-]', '-')
  if ($base.Length -gt 59) {
    $base = $base.Substring(0, 59)
  }
  return "$base-xns"
}

$shimCreated = 0
$shimUpdated = 0
$patched = 0
$patchFail = 0

foreach ($t in $targets) {
  $svcJson = kubectl --kubeconfig ./kubeconfig -n $t.ns get svc $t.service -o json 2>$null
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
  namespace: $($t.ns)
spec:
  type: ExternalName
  externalName: $($t.service).$($t.targetNs).svc.cluster.local
  ports:
$($portsYaml -join "`n")
"@

  $applyOut = $manifest | kubectl --kubeconfig ./kubeconfig apply -f -
  if (($applyOut | Out-String) -match ' created') {
    $shimCreated++
  } else {
    $shimUpdated++
  }

  $ings = kubectl --kubeconfig ./kubeconfig -n $t.ns get ingress -o json | ConvertFrom-Json
  foreach ($ing in $ings.items) {
    $ops = @()
    for ($ri = 0; $ri -lt @($ing.spec.rules).Count; $ri++) {
      $r = $ing.spec.rules[$ri]
      if (-not $r.http) { continue }

      for ($pi = 0; $pi -lt @($r.http.paths).Count; $pi++) {
        $p = $r.http.paths[$pi]
        if (-not $p.backend.service) { continue }
        if ($p.backend.service.name -eq $t.service) {
          $ops += [pscustomobject]@{
            op = 'replace'
            path = "/spec/rules/$ri/http/paths/$pi/backend/service/name"
            value = $shim
          }
        }
      }
    }

    if ($ops.Count -gt 0) {
      $patchJson = ConvertTo-Json -InputObject @($ops) -Compress -Depth 8
      $patchOut = kubectl --kubeconfig ./kubeconfig -n $t.ns patch ingress $ing.metadata.name --type=json -p="$patchJson" 2>&1
      if ($LASTEXITCODE -eq 0) {
        $patched++
      } else {
        $patchFail++
        Write-Output ("PATCH_FAIL ns=$($t.ns) ingress=$($ing.metadata.name)")
      }
    }
  }
}

Write-Output ("SUMMARY SHIM_CREATED=$shimCreated SHIM_UPDATED=$shimUpdated ING_PATCHED=$patched PATCH_FAIL=$patchFail")
