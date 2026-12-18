#Requires -Version 7.0
<#
.SYNOPSIS
  Ensure EventBus, Graph, and Teams channel wiring is complete in repo and cluster.

.DESCRIPTION
  1. Verifies repo wiring (channels, topic map, Helm, appsettings)
  2. Syncs channel IDs into config files from infra/teams/eventbus-channel-ids.json
  3. Optionally pushes Key Vault secrets and applies K8s ConfigMaps/secrets
  4. Restarts mcp-eventbus, mcp-graph, and teams-integration so pods pick up new maps
  5. Verifies live cluster env matches expected team/channel IDs

.EXAMPLE
  pwsh -File Scripts/Ensure-EventBusTeamsChannelWiring.ps1 -PushKeyVault -ApplyCluster

.EXAMPLE
  pwsh -File Scripts/Ensure-EventBusTeamsChannelWiring.ps1 -RepoOnly
#>
[CmdletBinding()]
param(
    [switch]$PushKeyVault,
    [switch]$ApplyCluster,
    [switch]$RepoOnly,
    [switch]$SkipRestart,
    [string]$KeyVaultName = 'koreconfigsa'
)

$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$idsPath = Join-Path $root 'infra\teams\eventbus-channel-ids.json'
$expectedTeamId = (Get-Content $idsPath -Raw | ConvertFrom-Json).teamId
$expectedOpsChannel = (
    (Get-Content $idsPath -Raw | ConvertFrom-Json).channels |
    Where-Object slug -eq 'korenet-ops' |
    Select-Object -First 1
).channelId

Write-Host "`n=== Ensure EventBus + Graph + Teams channel wiring ===" -ForegroundColor Cyan

& (Join-Path $PSScriptRoot 'Sync-EventBusTeamsChannelWiring.ps1') `
    -PushKeyVault:$PushKeyVault `
    -ApplyKubectl:$ApplyCluster `
    -KeyVaultName $KeyVaultName

& (Join-Path $PSScriptRoot 'Test-EventBusTeamsChannelWiring.ps1')
if ($LASTEXITCODE -ne 0) { throw 'Repo wiring verification failed' }

if ($RepoOnly) {
    Write-Host "`n[RepoOnly] Skipping cluster apply/restart." -ForegroundColor DarkGray
    exit 0
}

if ($ApplyCluster) {
    if (-not (Get-Command kubectl -ErrorAction SilentlyContinue)) {
        throw 'kubectl required for -ApplyCluster'
    }

    if (-not $SkipRestart) {
        Write-Host "`nRestarting workloads to reload ConfigMaps..." -ForegroundColor Yellow
        $rollouts = @(
            @{ ns = 'korenet-copilot'; deploy = 'mcp-eventbus' },
            @{ ns = 'korenet-copilot'; deploy = 'mcp-graph' },
            @{ ns = 'korenet'; deploy = 'korenet-akskoreneet-teams-teams-integration' }
        )
        foreach ($r in $rollouts) {
            $exists = kubectl get deployment $r.deploy -n $r.ns -o name 2>$null
            if (-not $exists) {
                Write-Host "  [skip] $($r.ns)/$($r.deploy) not found" -ForegroundColor DarkGray
                continue
            }
            kubectl rollout restart deployment/$($r.deploy) -n $r.ns | Out-Null
            kubectl rollout status deployment/$($r.deploy) -n $r.ns --timeout=180s | Out-Null
            Write-Host "  [ok] restarted $($r.ns)/$($r.deploy)" -ForegroundColor Green
        }
    }

    Write-Host "`nCluster wiring verification..." -ForegroundColor Cyan
    $failures = [System.Collections.Generic.List[string]]::new()

    $graphPod = kubectl get pods -n korenet-copilot -l app=mcp-graph --field-selector=status.phase=Running -o jsonpath='{.items[0].metadata.name}' 2>$null
    if ($graphPod) {
        $liveTeam = kubectl exec -n korenet-copilot $graphPod -- sh -c 'printf %s "$TEAMS_TEAM_ID"' 2>$null
        $liveChan = kubectl exec -n korenet-copilot $graphPod -- sh -c 'printf %s "$TEAMS_CHANNEL_ID"' 2>$null
        if ($liveTeam -ne $expectedTeamId) {
            $failures.Add("mcp-graph TEAMS_TEAM_ID=$liveTeam expected $expectedTeamId")
        } else {
            Write-Host "  [ok] mcp-graph TEAMS_TEAM_ID" -ForegroundColor Green
        }
        if ($liveChan -ne $expectedOpsChannel) {
            $failures.Add("mcp-graph TEAMS_CHANNEL_ID=$liveChan expected $expectedOpsChannel")
        } else {
            Write-Host "  [ok] mcp-graph TEAMS_CHANNEL_ID (ops)" -ForegroundColor Green
        }
    } else {
        $failures.Add('mcp-graph pod not found')
    }

    $ebPod = kubectl get pods -n korenet-copilot -l app=mcp-eventbus --field-selector=status.phase=Running -o jsonpath='{.items[0].metadata.name}' 2>$null
    if ($ebPod) {
        $liveTeam = kubectl exec -n korenet-copilot $ebPod -- sh -c 'printf %s "$TEAMS_TEAM_ID"' 2>$null
        if ($liveTeam -ne $expectedTeamId) {
            $failures.Add("mcp-eventbus TEAMS_TEAM_ID=$liveTeam expected $expectedTeamId")
        } else {
            Write-Host "  [ok] mcp-eventbus TEAMS_TEAM_ID" -ForegroundColor Green
        }
        $cmJson = kubectl get configmap teams-eventbus-channels -n korenet-copilot -o json 2>$null
        $topicMap = $null
        if ($cmJson) {
            $cmObj = $cmJson | ConvertFrom-Json
            $topicMap = [string]$cmObj.data.'topic-channel-map.json'
        }
        if (-not $topicMap -or $topicMap -notmatch 'treasury-events') {
            $failures.Add('mcp-eventbus topic map missing treasury-events')
        } else {
            $topicObj = $topicMap | ConvertFrom-Json
            $topicCount = @($topicObj.PSObject.Properties).Count
            Write-Host "  [ok] mcp-eventbus topic map includes treasury-events ($topicCount topics)" -ForegroundColor Green
        }
    } else {
        $failures.Add('mcp-eventbus pod not found')
    }

    $tiPod = kubectl get pods -n korenet -l app.kubernetes.io/name=teams-integration --field-selector=status.phase=Running -o jsonpath='{.items[0].metadata.name}' 2>$null
    if ($tiPod) {
        $opsSecret = kubectl exec -n korenet $tiPod -- sh -c 'printf %s "$Teams__ChannelRouting__OpsChannelId"' 2>$null
        if ($opsSecret -ne $expectedOpsChannel) {
            $failures.Add("teams-integration OpsChannelId=$opsSecret expected $expectedOpsChannel")
        } else {
            Write-Host "  [ok] teams-integration OpsChannelId" -ForegroundColor Green
        }
    } else {
        Write-Host "  [warn] teams-integration pod not found in korenet namespace" -ForegroundColor Yellow
    }

    if ($failures.Count -gt 0) {
        Write-Host "`nCluster verification FAILED:" -ForegroundColor Red
        $failures | ForEach-Object { Write-Host "  - $_" -ForegroundColor DarkYellow }
        exit 1
    }
}

Write-Host "`nEventBus + Graph + Teams channel wiring is complete." -ForegroundColor Green
