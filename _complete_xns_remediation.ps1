$ErrorActionPreference = 'Stop'

$mapping = Get-Content .\_no_endpoint_mapped_candidates.json -Raw | ConvertFrom-Json
$eligible = @($mapping | Where-Object { $_.namespace -eq 'default' -and $_.hasCrossNamespaceHealthyTwin -eq $true -and $_.candidateTargetNamespace })

function Get-ShimName([string]$serviceName) {
  $base = ($serviceName.ToLower() -replace '[^a-z0-9-]', '-')
  $suffix = '-xns'
  $maxBaseLen = 63 - $suffix.Length
  if ($base.Length -gt $maxBaseLen) { $base = $base.Substring(0, $maxBaseLen) }
  "$base$suffix"
}

$existingSvc = kubectl --kubeconfig ./kubeconfig -n default get svc -o json | ConvertFrom-Json
$existingNames = @{}
foreach ($s in $existingSvc.items) { $existingNames[$s.metadata.name] = $true }

# Step 1: create missing shims.
$createCount = 0
$skipCount = 0
$createFail = 0
$serviceTargets = @{}
foreach ($e in $eligible) {
  if (-not $serviceTargets.ContainsKey($e.service)) {
    $serviceTargets[$e.service] = $e.candidateTargetNamespace
  }
}

foreach ($svc in $serviceTargets.Keys) {
  $targetNs = $serviceTargets[$svc]
  $shim = Get-ShimName $svc
  if ($existingNames.ContainsKey($shim)) {
    $skipCount++
    continue
  }

  $manifest = @"
apiVersion: v1
kind: Service
metadata:
  name: $shim
  namespace: default
spec:
  type: ExternalName
  externalName: $svc.$targetNs.svc.cluster.local
  ports:
  - name: http
    port: 80
    targetPort: 80
"@

  try {
    $null = $manifest | kubectl --kubeconfig ./kubeconfig apply -f -
    $createCount++
    $existingNames[$shim] = $true
  } catch {
    $createFail++
    Write-Output "CREATE_SHIM_FAILED service=$svc shim=$shim targetNs=$targetNs error=$($_.Exception.Message)"
  }
}

# Step 2: patch ingresses to shim service names where available.
$ings = kubectl --kubeconfig ./kubeconfig -n default get ingress -o json | ConvertFrom-Json
$patchApplied = 0
$patchNoop = 0
$patchFail = 0

foreach ($ing in $ings.items) {
  $ops = @()

  for ($ri = 0; $ri -lt @($ing.spec.rules).Count; $ri++) {
    $rule = $ing.spec.rules[$ri]
    if (-not $rule.http -or -not $rule.http.paths) { continue }

    for ($pi = 0; $pi -lt @($rule.http.paths).Count; $pi++) {
      $pathObj = $rule.http.paths[$pi]
      if (-not $pathObj.backend -or -not $pathObj.backend.service) { continue }

      $svcName = $pathObj.backend.service.name
      if ([string]::IsNullOrWhiteSpace($svcName)) { continue }

      $shim = Get-ShimName $svcName
      if (-not $existingNames.ContainsKey($shim)) { continue }
      if ($svcName -eq $shim) { continue }

      $ops += [pscustomobject]@{ op = 'replace'; path = "/spec/rules/$ri/http/paths/$pi/backend/service/name"; value = $shim }

      # ExternalName shim standard ingress target port.
      $ops += [pscustomobject]@{ op = 'replace'; path = "/spec/rules/$ri/http/paths/$pi/backend/service/port/number"; value = 80 }
    }
  }

  if ($ops.Count -eq 0) {
    $patchNoop++
    continue
  }

  try {
    $patchJson = $ops | ConvertTo-Json -Compress -Depth 8
    $null = kubectl --kubeconfig ./kubeconfig -n default patch ingress $ing.metadata.name --type=json -p="$patchJson"
    $patchApplied++
  } catch {
    $patchFail++
    Write-Output "PATCH_FAILED ingress=$($ing.metadata.name) error=$($_.Exception.Message)"
  }
}

Write-Output ("SUMMARY CREATE_SHIM_CREATED=" + $createCount + " CREATE_SHIM_SKIPPED=" + $skipCount + " CREATE_SHIM_FAILED=" + $createFail)
Write-Output ("SUMMARY PATCH_APPLIED=" + $patchApplied + " PATCH_NOOP=" + $patchNoop + " PATCH_FAILED=" + $patchFail)
