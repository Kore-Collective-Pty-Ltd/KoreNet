#requires -Version 7
# One-shot: enable cookie-based session affinity on all HTTP nginx ingresses.
# Skips gRPC ingresses. Idempotent. Reads snapshot from $env:TEMP\_all_ing.json.
$ErrorActionPreference = 'Stop'
$env:PATH = "$env:USERPROFILE\.azure-kubelogin;$env:USERPROFILE\.azure-kubectl;" + $env:PATH

$snap = Join-Path $env:TEMP '_all_ing.json'
if (-not (Test-Path $snap)) {
    kubectl get ingress -A -o json 2>&1 | Out-File -Encoding utf8 $snap
}
$j = Get-Content $snap -Raw | ConvertFrom-Json
$http = $j.items | Where-Object {
    -not ($_.metadata.name -match '-grpc$' -or
          $_.metadata.annotations.'nginx.ingress.kubernetes.io/backend-protocol' -eq 'GRPC')
}

$ann = @{
    'nginx.ingress.kubernetes.io/affinity'                  = 'cookie'
    'nginx.ingress.kubernetes.io/affinity-mode'             = 'persistent'
    'nginx.ingress.kubernetes.io/session-cookie-name'       = 'KORENET_AFFINITY'
    'nginx.ingress.kubernetes.io/session-cookie-max-age'    = '28800'
    'nginx.ingress.kubernetes.io/session-cookie-expires'    = '28800'
    'nginx.ingress.kubernetes.io/session-cookie-samesite'   = 'Lax'
    'nginx.ingress.kubernetes.io/session-cookie-path'       = '/'
}
$patch = @{ metadata = @{ annotations = $ann } } | ConvertTo-Json -Compress -Depth 5

$ok = 0; $fail = 0; $fails = @()
foreach ($ing in $http) {
    $ns = $ing.metadata.namespace; $nm = $ing.metadata.name
    $r = kubectl patch ingress $nm -n $ns --type merge -p $patch 2>&1
    if ($LASTEXITCODE -eq 0) { $ok++ } else { $fail++; $fails += "$ns/$nm : $r" }
}
Write-Host "===== PATCHED ok=$ok fail=$fail (of $($http.Count)) ====="
$fails | Select-Object -First 20 | ForEach-Object { '  FAIL ' + $_ }
