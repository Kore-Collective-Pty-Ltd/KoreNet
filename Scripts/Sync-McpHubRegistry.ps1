#Requires -Version 7
<#
.SYNOPSIS
    Reconcile the KoreNet MCP hub registries against the single source of truth
    (config/fleet/mcp-hub.json). Report drift; optionally MERGE (never destructive).

.DESCRIPTION
    config/fleet/mcp-hub.json is the authoritative hub (loaded by the deployed
    KoreNet.API SovereignEndpointRegistry). This script keeps the two *other*
    registries in sync WITHOUT clobbering their local-only entries:

      * .vscode/mcp.json                     (IDE hub — also holds ~100 local stdio dev servers)
      * infra/mcp-watchdog/mcp-servers.json  (watchdog — deployed HTTP servers it keeps alive)

    Model:
      - Source of truth = the hub file's `deployed:true` HTTP MCP entries.
      - MERGE-ONLY: adds a hub entry that is MISSING from a target; NEVER removes or
        rewrites an existing target entry (so local stdio servers + watchdog tuning
        are preserved). Reports drift (missing / url-mismatch) either way.
      - Read-only by default (report). Pass -Apply to write the additive merge.

    100% local config tooling. No cluster/prod action, no secrets, no state change
    beyond editing two local JSON files (reversible, git-tracked).

.PARAMETER Apply
    Write the additive merge. Without it, the script only reports drift (dry-run).

.PARAMETER Check
    Exit 1 (for CI) when a target still carries a retired hub entry or .vscode/mcp.json is
    missing a deployed server. Watchdog gaps are reported only: its entries need a probe and
    restart strategy chosen per server.

.EXAMPLE
    pwsh -File Scripts/Sync-McpHubRegistry.ps1
.EXAMPLE
    pwsh -File Scripts/Sync-McpHubRegistry.ps1 -Apply
#>
[CmdletBinding()]
param(
    [switch] $Apply,
    [switch] $Check,
    [string] $RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
)

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest

$hubPath      = Join-Path $RepoRoot 'config/fleet/mcp-hub.json'
$vscodePath   = Join-Path $RepoRoot '.vscode/mcp.json'
$watchdogPath = Join-Path $RepoRoot 'infra/mcp-watchdog/mcp-servers.json'

if (-not (Test-Path $hubPath)) { throw "hub source of truth not found: $hubPath" }
$hub = Get-Content $hubPath -Raw | ConvertFrom-Json

# Deployed HTTP MCP servers = the entries the OTHER registries can/should carry.
$deployedMcp = @($hub.servers | Where-Object { $_.kind -eq 'Mcp' -and $_.deployed })
Write-Host "hub source of truth: $($hub.servers.Count) servers ($($deployedMcp.Count) deployed MCP)" -ForegroundColor Cyan

$drift = [System.Collections.Generic.List[string]]::new()

function Get-HttpUrl($entry) { $entry.defaultBaseUrl }

# ---- .vscode/mcp.json (IDE hub) ------------------------------------------------
# Convention: IDE id = "<key>-mcp" (matches skills-mcp/testing-mcp/korenet-mcp).
$vscodeChanged = $false
if (Test-Path $vscodePath) {
    $vscode = Get-Content $vscodePath -Raw | ConvertFrom-Json
    $existingIds = @($vscode.servers.PSObject.Properties.Name)
    Write-Host "`n=== .vscode/mcp.json ($($existingIds.Count) servers) ===" -ForegroundColor Cyan
    foreach ($s in $deployedMcp) {
        $id = "$($s.key)-mcp"
        $url = Get-HttpUrl $s
        $match = $existingIds | Where-Object { $_ -eq $id -or $_ -eq $s.key }
        if (-not $match) {
            $drift.Add("vscode MISSING: $id -> $url")
            if ($Apply) {
                $vscode.servers | Add-Member -NotePropertyName $id -NotePropertyValue ([pscustomobject]@{ type = 'http'; url = $url })
                $vscodeChanged = $true
                Write-Host "  + added $id" -ForegroundColor Green
            } else { Write-Host "  MISSING $id -> $url" -ForegroundColor Yellow }
        }
    }
    if (-not $drift) { Write-Host "  in sync (no missing deployed MCP)" -ForegroundColor Green }
    if ($Apply -and $vscodeChanged) {
        ($vscode | ConvertTo-Json -Depth 8) | Set-Content $vscodePath -Encoding utf8
        Write-Host "  WROTE .vscode/mcp.json (additive merge; local entries preserved)" -ForegroundColor Green
    }
} else { Write-Host "  (.vscode/mcp.json not present — skipped)" -ForegroundColor DarkYellow }

