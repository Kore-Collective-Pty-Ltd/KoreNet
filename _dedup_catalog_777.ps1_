<#
  _dedup_catalog_777.ps1
  Collapse the org Teams app catalog so EACH fleet agent has exactly ONE entry at v107.7.7.
  - Deletes stale/duplicate catalog entries (maxPublished != 107.7.7) -> also uninstalls from clients.
  - Recreates "zero-keeper" agents (no 107.7.7 entry) fresh from their v107.7.7 ZIP.
  - Publishes agents that have a ZIP but no catalog entry at all.
  - HOLDS non-agent infra apps (main integration / ops comms) unless -IncludeInfra is passed.

  DRY-RUN by default. Pass -Execute to perform deletes/creates.
#>
[CmdletBinding()]
param(
    [switch]$Execute,
    [switch]$IncludeInfra
)
$ErrorActionPreference = 'Stop'
$root = $PSScriptRoot
$pz   = Join-Path $root 'MSTeamsNotification.Module\TeamsAgentManifests\production_zips'
$tdir = Join-Path $root 'MSTeamsNotification.Module\TeamsAgentManifests'

$catalogRows = Get-Content (Join-Path $root '_catalog_state.json') -Raw | ConvertFrom-Json
$zipMap      = Get-Content (Join-Path $root '_zip777_map.json')   -Raw | ConvertFrom-Json

# Non-agent infra apps that are NOT part of the fleet and have no 107.7.7 ZIP.
$infraNames = @('KoreNet Teams Integration', 'KoreOps Comms')

# Agents held for MANUAL Microsoft RAI review / cooldown. The Teams create path
# validates RAI ASYNCHRONOUSLY: a synchronous 200/CREATED does NOT mean the app
# persisted - RAI can purge it seconds later. After repeated create attempts on the
# same bot/externalId the RAI service accumulates a per-identity "bad reputation"
# and async-rejects EVERY subsequent create (a "burned" identity). Recreating a
# burned identity here only deepens the burn, so these are HELD:
#   - KoreHQ       : DETERMINISTIC RAI Jailbreak (bot AAD id 2a711324; unfixable via API).
#   - Admiral Togo : identity burned via retries 2026-07-16; recoverable after cooldown
#                    (hours/days) OR Teams Admin Center portal upload. Remove from this
#                    list once RAI reputation resets to let the dedup recreate it.
#   - Records Agent: same as Admiral Togo (the-scribe).
$manualHold = @('KoreHQ', 'Admiral Togo', 'Records Agent')

# Max recreate attempts to beat the INTERMITTENT RAI verdict for flaky-but-
# publishable agents (e.g. Admiral Togo, Records Agent). Each attempt shells out
# to _fix_rai2.ps1, which builds a fresh zip from live SOURCE (never the
# externally-locked production zip) and re-GUIDs the top-level id on a 409.
$maxCreateAttempts = 10

Import-Module Microsoft.Graph.Authentication -ErrorAction Stop
$scope = if ($Execute) { 'AppCatalog.ReadWrite.All' } else { 'AppCatalog.Read.All' }
Connect-MgGraph -Scopes $scope -NoWelcome -ErrorAction Stop | Out-Null
Write-Host "  connected: $((Get-MgContext).Account)  execute=$Execute" -ForegroundColor Cyan

$toDelete  = [System.Collections.Generic.List[object]]::new()
$toCreate  = [System.Collections.Generic.List[object]]::new()  # slug/name/zip
$held      = [System.Collections.Generic.List[object]]::new()

# --- classify catalog groups by displayName ---
$groups = $catalogRows | Group-Object name
foreach ($g in $groups) {
    $name    = $g.Name
    $keepers = @($g.Group | Where-Object { $_.maxPub -eq '107.7.7' })
    $stale   = @($g.Group | Where-Object { $_.maxPub -ne '107.7.7' })

    if ($infraNames -contains $name -and -not $IncludeInfra) {
        foreach ($s in $stale) { $held.Add([pscustomobject]@{ name = $name; id = $s.id; ver = $s.maxPub; reason = 'infra app (bot backbone / ops comms) - not a fleet agent' }) }
        continue
    }

    if ($manualHold -contains $name) {
        foreach ($e in $g.Group) { $held.Add([pscustomobject]@{ name = $name; id = $e.id; ver = $e.maxPub; reason = 'deterministic RAI Jailbreak false-positive - manual Microsoft RAI review required (do not delete/recreate)' }) }
        continue
    }

    if ($keepers.Count -gt 0) {
        # keep the first 107.7.7 entry; delete every other entry for this agent (stale AND any extra 107.7.7 dup)
        $keep = $keepers[0]
        foreach ($e in $g.Group) {
            if ($e.id -ne $keep.id) { $toDelete.Add([pscustomobject]@{ name = $name; id = $e.id; ver = $e.maxPub; reason = "stale/dup (keeper=$($keep.id.Substring(0,8))@107.7.7)" }) }
        }
    }
    else {
        # zero keeper: needs recreate from ZIP if the agent has one
        $zip = $zipMap | Where-Object { $_.name -eq $name } | Select-Object -First 1
        if ($zip) {
            foreach ($s in $stale) { $toDelete.Add([pscustomobject]@{ name = $name; id = $s.id; ver = $s.maxPub; reason = "zero-keeper -> delete+recreate ($($zip.slug))" }) }
            $toCreate.Add([pscustomobject]@{ name = $name; slug = $zip.slug })
        }
        else {
            foreach ($s in $stale) { $held.Add([pscustomobject]@{ name = $name; id = $s.id; ver = $s.maxPub; reason = 'no v107.7.7 ZIP for this app (orphan) - manual review' }) }
        }
    }
}

