#Requires -Version 7.0
<#
.SYNOPSIS
  Sync Teams agent manifest folders into korenet-api pod and set Fleet__ManifestsRoot.
#>
param(
    [string]$Namespace = 'default',
    [string]$AppLabel = 'korenet-api',
    [string]$Container = 'korenet-api',
    [string]$MountPath = '/tmp/fleet-manifests'
)

$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$manifestRoot = Join-Path $root 'MSTeamsNotification.Module\TeamsAgentManifests'
if (-not (Test-Path $manifestRoot)) { throw "Manifest root missing: $manifestRoot" }

function Sync-ManifestTarToPod {
    param(
        [string]$PodName,
        [string]$StagingDir
    )
    Push-Location $StagingDir
    try {
        tar -cf - . | kubectl exec -i -n $Namespace $PodName -c $Container -- sh -c "mkdir -p $MountPath && rm -rf ${MountPath}/* && tar -xf - -C $MountPath"
        if ($LASTEXITCODE -ne 0) { throw "tar stream into pod failed" }
    } finally {
        Pop-Location
    }
}

$pod = kubectl get pods -n $Namespace -l "app=$AppLabel" -o jsonpath='{.items[0].metadata.name}' 2>$null
if (-not $pod) { throw "No running pod with label app=$AppLabel in $Namespace" }

Write-Host "Target pod: $Namespace/$pod" -ForegroundColor Cyan

$staging = Join-Path $env:TEMP ("fleet-manifests-{0}" -f [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $staging -Force | Out-Null
try {
    Get-ChildItem $manifestRoot -Directory |
        Where-Object { $_.Name -ne 'production_zips' } |
        ForEach-Object {
            $dest = Join-Path $staging $_.Name
            New-Item -ItemType Directory -Path $dest -Force | Out-Null
            foreach ($file in @('manifest.json', 'declarative-agent-manifest.json', 'korenet-tools-plugin.json', 'korenet-tools-openapi.json')) {
                $src = Join-Path $_.FullName $file
                if (Test-Path $src) { Copy-Item $src (Join-Path $dest $file) -Force }
            }
        }

    Sync-ManifestTarToPod -PodName $pod -StagingDir $staging

    $registryJson = Join-Path $root 'MSTeamsNotification.Module\fleet-registry.json'
    $expectedCount = '43'
    if (Test-Path $registryJson) {
        try {
            $expectedCount = [string]((Get-Content $registryJson -Raw | ConvertFrom-Json).agentCount)
        } catch { }
    }

    $patch = @{
        spec = @{
            template = @{
                spec = @{
                    containers = @(
                        @{
                            name = $Container
                            env  = @(
                                @{ name = 'Fleet__ManifestsRoot'; value = $MountPath }
                                @{ name = 'Fleet__ExpectedAgentCount'; value = $expectedCount }
                            )
                        }
                    )
                }
            }
        }
    } | ConvertTo-Json -Depth 10 -Compress

    $patchFile = Join-Path $env:TEMP 'korenet-api-fleet-manifests-patch.json'
    $patch | Set-Content -Path $patchFile -Encoding utf8
    kubectl patch deployment $AppLabel -n $Namespace --type=strategic --patch-file $patchFile | Out-Null
    Remove-Item $patchFile -Force -ErrorAction SilentlyContinue

    Write-Host "Patched deployment env Fleet__ManifestsRoot=$MountPath; waiting for rollout..." -ForegroundColor Yellow
    kubectl rollout status "deployment/$AppLabel" -n $Namespace --timeout=180s

    $newPod = kubectl get pods -n $Namespace -l "app=$AppLabel" -o jsonpath='{.items[0].metadata.name}'
    Write-Host "Re-sync after rollout to $newPod..." -ForegroundColor Gray
    Sync-ManifestTarToPod -PodName $newPod -StagingDir $staging

    Write-Host "Fleet manifests synced to cluster." -ForegroundColor Green
} finally {
    Remove-Item -Path $staging -Recurse -Force -ErrorAction SilentlyContinue
}
