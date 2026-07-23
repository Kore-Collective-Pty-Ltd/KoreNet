#requires -Modules Microsoft.Graph.Authentication
<#
    Publishes / updates all 52 KoreNet fleet agent app packages (v111.1.1) to the
    organization Teams App Catalog via Microsoft Graph.

    Decisions (autonomous, user away):
      * Update existing catalog app matching canonical externalId (manifest.id).
      * Create app if no catalog match exists.
      * Duplicates: update only the canonical match; leave duplicates untouched.
      * Catalog publish only (no org-wide install here).

    Safe to re-run (idempotent-ish): updates push a new appDefinition version.
#>
[CmdletBinding()]
param(
    [string]$ZipDir   = 'MSTeamsNotification.Module/TeamsAgentManifests/production_zips',
    [string]$Version  = '111.1.1',
    [string]$Tenant   = 'c44685be-fd01-4433-a3b6-c46d3e11b82c',
    [switch]$WhatIfPublish
)

$ErrorActionPreference = 'Stop'
Import-Module Microsoft.Graph.Authentication
Add-Type -AssemblyName System.IO.Compression.FileSystem

function Get-ManifestFromZip {
    param([string]$ZipPath)
    $archive = [System.IO.Compression.ZipFile]::OpenRead($ZipPath)
    try {
        $entry = $archive.Entries | Where-Object { $_.FullName -eq 'manifest.json' }
        if (-not $entry) { throw "manifest.json not found in $ZipPath" }
        $reader = New-Object System.IO.StreamReader($entry.Open())
        try { $json = $reader.ReadToEnd() } finally { $reader.Close() }
    } finally { $archive.Dispose() }
    return ($json | ConvertFrom-Json)
}

# --- connect --------------------------------------------------------------
$scopes = @('AppCatalog.ReadWrite.All','User.Read.All','Group.Read.All','Directory.Read.All')
Connect-MgGraph -TenantId $Tenant -Scopes $scopes -NoWelcome
$ctx = Get-MgContext
if (-not $ctx) { throw 'Not connected to Microsoft Graph.' }
Write-Host "Connected: $($ctx.Account)"

# --- load catalog (paged) -------------------------------------------------
$catalog = @()
$uri = "https://graph.microsoft.com/v1.0/appCatalogs/teamsApps?`$filter=distributionMethod eq 'organization'&`$select=id,displayName,externalId"
do {
    $resp = Invoke-MgGraphRequest -Method GET -Uri $uri -OutputType PSObject
    $catalog += $resp.value
    $uri = $resp.'@odata.nextLink'
} while ($uri)
Write-Host "Org catalog apps loaded: $($catalog.Count)"

# index by externalId (lower-cased); track duplicates
$byExt = @{}
$dupExt = @{}
foreach ($app in $catalog) {
    $k = ("$($app.externalId)").ToLower()
    if (-not $k) { continue }
    if ($byExt.ContainsKey($k)) { $dupExt[$k] = $true } else { $byExt[$k] = $app }
}

$zips = Get-ChildItem (Join-Path $PSScriptRoot $ZipDir) -Filter "*v$Version.zip" | Sort-Object Name
Write-Host "ZIP packages found: $($zips.Count)"

$results = New-Object System.Collections.Generic.List[object]

foreach ($zip in $zips) {
    $m = Get-ManifestFromZip -ZipPath $zip.FullName
    $extId = ("$($m.id)").ToLower()
    $name  = $m.name.short
    $existing = $byExt[$extId]
    $isDup = $dupExt.ContainsKey($extId)

    $entry = [ordered]@{ agent=$name; externalId=$m.id; action=$null; status=$null; catalogId=$null; duplicate=$isDup; detail=$null }

    try {
        if ($existing) {
            $entry.action = 'update'
            $entry.catalogId = $existing.id
            if ($WhatIfPublish) {
                $entry.status = 'skipped(WhatIf)'
            } else {
                $u = "https://graph.microsoft.com/v1.0/appCatalogs/teamsApps/$($existing.id)/appDefinitions?`$requiresReview=false"
                $r = Invoke-MgGraphRequest -Method POST -Uri $u -InputFilePath $zip.FullName -ContentType 'application/zip' -OutputType PSObject
                $entry.status = 'updated'
                $entry.detail = "v$($r.version) state=$($r.publishingState)"
            }
        } else {
            $entry.action = 'create'
            if ($WhatIfPublish) {
                $entry.status = 'skipped(WhatIf)'
            } else {
                $u = "https://graph.microsoft.com/v1.0/appCatalogs/teamsApps"
                $r = Invoke-MgGraphRequest -Method POST -Uri $u -InputFilePath $zip.FullName -ContentType 'application/zip' -OutputType PSObject
                $entry.status = 'created'
                $entry.catalogId = $r.id
                $entry.detail = "id=$($r.id)"
            }
        }
    } catch {
        $entry.status = 'ERROR'
        $entry.detail = ($_.Exception.Message -replace '\s+',' ').Trim()
    }

    $obj = [pscustomobject]$entry
    $results.Add($obj)
    $flag = if ($isDup) { ' [DUP]' } else { '' }
    Write-Host ("  {0,-38} {1,-7} {2,-10}{3} {4}" -f $entry.agent, $entry.action, $entry.status, $flag, $entry.detail)
}

# --- summary --------------------------------------------------------------
$created = ($results | Where-Object status -eq 'created').Count
$updated = ($results | Where-Object status -eq 'updated').Count
$errored = ($results | Where-Object status -eq 'ERROR').Count
$dups    = ($results | Where-Object duplicate -eq $true)
Write-Host ""
Write-Host "==== PUBLISH SUMMARY (v$Version) ===="
Write-Host "  created: $created   updated: $updated   errors: $errored   duplicates-flagged: $($dups.Count)"
if ($dups) { Write-Host "  agents with catalog duplicates (canonical updated only):"; $dups | ForEach-Object { Write-Host "    - $($_.agent) ($($_.externalId))" } }
$results | ConvertTo-Json -Depth 4 | Set-Content (Join-Path $PSScriptRoot '_publish_fleet_results.json') -Encoding utf8
Write-Host "  results -> _publish_fleet_results.json"
