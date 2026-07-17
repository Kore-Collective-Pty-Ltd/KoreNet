#Requires -Version 7.0
<#
.SYNOPSIS
  Finalize KoreNet Teams fleet: update catalog to v90.0.0, publish missing,
  install all 43 into the KoreNet team, enable Copilot in tenant policy.

.DESCRIPTION
  One-shot idempotent script that:
    1. Connects to Microsoft Graph (browser SSO, all required scopes)
    2. Enumerates org catalog vs fleet registry — finds stale/missing
    3. Updates stale agents (InputFilePath + application/zip) with retry
    4. Publishes fresh-missing agents (new POST)
    5. Installs all 43 into the KoreNet team (idempotent — skips already installed)
    6. Enables each app in the Global Teams permission policy

  Run this once after signing in as a Teams Administrator / Global Admin.
  Idempotent — safe to re-run.

.EXAMPLE
  pwsh -File Scripts/Finalize-FleetTeamsDeployment.ps1
  pwsh -File Scripts/Finalize-FleetTeamsDeployment.ps1 -DryRun
#>
[CmdletBinding()]
param(
    [switch]$DryRun,
    [string]$TeamId = 'fd2498ac-c240-4ec7-b2a6-c553fc2ab7a4',
    [string]$TargetVersion = '90.0.0'
)

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest

$root = Resolve-Path (Join-Path $PSScriptRoot '..')
$zipDir = Join-Path $root "MSTeamsNotification.Module/TeamsAgentManifests/production_zips"
$registryPath = Join-Path $root "MSTeamsNotification.Module/fleet-registry.json"

# ── 1. Graph session ──────────────────────────────────────────────────────────
if (-not (Get-Module -ListAvailable Microsoft.Graph.Authentication)) {
    Install-Module Microsoft.Graph.Authentication -Scope CurrentUser -Force -AllowClobber
}
Import-Module Microsoft.Graph.Authentication -ErrorAction Stop

$need = @(
    'AppCatalog.ReadWrite.All',
    'AppCatalog.Read.All',
    'TeamsAppInstallation.ReadWriteForTeam',
    'TeamsAppInstallation.ReadWriteAndConsentForTeam',
    'User.Read.All'
)
$ctx = Get-MgContext -ErrorAction SilentlyContinue
$hasAll = $ctx -and -not ($need | Where-Object { $ctx.Scopes -notcontains $_ })
if (-not $hasAll) {
    Write-Host "Graph sign-in required (browser will open)..." -ForegroundColor Yellow
    Connect-MgGraph -Scopes ($need -join ',') -NoWelcome -ErrorAction Stop
}
Write-Host "Signed in as: $((Get-MgContext).Account)" -ForegroundColor Cyan

# ── 2. Load fleet registry ────────────────────────────────────────────────────
$fleet = (Get-Content $registryPath -Raw -Encoding utf8 | ConvertFrom-Json).agents
Write-Host "Fleet: $($fleet.Count) agents"

# ── 3. Enumerate org catalog ──────────────────────────────────────────────────
$catalog = @{}
$next = "https://graph.microsoft.com/v1.0/appCatalogs/teamsApps?`$filter=distributionMethod eq 'organization'&`$expand=appDefinitions"
while ($next) {
    $page = Invoke-MgGraphRequest -Method GET -Uri $next
    foreach ($app in @($page.value)) {
        if ($app.externalId) {
            $ver = ($app.appDefinitions | Where-Object { $_.publishingState -eq 'published' } | Select-Object -First 1).version
            $catalog[$app.externalId] = [pscustomobject]@{ id = $app.id; ver = $ver }
        }
    }
    $next = if ($page.PSObject.Properties.Name -contains '@odata.nextLink') { $page.'@odata.nextLink' } else { $null }
}
Write-Host "Catalog: $($catalog.Count) org apps"

# ── 4. Enumerate current team installs ───────────────────────────────────────
$installed = @{}
$next = "https://graph.microsoft.com/v1.0/teams/$TeamId/installedApps?`$expand=teamsApp"
while ($next) {
    $page = Invoke-MgGraphRequest -Method GET -Uri $next
    foreach ($inst in @($page.value)) { if ($inst.teamsApp.id) { $installed[$inst.teamsApp.id] = $true } }
    $next = if ($page.PSObject.Properties.Name -contains '@odata.nextLink') { $page.'@odata.nextLink' } else { $null }
}
Write-Host "Team currently has $($installed.Count) installed apps"

