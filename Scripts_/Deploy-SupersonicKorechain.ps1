#!/usr/bin/env pwsh
<#
.SYNOPSIS
    Deploy Supersonic service and inject Supersonic env across all KoreChain workloads on AKS.

.EXAMPLE
    .\Scripts\Deploy-SupersonicKorechain.ps1
    .\Scripts\Deploy-SupersonicKorechain.ps1 -SkipHelm -PatchOnly
#>
[CmdletBinding()]
param(
    [string]$PrimaryNamespace = 'korenet',
    [switch]$SkipHelm,
    [switch]$PatchOnly,
    [switch]$DryRun
)

$ErrorActionPreference = 'Stop'
$RepoRoot = Resolve-Path (Join-Path $PSScriptRoot '..')
$SupersonicEnv = @(
    @{ name = 'SUPERSONIC_ENABLED'; value = 'true' },
    @{ name = 'SUPERSONIC_PARALLEL_PROCESSING'; value = 'true' },
    @{ name = 'SUPERSONIC_BATCH_SIZE'; value = '1000' },
    @{ name = 'SUPERSONIC_CACHE_ENABLED'; value = 'true' },
    @{ name = 'SUPERSONIC_COMPRESSION'; value = 'true' },
    @{ name = 'SUPERSONIC_ASYNC_OPERATIONS'; value = 'true' },
    @{ name = 'SUPERSONIC_PARALLEL_DOWNLOADS'; value = '8' },
    @{ name = 'SUPERSONIC_PARALLEL_VALIDATIONS'; value = '16' },
    @{ name = 'BLOCKCHAIN_FAST_SYNC'; value = 'true' },
    @{ name = 'BLOCKCHAIN_CACHE_SIZE'; value = '65536' },
    @{ name = 'BLOCKCHAIN_MEMPOOL_SIZE'; value = '32768' },
    @{ name = 'BLOCKCHAIN_MAX_CONNECTIONS'; value = '500' },
    @{ name = 'BLOCKCHAIN_PARALLEL_THREADS'; value = '32' },
    @{ name = 'BLOCKCHAIN_SNAP_SYNC'; value = 'true' },
    @{ name = 'BLOCKCHAIN_STATE_SYNC'; value = 'true' },
    @{ name = 'BLOCKCHAIN_TYPE'; value = 'korechain' }
)

function Test-HasSupersonicEnv {
    param($Resource)
    $env = $Resource.spec.template.spec.containers[0].env
    if (-not $env) { return $false }
    return ($env | Where-Object { $_.name -eq 'SUPERSONIC_ENABLED' }).Count -gt 0
}

function Get-KorechainWorkloads {
    $items = kubectl get deploy,sts -A -o json | ConvertFrom-Json
    foreach ($item in $items.items) {
        $name = $item.metadata.name
        if ($name -notmatch 'korechain') { continue }
        [pscustomobject]@{
            Kind      = $item.kind
            Namespace = $item.metadata.namespace
            Name      = $name
            Resource  = $item
        }
    }
}

function Add-SupersonicEnvToResource {
    param($Kind, $Namespace, $Name)
    if ($DryRun) {
        Write-Host "  [dry-run] would patch $Kind/$Name in $Namespace" -ForegroundColor DarkGreen
        return $true
    }
    $patches = @()
    foreach ($e in $SupersonicEnv) {
        $patches += @{
            op    = 'add'
            path  = '/spec/template/spec/containers/0/env/-'
            value = $e
        }
    }
    $patchJson = $patches | ConvertTo-Json -Compress -Depth 5
    $kindLower = $Kind.ToLower()
    $result = kubectl patch $kindLower $Name -n $Namespace --type='json' -p $patchJson 2>&1
    if ($LASTEXITCODE -ne 0) {
        # env path may not exist \x9d create env array first
        $init = kubectl patch $kindLower $Name -n $Namespace --type='json' -p '[{"op":"add","path":"/spec/template/spec/containers/0/env","value":[]}]' 2>&1
        $result = kubectl patch $kindLower $Name -n $Namespace --type='json' -p $patchJson 2>&1
    }
    if ($LASTEXITCODE -ne 0) {
        Write-Host "  [skip] $Kind/$Name ($Namespace): $result" -ForegroundColor Yellow
        return $false
    }
    Write-Host "  [ok] $Kind/$Name ($Namespace)" -ForegroundColor Green
    return $true
}

