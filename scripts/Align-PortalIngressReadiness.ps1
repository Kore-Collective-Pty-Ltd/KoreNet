# Align portal ingress + readiness so nginx does not route traffic before pods are ready (503 on cold start).
$ErrorActionPreference = 'Stop'
$root = Join-Path $PSScriptRoot '..'
$files = Get-ChildItem -Path (Join-Path $root 'services') -Filter 'k8s.yaml' -Recurse |
    Where-Object { Select-String -Path $_.FullName -Pattern 'kind:\s*Ingress' -Quiet }

function Get-ProbeBlockPattern {
    param([string]$ProbeName)
    # Children are indented deeper than the probe key; block ends at next container sibling (8-space key).
    return '(?ms)^\s*' + [regex]::Escape($ProbeName) + ':\s*\r?\n(?<body>(?:\s{10,}.*\r?\n)*)(?=^\s{8}\S|\z)'
}

function Test-ProbeBlockUsesReady {
    param(
        [string]$Content,
        [string]$ProbeName
    )
    $pattern = Get-ProbeBlockPattern -ProbeName $ProbeName
    return ($Content -match $pattern) -and ($Matches.body -match 'path:\s*/ready\b')
}

function Set-ProbeBlockHealthToReady {
    param(
        [string]$Content,
        [string]$ProbeName
    )
    $pattern = Get-ProbeBlockPattern -ProbeName $ProbeName
    if (-not ($Content -match $pattern)) {
        return $Content
    }
    if ($Matches.body -match 'path:\s*/ready\b') {
        return $Content
    }
    $updatedBody = $Matches.body -replace 'path:\s*/health\b', 'path: /ready'
    if ($updatedBody -eq $Matches.body) {
        return $Content
    }
    $idx = $Content.IndexOf($Matches.body, [StringComparison]::Ordinal)
    if ($idx -lt 0) {
        return $Content
    }
    return $Content.Substring(0, $idx) + $updatedBody + $Content.Substring($idx + $Matches.body.Length)
}

foreach ($f in $files) {
    $c = Get-Content -Raw -Path $f.FullName
    $orig = $c
    if ($c -notmatch 'ingressClassName:\s*nginx') {
        $c = $c -replace '(?m)(^spec:\s*\r?\n)', "`$1  ingressClassName: nginx`n"
    }
    if ($c -match 'readinessProbe:' -and -not (Test-ProbeBlockUsesReady -Content $c -ProbeName 'readinessProbe')) {
        $c = Set-ProbeBlockHealthToReady -Content $c -ProbeName 'readinessProbe'
    }
    if ($c -match 'startupProbe:' -and -not (Test-ProbeBlockUsesReady -Content $c -ProbeName 'startupProbe')) {
        $c = Set-ProbeBlockHealthToReady -Content $c -ProbeName 'startupProbe'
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
