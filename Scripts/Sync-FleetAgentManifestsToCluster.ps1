#Requires -Version 7.0
<#
.SYNOPSIS
  Sync Teams agent manifest folders into korenet-api pod and set Fleet__ManifestsRoot.
#>
param(
    [string]$Namespace = 'default',
    [string]$DeploymentName = 'korenet-korenet-api',
    [string]$PodLabelSelector = 'app.kubernetes.io/name=korenet-api',
    [string]$Container = 'korenet-korenet-api',
    [string]$MountPath = '/var/tmp/fleet-manifests',
    [string]$ManifestSubdir = 'current'
)

$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$manifestRoot = Join-Path $root 'MSTeamsNotification.Module\TeamsAgentManifests'
if (-not (Test-Path $manifestRoot)) { throw "Manifest root missing: $manifestRoot" }

$remoteManifestRoot = "$MountPath/$ManifestSubdir"

function Get-RunningPod {
    $deadline = (Get-Date).AddSeconds(120)
    while ((Get-Date) -lt $deadline) {
        $pods = kubectl get pods -n $Namespace -l $PodLabelSelector -o json 2>$null | ConvertFrom-Json
        $running = $pods.items | Where-Object { $_.status.phase -eq 'Running' } | Sort-Object {
            [datetime]$_.metadata.creationTimestamp
        } -Descending | Select-Object -First 1
        if ($running) { return $running.metadata.name }
        Start-Sleep -Seconds 3
    }
    throw "No Running pod with label $PodLabelSelector in $Namespace within 120s"
}

function Sync-ManifestTarToPod {
    param(
        [string]$PodName,
        [string]$StagingDir,
        [string]$RemoteRoot
    )
    $remoteTar = "$RemoteRoot/manifests.tar"
    $tarFile = Join-Path $env:TEMP ("fleet-manifests-{0}.tar" -f [guid]::NewGuid().ToString('N'))
    Push-Location $StagingDir
    try {
        tar -cf $tarFile .
        if ($LASTEXITCODE -ne 0) { throw "local tar create failed" }
        kubectl exec -n $Namespace $PodName -c $Container -- sh -c "rm -rf '$RemoteRoot' && mkdir -p '$RemoteRoot'"
        if ($LASTEXITCODE -ne 0) { throw "remote mkdir failed" }
        $tarName = Split-Path -Leaf $tarFile
        $tarDir = Split-Path -Parent $tarFile
        Push-Location $tarDir
        try {
            kubectl cp $tarName "${Namespace}/${PodName}:${remoteTar}" -c $Container
            if ($LASTEXITCODE -ne 0) { throw "kubectl cp failed" }
        } finally {
            Pop-Location
        }
        kubectl exec -n $Namespace $PodName -c $Container -- sh -c "tar -xf '$remoteTar' -C '$RemoteRoot' && rm -f '$remoteTar'"
        if ($LASTEXITCODE -ne 0) { throw "remote tar extract failed" }
    } finally {
        Pop-Location
        Remove-Item $tarFile -Force -ErrorAction SilentlyContinue
    }
}

$registryJson = Join-Path $root 'MSTeamsNotification.Module\fleet-registry.json'
$expectedCount = '43'
if (Test-Path $registryJson) {
    try {
        $expectedCount = [string]((Get-Content $registryJson -Raw | ConvertFrom-Json).agentCount)
    } catch { }
}

$currentRoot = kubectl get deploy $DeploymentName -n $Namespace -o jsonpath='{.spec.template.spec.containers[0].env[?(@.name=="Fleet__ManifestsRoot")].value}' 2>$null
$needsRollout = $currentRoot -ne $remoteManifestRoot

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

    if ($needsRollout) {
        Write-Host "Patching Fleet__ManifestsRoot=$remoteManifestRoot (was: $currentRoot)" -ForegroundColor Yellow
        $patch = @{
            spec = @{
                template = @{
                    spec = @{
                        containers = @(
                            @{
                                name = $Container
                                env  = @(
                                    @{ name = 'Fleet__ManifestsRoot'; value = $remoteManifestRoot }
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
        kubectl patch deployment $DeploymentName -n $Namespace --type=strategic --patch-file $patchFile | Out-Null
        Remove-Item $patchFile -Force -ErrorAction SilentlyContinue
        kubectl rollout status "deployment/$DeploymentName" -n $Namespace --timeout=180s
    }

    $pod = Get-RunningPod
    Write-Host "Syncing manifests to $Namespace/$pod at $remoteManifestRoot" -ForegroundColor Cyan
    Sync-ManifestTarToPod -PodName $pod -StagingDir $staging -RemoteRoot $remoteManifestRoot

    $count = kubectl exec -n $Namespace $pod -c $Container -- sh -c "find '$remoteManifestRoot' -name manifest.json | wc -l" 2>$null
    Write-Host "Fleet manifests synced: $count manifest.json files under $remoteManifestRoot" -ForegroundColor Green
} finally {
    Remove-Item -Path $staging -Recurse -Force -ErrorAction SilentlyContinue
}
