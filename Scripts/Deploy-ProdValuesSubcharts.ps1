#!/usr/bin/env pwsh
<#
.SYNOPSIS
    Deploy prod-values-akskoreneet.yaml subcharts as individual Helm releases (avoids 1MB umbrella secret limit).

.EXAMPLE
    .\Scripts\Deploy-ProdValuesSubcharts.ps1 -Charts fabric-data,customer-portal,koreid,lick
#>
[CmdletBinding()]
param(
    [string]$Namespace = 'korenet',
    [string]$ReleasePrefix = 'korenet-akskoreneet',
    [string[]]$Charts = @(
        'fabric-data',
        'customer-portal',
        'koreid',
        'korevalues',
        'lick',
        'licksovereign',
        'treasury',
        'korepulse',
        'koredoctor',
        'watchdog',
        'korebridge',
        'korerouter',
        'koreoracle',
        'governance',
        'compliance',
        'security',
        'quest',
        'unify',
        'korehq',
        'flashloan',
        'flashmint',
        'cardprocessor',
        'cardtokenvault',
        'validation'
    ),
    [switch]$DryRun
)

$ErrorActionPreference = 'Stop'
$RepoRoot = Resolve-Path (Join-Path $PSScriptRoot '..')
$UmbrellaCharts = Join-Path $RepoRoot 'Infrastructure/helm/KoreNet-umbrella/charts'
$GlobalValues = Join-Path $RepoRoot 'Infrastructure/helm/releases/global-akskoreneet.yaml'
$HelmFlags = @('--take-ownership', '--server-side=false', '--timeout', '15m')

if (-not (Test-Path $GlobalValues)) {
    python "$RepoRoot/Scripts/extract_prod_subchart_values.py" global 2>&1 | Out-Null
    $data = Get-Content (Join-Path $RepoRoot 'Infrastructure/helm/prod-values-akskoreneet.yaml') -Raw
    # ensure global fragment exists
}

# prod key -> chart directory name when they differ
$ChartDirMap = @{
    'bitcoin-service' = 'bitcoinservice'
    'mesh' = 'koremesh'
    'doctor' = 'koredoctor'
    'explorer' = 'korechain-blockscout'
    'controlcenter' = 'controlcenter'
    'card' = 'cards'
    'cryptohost-service' = 'cryptohostservice'
    'paylockx-monitor' = 'paylocksx'
    'flashloan' = 'flashloan-service'
    'kbtcnode' = 'korebtc-node'
}

function Resolve-ChartPath([string]$Name) {
    $dir = $ChartDirMap[$Name]
    if (-not $dir) { $dir = $Name }
    $path = Join-Path $UmbrellaCharts $dir
    if (-not (Test-Path (Join-Path $path 'Chart.yaml'))) {
        throw "Chart not found: $Name -> $path"
    }
    return $path
}

$results = @()
foreach ($chart in $Charts) {
    Write-Host "`n==> $chart" -ForegroundColor Cyan
    try {
        $valuesPath = & python "$RepoRoot/Scripts/extract_prod_subchart_values.py" $chart 2>&1
        if ($LASTEXITCODE -ne 0) { throw $valuesPath }
        $valuesPath = ($valuesPath | Select-Object -Last 1).Trim()

        $chartPath = Resolve-ChartPath $chart
        $release = "$ReleasePrefix-$chart"
        if ($chart -eq 'korebtc-node' -or $ChartDirMap.ContainsKey($chart) -and $ChartDirMap[$chart] -eq 'korebtc-node') {
            $release = "$ReleasePrefix-bitcoin-node"
        }

        $helmArgs = @(
            'upgrade', '--install', $release, $chartPath,
            '-n', $Namespace,
            '-f', $GlobalValues,
            '-f', $valuesPath
        ) + $HelmFlags

        if ($DryRun) {
            helm template $release $chartPath -n $Namespace -f $valuesPath 2>&1 | Out-Null
            if ($LASTEXITCODE -ne 0) { throw "helm template failed" }
            Write-Host "  [dry-run ok] $release" -ForegroundColor DarkGreen
            $results += [pscustomobject]@{ Chart = $chart; Release = $release; Status = 'dry-run-ok' }
            continue
        }

        $out = helm @helmArgs 2>&1
        if ($LASTEXITCODE -ne 0) { throw ($out | Out-String) }
        Write-Host "  [ok] $release" -ForegroundColor Green
        $results += [pscustomobject]@{ Chart = $chart; Release = $release; Status = 'ok' }
    }
    catch {
        Write-Host "  [fail] $($_.Exception.Message)" -ForegroundColor Red
        $results += [pscustomobject]@{ Chart = $chart; Release = $release; Status = "fail: $_" }
    }
}

Write-Host "`n=== Summary ===" -ForegroundColor Cyan
$results | Format-Table -AutoSize
$failed = @($results | Where-Object { $_.Status -notmatch '^(ok|dry-run-ok)$' })
if ($failed.Count -gt 0) { exit 1 }
