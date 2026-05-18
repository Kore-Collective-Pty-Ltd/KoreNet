# Align portal ingress + readiness so nginx does not route traffic before pods are ready (503 on cold start).
$ErrorActionPreference = 'Stop'
$root = Join-Path $PSScriptRoot '..'
$files = Get-ChildItem -Path (Join-Path $root 'services') -Filter 'k8s.yaml' -Recurse |
    Where-Object { Select-String -Path $_.FullName -Pattern 'kind:\s*Ingress' -Quiet }

foreach ($f in $files) {
    $c = Get-Content -Raw -Path $f.FullName
    $orig = $c
    if ($c -notmatch 'ingressClassName:\s*nginx') {
        $c = $c -replace '(?m)(^spec:\s*\r?\n)', "`$1  ingressClassName: nginx`n"
    }
    if ($c -match 'readinessProbe:' -and $c -notmatch 'path:\s*/ready') {
        $c = $c -replace '(readinessProbe:\s*\r?\n\s+httpGet:\s*\r?\n\s+)path:\s*/health', '${1}path: /ready'
    }
    if ($c -match 'startupProbe:' -and $c -notmatch 'startupProbe:[\s\S]*?path:\s*/ready') {
        $c = $c -replace '(startupProbe:\s*\r?\n\s+httpGet:\s*\r?\n\s+)path:\s*/health', '${1}path: /ready'
    }
    if ($c -notmatch 'nginx\.ingress\.kubernetes\.io/proxy-body-size') {
        $c = $c -replace '(nginx\.ingress\.kubernetes\.io/ssl-redirect:\s*"true")',
            "`$1`n    nginx.ingress.kubernetes.io/proxy-body-size: `"100m`""
    }
    if ($c -ne $orig) {
        Set-Content -Path $f.FullName -Value $c -NoNewline
        Write-Host "Updated $($f.FullName)"
    }
}
Write-Host 'Done.'
