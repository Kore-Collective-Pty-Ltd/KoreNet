$ErrorActionPreference = 'Stop'

$mappingPath = '.\_no_endpoint_mapped_candidates.json'
if (-not (Test-Path $mappingPath)) {
  throw "Missing mapping file: $mappingPath"
}

$candidates = Get-Content $mappingPath -Raw | ConvertFrom-Json
$eligible = @($candidates | Where-Object {
  $_.namespace -eq 'default' -and $_.hasCrossNamespaceHealthyTwin -eq $true -and $_.candidateTargetNamespace
})

if ($eligible.Count -eq 0) {
  Write-Output 'NO_ELIGIBLE_CANDIDATES'
  exit 0
}

# Deduplicate services for shim creation.
$serviceTargets = @{}
foreach ($e in $eligible) {
  $key = "$($e.namespace)|$($e.service)"
  if (-not $serviceTargets.ContainsKey($key)) {
    $serviceTargets[$key] = [pscustomobject]@{
      namespace = $e.namespace
      service = $e.service
      targetNamespace = $e.candidateTargetNamespace
    }
  }
}

# Helper: keep DNS-1123 and length <= 63.
function Get-ShimName([string]$serviceName) {
  $base = ($serviceName.ToLower() -replace '[^a-z0-9-]', '-')
  $suffix = '-xns'
  $maxBaseLen = 63 - $suffix.Length
  if ($base.Length -gt $maxBaseLen) {
    $base = $base.Substring(0, $maxBaseLen)
  }
  return "$base$suffix"
}

$shimCreated = 0
$shimUnchanged = 0
$shimFailed = 0
$patchApplied = 0
$patchNoop = 0
$patchFailed = 0

# Create or update shims.
foreach ($entry in $serviceTargets.Values) {
  $shimName = Get-ShimName $entry.service
  $externalName = "$($entry.service).$($entry.targetNamespace).svc.cluster.local"

  $manifest = @"
apiVersion: v1
kind: Service
metadata:
  name: $shimName
  namespace: $($entry.namespace)
spec:
  type: ExternalName
  externalName: $externalName
  ports:
  - name: http
    port: 80
    targetPort: 80
"@

  try {
    $applyOut = $manifest | kubectl --kubeconfig ./kubeconfig apply -f - 2>&1
    if ($LASTEXITCODE -ne 0) { throw ($applyOut | Out-String) }

    $outText = ($applyOut | Out-String)
    if ($outText -match ' created') { $shimCreated++ }
    elseif ($outText -match ' unchanged') { $shimUnchanged++ }
    else { $shimUnchanged++ }
  } catch {
    $shimFailed++
    Write-Output "SHIM_FAILED namespace=$($entry.namespace) service=$($entry.service) shim=$shimName error=$($_.Exception.Message)"
  }
}

# Patch ingresses: replace backend service names that match eligible services.
$byIngress = $eligible | Group-Object namespace, ingress
foreach ($grp in $byIngress) {
  $first = $grp.Group[0]
  $ns = $first.namespace
  $ingressName = $first.ingress

  try {
    $ing = kubectl --kubeconfig ./kubeconfig -n $ns get ingress $ingressName -o json | ConvertFrom-Json
  } catch {
    $patchFailed++
    Write-Output "PATCH_FAILED namespace=$ns ingress=$ingressName error=ingress_not_found"
    continue
  }

  $svcMap = @{}
  foreach ($item in $grp.Group) {
    $svcMap[$item.service] = Get-ShimName $item.service
  }

  $ops = @()
  for ($ri = 0; $ri -lt @($ing.spec.rules).Count; $ri++) {
    $rule = $ing.spec.rules[$ri]
    if (-not $rule.http -or -not $rule.http.paths) { continue }

    for ($pi = 0; $pi -lt @($rule.http.paths).Count; $pi++) {
      $pathObj = $rule.http.paths[$pi]
      if (-not $pathObj.backend -or -not $pathObj.backend.service) { continue }

      $svcName = $pathObj.backend.service.name
      if ([string]::IsNullOrWhiteSpace($svcName)) { continue }
      if (-not $svcMap.ContainsKey($svcName)) { continue }

      $shimName = $svcMap[$svcName]
      if ($svcName -ne $shimName) {
        $ops += [pscustomobject]@{
          op = 'replace'
          path = "/spec/rules/$ri/http/paths/$pi/backend/service/name"
          value = $shimName
        }
      }

      # ExternalName shim exposes port 80.
      $ops += [pscustomobject]@{
        op = 'replace'
        path = "/spec/rules/$ri/http/paths/$pi/backend/service/port/number"
        value = 80
      }
    }
  }

  if ($ops.Count -eq 0) {
    $patchNoop++
    continue
  }

  $patchJson = $ops | ConvertTo-Json -Depth 8 -Compress
  try {
    $patchOut = kubectl --kubeconfig ./kubeconfig -n $ns patch ingress $ingressName --type=json -p="$patchJson" 2>&1
    if ($LASTEXITCODE -ne 0) { throw ($patchOut | Out-String) }
    $patchApplied++
  } catch {
    $patchFailed++
    Write-Output "PATCH_FAILED namespace=$ns ingress=$ingressName error=$($_.Exception.Message)"
  }
}

Write-Output ("SUMMARY SHIM_CREATED=" + $shimCreated + " SHIM_UNCHANGED=" + $shimUnchanged + " SHIM_FAILED=" + $shimFailed)
Write-Output ("SUMMARY PATCH_APPLIED=" + $patchApplied + " PATCH_NOOP=" + $patchNoop + " PATCH_FAILED=" + $patchFailed)