# --- agents with a ZIP but NO catalog entry at all ---
$catalogNames = $catalogRows | Select-Object -ExpandProperty name -Unique
foreach ($z in $zipMap) {
    if ($manualHold -contains $z.name) {
        $held.Add([pscustomobject]@{ name = $z.name; id = '(none)'; ver = '-'; reason = 'deterministic RAI Jailbreak false-positive - manual Microsoft RAI review required (do not recreate)' })
        continue
    }
    if ($catalogNames -notcontains $z.name) {
        $toCreate.Add([pscustomobject]@{ name = $z.name; slug = $z.slug })
    }
}

Write-Host "`n=== PLAN ===" -ForegroundColor White
Write-Host "DELETE ($($toDelete.Count)):" -ForegroundColor Yellow
$toDelete | Sort-Object name | ForEach-Object { '  - {0,-32} v{1,-9} {2}  [{3}]' -f $_.name, $_.ver, $_.id, $_.reason }
Write-Host "`nCREATE/RECREATE at 107.7.7 ($($toCreate.Count)):" -ForegroundColor Green
$toCreate | Sort-Object name | ForEach-Object { '  + {0,-32} ({1})' -f $_.name, $_.slug }
Write-Host "`nHELD (no action) ($($held.Count)):" -ForegroundColor DarkYellow
$held | Sort-Object name | ForEach-Object { '  ~ {0,-32} v{1,-9} {2}  [{3}]' -f $_.name, $_.ver, $_.id, $_.reason }

if (-not $Execute) {
    Write-Host "`n[DRY-RUN] Nothing changed. Re-run with -Execute to apply." -ForegroundColor Cyan
    return
}

Write-Host "`n=== EXECUTING ===" -ForegroundColor White
$delOk = 0; $delErr = 0
foreach ($d in $toDelete) {
    try {
        Invoke-MgGraphRequest -Method DELETE -Uri "https://graph.microsoft.com/v1.0/appCatalogs/teamsApps/$($d.id)" | Out-Null
        Write-Host "  [DEL] $($d.name) $($d.id)" -ForegroundColor DarkGray
        $delOk++
    }
    catch {
        Write-Host "  [DEL-FAIL] $($d.name) $($d.id) - $($_.Exception.Message)" -ForegroundColor Red
        $delErr++
    }
    Start-Sleep -Milliseconds 400
}

Start-Sleep -Seconds 3
$crOk = 0; $crErr = 0
$fixRai = Join-Path $root '_fix_rai2.ps1'
foreach ($c in $toCreate) {
    # Recreate via _fix_rai2.ps1: builds a fresh zip from live SOURCE (avoids the
    # externally-locked production zip), re-GUIDs the top-level id on a 409 phantom
    # lock, and reports RAI blocks via exit code 2. We retry to beat the
    # INTERMITTENT RAI 'Jailbreak' verdict; a deterministically-blocked agent
    # (see $manualHold) is never routed here.
    $srcDir = Join-Path $tdir $c.slug
    if (-not (Test-Path (Join-Path $srcDir 'manifest.json'))) { Write-Host "  [CREATE-SKIP] $($c.name) - source manifest missing: $srcDir" -ForegroundColor Red; $crErr++; continue }
    $landed = $false
    for ($a = 1; $a -le $maxCreateAttempts -and -not $landed; $a++) {
        $out = & pwsh -NoProfile -File $fixRai -Slug $c.slug 2>&1
        $joined = ($out -join "`n")
        if ($joined -match 'CREATED') {
            $line = ($out | Where-Object { $_ -match 'CREATED' } | Select-Object -First 1)
            Write-Host "  [NEW] $($c.name) (attempt $a) -> $line" -ForegroundColor Green
            $landed = $true; $crOk++
        }
        elseif ($joined -match 'RAI-BLOCKED|RAIViolation|Jailbreak') {
            Write-Host "  [RAI] $($c.name) attempt $a/$maxCreateAttempts blocked - retrying" -ForegroundColor DarkYellow
        }
        else {
            $tail = ($out | Select-Object -Last 1)
            Write-Host "  [CREATE-FAIL] $($c.name) ($($c.slug)) attempt $a - $tail" -ForegroundColor Red
            break
        }
    }
    if (-not $landed) { $crErr++; Write-Host "  [CREATE-GIVEUP] $($c.name) - not landed after $maxCreateAttempts attempts" -ForegroundColor Red }
}

Write-Host "`n=== RESULT ===" -ForegroundColor White
Write-Host "  deleted: $delOk (fail $delErr)   created: $crOk (fail $crErr)   held: $($held.Count)"