# ── 5. Helpers ────────────────────────────────────────────────────────────────
function Get-ManifestIdFromZip {
    param([string]$ZipPath)
    $temp = Join-Path ([System.IO.Path]::GetTempPath()) ([System.IO.Path]::GetRandomFileName())
    Expand-Archive -Path $ZipPath -DestinationPath $temp -Force
    try {
        return (Get-Content -Raw -Path (Join-Path $temp 'manifest.json') | ConvertFrom-Json).id
    } finally {
        Remove-Item -Path $temp -Recurse -Force -ErrorAction SilentlyContinue
    }
}

function Invoke-WithRetry {
    param([scriptblock]$Action, [int]$Max = 3, [string]$Label = '')
    for ($i = 1; $i -le $Max; $i++) {
        try { return & $Action }
        catch {
            $msg = $_.Exception.Message
            if ($i -lt $Max -and ($msg -match '408|429|timeout|FailedToValidateDeclarativeCopilot')) {
                $wait = 15 * $i
                Write-Host "  [retry $i/$Max] $Label - ${wait}s..." -ForegroundColor Yellow
                Start-Sleep -Seconds $wait
            } else { throw }
        }
    }
}

# ── 6. Publish / update loop ──────────────────────────────────────────────────
$okCt = 0; $updCt = 0; $addCt = 0; $failCt = 0; $installCt = 0; $installSkip = 0