Write-Host "`n==> Supersonic across KoreChain" -ForegroundColor Cyan

if (-not $PatchOnly -and -not $SkipHelm) {
    Write-Host "`n-- Helm: supersonic + korechain charts" -ForegroundColor Cyan
    $charts = @(
        @{ Chart = 'supersonic'; Release = 'korenet-akskoreneet-supersonic' },
        # Besu: patch live STS `korechain-besu` only \x97 do not install a second release (AKV tenantId / fullnameOverride).
        @{ Chart = 'korechain-orchestration'; Release = 'korenet-akskoreneet-korechain-orchestration' },
        @{ Chart = 'korechain-api'; Release = 'korenet-akskoreneet-korechain-api' },
        @{ Chart = 'korechain-listener'; Release = 'korenet-akskoreneet-korechain-listener' },
        @{ Chart = 'korechain-blockscout'; Release = 'korenet-akskoreneet-korechain-blockscout-backend' }
    )
    $envFile = Join-Path $RepoRoot 'Infrastructure/helm/releases/supersonic-env-korechain.yaml'
    $globalFile = Join-Path $RepoRoot 'Infrastructure/helm/releases/global-akskoreneet.yaml'
    foreach ($c in $charts) {
        $chartPath = Join-Path $RepoRoot "Infrastructure/helm/KoreNet-umbrella/charts/$($c.Chart)"
        if (-not (Test-Path (Join-Path $chartPath 'Chart.yaml'))) {
            Write-Host "  [skip] chart missing: $($c.Chart)" -ForegroundColor Yellow
            continue
        }
        $valuesPath = Join-Path $RepoRoot "Infrastructure/helm/releases/$($c.Chart)-korechain.yaml"
        if (-not (Test-Path $valuesPath)) {
            @"
helmInstance: korenet-akskoreneet
fullnameOverride: $($c.Release -replace '^korenet-akskoreneet-','korenet-akskoreneet-')
enabled: true
env:
"@ | Set-Content $valuesPath -Encoding utf8
            Get-Content $envFile | Add-Content $valuesPath
        }
        if ($DryRun) {
            helm template $c.Release $chartPath -n $PrimaryNamespace -f $globalFile -f $valuesPath 2>&1 | Out-Null
            if ($LASTEXITCODE -eq 0) { Write-Host "  [dry-run ok] $($c.Release)" -ForegroundColor DarkGreen }
            continue
        }
        helm upgrade --install $c.Release $chartPath -n $PrimaryNamespace `
            -f $globalFile -f $valuesPath `
            --take-ownership --server-side=false --timeout 10m 2>&1 | Out-Null
        if ($LASTEXITCODE -eq 0) {
            Write-Host "  [ok] $($c.Release)" -ForegroundColor Green
        } else {
            Write-Host "  [warn] $($c.Release) helm failed (will still patch live workloads)" -ForegroundColor Yellow
        }
    }
}

Write-Host "`n-- Patch live KoreChain Deployments/StatefulSets" -ForegroundColor Cyan
$ok = 0
$skip = 0
foreach ($w in Get-KorechainWorkloads) {
    if (Test-HasSupersonicEnv $w.Resource) {
        Write-Host "  [exists] $($w.Kind)/$($w.Name) ($($w.Namespace))" -ForegroundColor DarkGray
        $skip++
        continue
    }
    if (Add-SupersonicEnvToResource -Kind $w.Kind -Namespace $w.Namespace -Name $w.Name) { $ok++ }
}
Write-Host "`nPatched: $ok | Already had Supersonic: $skip" -ForegroundColor Cyan
Write-Host "Done." -ForegroundColor Cyan
