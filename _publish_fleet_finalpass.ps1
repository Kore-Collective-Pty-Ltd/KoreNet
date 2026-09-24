#requires -Modules Microsoft.Graph.Authentication
<#
    Idempotent final-pass publisher: brings every fleet agent (matched by
    manifest.id == catalog externalId) up to the target version. Skips any
    agent already at target. UPDATE path only (safe). Direct/unbuffered output.
#>
[CmdletBinding()]
param(
    [string]$ZipDir       = 'MSTeamsNotification.Module/TeamsAgentManifests/production_zips',
    [string]$Version      = '111.1.1',
    [string]$Tenant       = 'c44685be-fd01-4433-a3b6-c46d3e11b82c',
    [int]$Attempts        = 4
)

Import-Module Microsoft.Graph.Authentication
Add-Type -AssemblyName System.IO.Compression.FileSystem

function Get-ManifestIdFromZip {
    param([string]$ZipPath)
    try {
        $a = [System.IO.Compression.ZipFile]::OpenRead($ZipPath)
        try {
            $e = $a.Entries | Where-Object { $_.FullName -eq 'manifest.json' }
            if (-not $e) { return $null }
            $sr = New-Object System.IO.StreamReader($e.Open())
            try { $json = $sr.ReadToEnd() } finally { $sr.Close() }
        } finally { $a.Dispose() }
        return (($json | ConvertFrom-Json).id.ToString().ToLower())
    } catch { return $null }
}

Connect-MgGraph -TenantId $Tenant -Scopes @('AppCatalog.ReadWrite.All') -NoWelcome | Out-Null
Write-Host "Connected: $((Get-MgContext).Account)"

# catalog with current version, indexed by externalId
$catalog = @(); $uri = "https://graph.microsoft.com/v1.0/appCatalogs/teamsApps?`$filter=distributionMethod eq 'organization'&`$select=id,displayName,externalId&`$expand=appDefinitions(`$select=version)"
do { $r = Invoke-MgGraphRequest -Method GET -Uri $uri -OutputType PSObject; $catalog += $r.value; $uri = $r.'@odata.nextLink' } while ($uri)
$byExt = @{}
foreach ($app in $catalog) { $k = ("$($app.externalId)").ToLower(); if ($k -and -not $byExt.ContainsKey($k)) { $byExt[$k] = $app } }

$zips = Get-ChildItem (Join-Path $PSScriptRoot $ZipDir) -Filter "*v$Version.zip" | Sort-Object Name
$results = New-Object System.Collections.Generic.List[object]

foreach ($zip in $zips) {
    $extId = Get-ManifestIdFromZip $zip.FullName
    if (-not $extId) { continue }
    $app = $byExt[$extId]
    $name = if ($app) { $app.displayName } else { $zip.BaseName }

    if (-not $app) {
        $results.Add([pscustomobject]@{ agent=$name; status='NO-CATALOG-ENTRY'; attempts=0; note='needs CREATE (skipped - burn risk)' })
        Write-Host ("  {0,-32} NO-CATALOG-ENTRY (create skipped)" -f $name); continue
    }
    $cur = $app.appDefinitions[0].version
    if ($cur -eq $Version) {
        $results.Add([pscustomobject]@{ agent=$name; status='already-current'; attempts=0; note="v$cur" })
        Write-Host ("  {0,-32} already v{1}" -f $name, $cur); continue
    }

    $u = "https://graph.microsoft.com/v1.0/appCatalogs/teamsApps/$($app.id)/appDefinitions?`$requiresReview=false"
    $ok = $false; $last = $null; $n = 0
    for ($i = 1; $i -le $Attempts; $i++) {
        $n = $i
        try {
            $sc = 0
            $null = Invoke-MgGraphRequest -Method POST -Uri $u -InputFilePath $zip.FullName -ContentType 'application/zip' -OutputType Json -SkipHttpErrorCheck -StatusCodeVariable sc
            if ($sc -ge 200 -and $sc -lt 300) { $ok = $true; break }
            $last = "HTTP $sc"
        } catch { $last = ($_.Exception.Message -replace '\s+',' ').Trim() }
        if ($i -lt $Attempts) { Start-Sleep -Seconds 4 }
    }
    $st = if ($ok) { 'updated' } else { 'STILL-FAILING' }
    $results.Add([pscustomobject]@{ agent=$name; status=$st; attempts=$n; note=($last) })
    Write-Host ("  {0,-32} {1,-14} (from v{2}, attempts={3}) {4}" -f $name, $st, $cur, $n, $last)
}

$upd = @($results | Where-Object status -eq 'updated')
$cur = @($results | Where-Object status -eq 'already-current')
$stk = @($results | Where-Object status -eq 'STILL-FAILING')
$noc = @($results | Where-Object status -eq 'NO-CATALOG-ENTRY')
Write-Host ""
Write-Host "==== FINAL PASS (v$Version) ===="
Write-Host "  updated-now: $($upd.Count)   already-current: $($cur.Count)   still-failing: $($stk.Count)   no-entry: $($noc.Count)"
if ($stk) { Write-Host "  STILL FAILING:"; $stk | ForEach-Object { Write-Host "    - $($_.agent) ($($_.note))" } }
if ($noc) { Write-Host "  NO CATALOG ENTRY:"; $noc | ForEach-Object { Write-Host "    - $($_.agent)" } }
$results | ConvertTo-Json -Depth 4 | Set-Content (Join-Path $PSScriptRoot '_publish_finalpass_results.json') -Encoding utf8
Write-Host "  results -> _publish_finalpass_results.json"