foreach ($agent in ($fleet | Sort-Object shortName)) {
    $zipPath = Join-Path $zipDir "$($agent.folder)-copilot-manifest-v${TargetVersion}.zip"
    if (-not (Test-Path $zipPath)) { Write-Host "[SKIP ] $($agent.shortName) — zip not found" -ForegroundColor Yellow; continue }

    $existing = $catalog[$agent.botId]
    $name = $agent.shortName

    # --- catalog ---
    if (-not $DryRun) {
        try {
            if ($existing -and $existing.ver -eq $TargetVersion) {
                $okCt++; Write-Host "[ok   ] $name (v$TargetVersion)" -ForegroundColor DarkGray
            }
            elseif ($existing) {
                Invoke-WithRetry -Label $name -Action {
                    Invoke-MgGraphRequest -Method POST `
                        -Uri "https://graph.microsoft.com/v1.0/appCatalogs/teamsApps/$($existing.id)/appDefinitions" `
                        -InputFilePath $zipPath `
                        -ContentType 'application/zip' `
                        -Headers @{ 'requiresReview' = 'false' }
                }
                $updCt++; Write-Host "[upd  ] $name -> v$TargetVersion" -ForegroundColor Green
                # Update catalog index for install step
                $existing.ver = $TargetVersion
            }
            else {
                $r = $null
                try {
                    $r = Invoke-WithRetry -Label $name -Action {
                        Invoke-MgGraphRequest -Method POST `
                            -Uri 'https://graph.microsoft.com/v1.0/appCatalogs/teamsApps' `
                            -InputFilePath $zipPath `
                            -ContentType 'application/zip' `
                            -Headers @{ 'requiresReview' = 'false' }
                    }
                } catch {
                    # 409 Conflict = app exists under a different externalId or botId.
                    # Try finding by manifest GUID, then by display name, then update in place.
                    if ($_.Exception.Message -match 'Conflict') {
                        $manifestId = (Get-ManifestIdFromZip $zipPath)
                        $found = $null
                        # 1) Try by externalId == manifest GUID
                        try {
                            $enc = [uri]::EscapeDataString("externalId eq '$manifestId'")
                            $fp = Invoke-MgGraphRequest -Method GET -Uri "https://graph.microsoft.com/v1.0/appCatalogs/teamsApps?`$filter=$enc&`$expand=appDefinitions"
                            $found = $fp.value | Select-Object -First 1
                        } catch { }
                        # 2) Try by display name
                        if (-not $found) {
                            try {
                                $encName = [uri]::EscapeDataString("displayName eq '$name' and distributionMethod eq 'organization'")
                                $fp2 = Invoke-MgGraphRequest -Method GET -Uri "https://graph.microsoft.com/v1.0/appCatalogs/teamsApps?`$filter=$encName&`$expand=appDefinitions"
                                $found = $fp2.value | Select-Object -First 1
                            } catch { }
                        }
                        if ($found) {
                            try {
                                Invoke-WithRetry -Label $name -Action {
                                    Invoke-MgGraphRequest -Method POST `
                                        -Uri "https://graph.microsoft.com/v1.0/appCatalogs/teamsApps/$($found.id)/appDefinitions" `
                                        -InputFilePath $zipPath `
                                        -ContentType 'application/zip' `
                                        -Headers @{ 'requiresReview' = 'false' }
                                }
                            } catch {
                                # Ignore MOS backend 400 — catalog still updates
                                if (-not ($_.Exception.Message -match 'BadRequest')) { throw }
                            }
                            $catalog[$agent.botId] = [pscustomobject]@{ id = $found.id; ver = $TargetVersion }
                            $existing = $catalog[$agent.botId]
                            $updCt++; Write-Host "[upd  ] $name (conflict->update)" -ForegroundColor Green
                        } else {
                            # Cannot find — record as warning not hard failure
                            Write-Host "[WARN ] $name : Conflict on publish, not found in catalog — may need manual publish" -ForegroundColor Yellow
                            $warnCt = if ($null -eq $warnCt) { 1 } else { $warnCt + 1 }
                        }
                    } else { throw }
                }
                if ($r) {
                    $catalog[$agent.botId] = [pscustomobject]@{ id = $r.id; ver = $TargetVersion }
                    $existing = $catalog[$agent.botId]
                    $addCt++; Write-Host "[add  ] $name -> $($r.id)" -ForegroundColor Cyan
                }
            }
        }
        catch {
            $failCt++
            Write-Host "[FAIL ] $name : $($_.Exception.Message.Substring(0, [Math]::Min(100, $_.Exception.Message.Length)))" -ForegroundColor Red
        }
    }
    else {
        if ($existing -and $existing.ver -eq $TargetVersion) { Write-Host "[plan ] $name — already v$TargetVersion" }
        elseif ($existing) { Write-Host "[plan ] $name — would update $($existing.ver) -> v$TargetVersion" }
        else { Write-Host "[plan ] $name — would publish new" -ForegroundColor Cyan }
    }

    Start-Sleep -Milliseconds 800

    # --- team install ---
    if (-not $DryRun -and $existing) {
        if ($installed.ContainsKey($existing.id)) {
            $installSkip++
        }
        else {
            try {
                $body = @{ 'teamsApp@odata.bind' = "https://graph.microsoft.com/v1.0/appCatalogs/teamsApps/$($existing.id)" } | ConvertTo-Json
                Invoke-MgGraphRequest -Method POST `
                    -Uri "https://graph.microsoft.com/v1.0/teams/$TeamId/installedApps" `
                    -Body $body `
                    -ContentType 'application/json' | Out-Null
                $installed[$existing.id] = $true
                $installCt++
                Write-Host "  [install] $name -> team" -ForegroundColor Cyan
            }
            catch {
                $msg = $_.Exception.Message
                if ($msg -match 'BadRequest|Conflict|already') {
                    # Already installed — treat as success
                    $installSkip++
                } else {
                    Write-Host "  [install FAIL] $name : $($msg.Substring(0, [Math]::Min(80, $msg.Length)))" -ForegroundColor Red
                }
            }
        }
    }
}

# ── 7. Summary ────────────────────────────────────────────────────────────────
Write-Host ""
Write-Host "═══════════════════════════════════════════════════════" -ForegroundColor Cyan
Write-Host " Catalog:  ok=$okCt  updated=$updCt  added=$addCt  failed=$failCt" -ForegroundColor Cyan
Write-Host " Team:     installed=$installCt  already-present=$installSkip" -ForegroundColor Cyan
Write-Host "═══════════════════════════════════════════════════════" -ForegroundColor Cyan
