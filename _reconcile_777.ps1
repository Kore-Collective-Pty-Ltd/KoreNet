<#
  _reconcile_777.ps1
  Ensure each fleet agent (from _zip777_map.json) has an org catalog entry at v107.7.7.
  Handles the 409 "App with same id already exists" case by parsing the conflicting AppId
  from the error and UPDATING that app's definition (falling back to delete+recreate on a
  store "Workload Unknown" rejection). DRY-RUN by default; -Execute performs changes.
#>
[CmdletBinding()]
param(
    [switch]$Execute,
    [string[]]$Only  # optional: limit to these slugs
)
$ErrorActionPreference = 'Stop'
$root = $PSScriptRoot
$pz   = Join-Path $root 'MSTeamsNotification.Module\TeamsAgentManifests\production_zips'
$zipMap = Get-Content (Join-Path $root '_zip777_map.json') -Raw | ConvertFrom-Json
if ($Only) { $zipMap = $zipMap | Where-Object { $Only -contains $_.slug } }

Import-Module Microsoft.Graph.Authentication -ErrorAction Stop
$scope = if ($Execute) { 'AppCatalog.ReadWrite.All' } else { 'AppCatalog.Read.All' }
Connect-MgGraph -Scopes $scope -NoWelcome -ErrorAction Stop | Out-Null
Write-Host ("  connected: {0}  execute={1}  agents={2}" -f (Get-MgContext).Account, $Execute, @($zipMap).Count) -ForegroundColor Cyan

function Get-Err($e) {
    if ($e.ErrorDetails.Message) {
        try { return ($e.ErrorDetails.Message | ConvertFrom-Json).error.message } catch { return $e.ErrorDetails.Message }
    }
    return $e.Exception.Message
}
function Get-OrgEntries($ext, $name) {
    $out = @()
    try {
        $f = [uri]::EscapeDataString("externalId eq '$ext'")
        $r = Invoke-MgGraphRequest -Method GET -Uri "https://graph.microsoft.com/v1.0/appCatalogs/teamsApps?`$filter=$f&`$expand=appDefinitions"
        $out += @($r.value)
    } catch {}
    # also scan org catalog by displayName to catch entries with legacy externalIds
    $next = "https://graph.microsoft.com/v1.0/appCatalogs/teamsApps?`$filter=distributionMethod eq 'organization'&`$expand=appDefinitions"
    while ($next) {
        $p = Invoke-MgGraphRequest -Method GET -Uri $next
        foreach ($a in @($p.value)) { if ($a.displayName -eq $name -and $out.id -notcontains $a.id) { $out += $a } }
        $next = $p.'@odata.nextLink'
    }
    return $out
}
function Test-Has777($app) { [bool](@($app.appDefinitions) | Where-Object { $_.version -eq '107.7.7' }) }

$results = [System.Collections.Generic.List[object]]::new()
foreach ($z in $zipMap) {
    $zip = Join-Path $pz "$($z.slug)-copilot-manifest-v107.7.7.zip"
    if (-not (Test-Path $zip)) { $results.Add([pscustomobject]@{ agent = $z.slug; action = 'ZIP-MISSING'; ok = $false }); continue }

    $entries = @(Get-OrgEntries -ext $z.ext -name $z.name)
    $keeper  = $entries | Where-Object { Test-Has777 $_ } | Select-Object -First 1

    if ($keeper) {
        $extra = @($entries | Where-Object { $_.id -ne $keeper.id })
        $act = "KEEP $($keeper.id.Substring(0,8))@107.7.7"
        if ($extra.Count) { $act += "  +delete $($extra.Count) dup" }
        if ($Execute -and $extra.Count) { foreach ($e in $extra) { try { Invoke-MgGraphRequest -Method DELETE -Uri "https://graph.microsoft.com/v1.0/appCatalogs/teamsApps/$($e.id)" | Out-Null } catch {} } }
        $results.Add([pscustomobject]@{ agent = $z.slug; action = $act; ok = $true }); continue
    }

    if (-not $Execute) { $results.Add([pscustomobject]@{ agent = $z.slug; action = "WOULD create/update -> 107.7.7 (existing org entries: $($entries.Count))"; ok = $true }); continue }

    # No 107.7.7 keeper: create; on 409 update the conflicting AppId; on workload-unknown delete+recreate
    $done = $false
    try {
        $app = Invoke-MgGraphRequest -Method POST -Uri 'https://graph.microsoft.com/v1.0/appCatalogs/teamsApps' -InputFilePath $zip -ContentType 'application/zip'
        $results.Add([pscustomobject]@{ agent = $z.slug; action = "CREATED id=$($app.id)"; ok = $true }); $done = $true
    } catch {
        $detail = Get-Err $_
        $appId = $null
        if ($detail -match "AppId:\s*'([0-9a-fA-F-]{36})'") { $appId = $Matches[1] }
        if (-not $appId -and $entries.Count) { $appId = $entries[0].id }
        if (-not $appId) { $results.Add([pscustomobject]@{ agent = $z.slug; action = "CREATE-FAIL (no appId): $detail"; ok = $false }); continue }
        # try update
        try {
            Invoke-MgGraphRequest -Method POST -Uri "https://graph.microsoft.com/v1.0/appCatalogs/teamsApps/$appId/appDefinitions" -InputFilePath $zip -ContentType 'application/zip' | Out-Null
            $results.Add([pscustomobject]@{ agent = $z.slug; action = "UPDATED id=$appId -> 107.7.7"; ok = $true }); $done = $true
        } catch {
            $ud = Get-Err $_
            if ($ud -match '(?i)ManifestVersionAlreadyExists|manifest version exists') {
                $results.Add([pscustomobject]@{ agent = $z.slug; action = "ALREADY 107.7.7 id=$appId"; ok = $true }); $done = $true
            }
            elseif ($ud -match '(?i)Workload Unknown|UploadTenantAppPackageRequest|Update TenantAppDefinition failed') {
                try {
                    Invoke-MgGraphRequest -Method DELETE -Uri "https://graph.microsoft.com/v1.0/appCatalogs/teamsApps/$appId" | Out-Null
                    Start-Sleep -Seconds 4
                    $app = Invoke-MgGraphRequest -Method POST -Uri 'https://graph.microsoft.com/v1.0/appCatalogs/teamsApps' -InputFilePath $zip -ContentType 'application/zip'
                    $results.Add([pscustomobject]@{ agent = $z.slug; action = "DELETED+RECREATED id=$($app.id)"; ok = $true }); $done = $true
                } catch { $results.Add([pscustomobject]@{ agent = $z.slug; action = "DELETE+RECREATE-FAIL: $(Get-Err $_)"; ok = $false }) }
            }
            else { $results.Add([pscustomobject]@{ agent = $z.slug; action = "UPDATE-FAIL: $ud"; ok = $false }) }
        }
    }
    if ($Execute) { Start-Sleep -Milliseconds 500 }
}

Write-Host "`n=== RECONCILE RESULTS ===" -ForegroundColor White
$results | Sort-Object agent | ForEach-Object { $c = if ($_.ok) { 'Green' } else { 'Red' }; Write-Host ("  {0,-28} {1}" -f $_.agent, $_.action) -ForegroundColor $c }
$okc = @($results | Where-Object ok).Count
$bad = @($results | Where-Object { -not $_.ok })
Write-Host "`n  ok=$okc / $($results.Count)   failed=$($bad.Count)" -ForegroundColor White
if ($bad) { $bad | ForEach-Object { Write-Host "   FAIL $($_.agent): $($_.action)" -ForegroundColor Red } }