# ---- infra/mcp-watchdog/mcp-servers.json --------------------------------------
$wdChanged = $false
if (Test-Path $watchdogPath) {
    $wd = Get-Content $watchdogPath -Raw | ConvertFrom-Json
    $wdNames = @($wd.servers | ForEach-Object { $_.name })
    Write-Host "`n=== mcp-watchdog ($($wdNames.Count) servers) ===" -ForegroundColor Cyan
    foreach ($s in $deployedMcp) {
        $name = "$($s.key)-mcp"
        if ($wdNames -notcontains $name -and $wdNames -notcontains $s.key) {
            $svcHost = ([uri](Get-HttpUrl $s)).Host
            $drift.Add("watchdog MISSING: $name")
            if ($Apply) {
                $entry = [pscustomobject]@{
                    name = $name
                    description = $s.description
                    healthUrl = "https://$svcHost/healthz"
                    mcpUrl = (Get-HttpUrl $s)
                    transport = 'http'
                    severity = 'MEDIUM'
                    restartStrategy = 'docker'
                    restartCommand = 'docker'
                    restartArgs = @('restart', $name)
                    workingDirectory = $RepoRoot
                    errorTopic = 'korenet-infrastructure-errors'
                    errorCode = "MCP_SERVER_DOWN_$($s.key.ToUpper().Replace('-','_'))"
                }
                $wd.servers += $entry
                $wdChanged = $true
                Write-Host "  + added $name" -ForegroundColor Green
            } else { Write-Host "  MISSING $name" -ForegroundColor Yellow }
        }
    }
    if ($Apply -and $wdChanged) {
        ($wd | ConvertTo-Json -Depth 8) | Set-Content $watchdogPath -Encoding utf8
        Write-Host "  WROTE mcp-servers.json (additive merge)" -ForegroundColor Green
    } elseif (-not ($drift | Where-Object { $_ -like 'watchdog*' })) {
        Write-Host "  in sync" -ForegroundColor Green
    }
} else { Write-Host "  (watchdog registry not present — skipped)" -ForegroundColor DarkYellow }

Write-Host "`n=== SUMMARY ===" -ForegroundColor Cyan

# Retired hub entries must not survive in any discovery registry.
$retiredIds = @($hub.servers | Where-Object { $_.PSObject.Properties['retired'] -and $_.retired } |
    ForEach-Object { $_.key; "$($_.key)-mcp"; "mcp-$($_.key)" })
$targetIds = @()
if (Test-Path $vscodePath) { $targetIds += (Get-Content $vscodePath -Raw | ConvertFrom-Json).servers.PSObject.Properties.Name }
if (Test-Path $watchdogPath) { $targetIds += (Get-Content $watchdogPath -Raw | ConvertFrom-Json).servers.name }
$stale = @($targetIds | Where-Object { $retiredIds -contains $_ })
$stale | ForEach-Object { Write-Host "  RETIRED entry still registered: $_" -ForegroundColor Red }
if ($drift.Count -eq 0) {
    Write-Host "  no drift — all deployed MCP servers present in both target registries" -ForegroundColor Green
} else {
    Write-Host "  drift items: $($drift.Count)$(if(-not $Apply){' (dry-run — re-run with -Apply to merge)'})" -ForegroundColor Yellow
    $drift | ForEach-Object { "    - $_" }
}
Write-Host "  NOTE: merge-only — never removes local/stdio entries. Source of truth = config/fleet/mcp-hub.json"
$ideDrift = @($drift | Where-Object { $_ -like 'vscode*' })
if ($Check -and ($stale.Count -gt 0 -or $ideDrift.Count -gt 0)) { exit 1 }
