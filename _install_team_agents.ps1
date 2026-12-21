#requires -Modules Microsoft.Graph.Authentication
<#
    Installs all published fleet agents into a specific Team, WITH resource-specific
    consent (consentedPermissionSet built from each app's manifest RSC permissions).
    Scoped + reversible + idempotent (skips apps already installed in the team).
#>
[CmdletBinding()]
param(
    [string]$TeamId   = 'fd2498ac-c240-4ec7-b2a6-c553fc2ab7a4',   # KoreNet Docs
    [string]$ZipDir   = 'MSTeamsNotification.Module/TeamsAgentManifests/production_zips',
    [string]$Version  = '111.1.1',
    [string]$Tenant   = 'c44685be-fd01-4433-a3b6-c46d3e11b82c'
)

Import-Module Microsoft.Graph.Authentication
Add-Type -AssemblyName System.IO.Compression.FileSystem

function Get-ManifestFromZip {
    param([string]$ZipPath)
    try {
        $a = [System.IO.Compression.ZipFile]::OpenRead($ZipPath)
        try {
            $e = $a.Entries | Where-Object { $_.FullName -eq 'manifest.json' }
            if (-not $e) { return $null }
            $sr = New-Object System.IO.StreamReader($e.Open())
            try { $json = $sr.ReadToEnd() } finally { $sr.Close() }
        } finally { $a.Dispose() }
        return ($json | ConvertFrom-Json)
    } catch { return $null }
}

Connect-MgGraph -TenantId $Tenant -Scopes @('AppCatalog.Read.All','TeamsAppInstallation.ReadWriteAndConsentForTeam','Group.Read.All') -NoWelcome | Out-Null
Write-Host "Connected: $((Get-MgContext).Account)  team=$TeamId"

# fleet: manifest id -> RSC permission set
$fleet = @{}
foreach ($z in (Get-ChildItem (Join-Path $PSScriptRoot $ZipDir) -Filter "*v$Version.zip")) {
    $m = Get-ManifestFromZip $z.FullName
    if (-not $m) { continue }
    $id = $m.id.ToString().ToLower()
    $rsc = @()
    foreach ($p in @($m.authorization.permissions.resourceSpecific)) {
        if (-not $p.name) { continue }
        $t = if ("$($p.type)" -match 'Deleg') { 'delegated' } else { 'application' }
        $rsc += @{ permissionValue = $p.name; permissionType = $t }
    }
    $fleet[$id] = @{ name = $m.name.short; rsc = $rsc }
}
Write-Host "fleet apps: $($fleet.Count)"

# catalog by externalId
$catalog = @(); $uri = "https://graph.microsoft.com/v1.0/appCatalogs/teamsApps?`$filter=distributionMethod eq 'organization'&`$select=id,displayName,externalId"
do { $r = Invoke-MgGraphRequest -Method GET -Uri $uri -OutputType PSObject; $catalog += $r.value; $uri = $r.'@odata.nextLink' } while ($uri)
$byExt = @{}
foreach ($app in $catalog) { $k = ("$($app.externalId)").ToLower(); if ($k -and -not $byExt.ContainsKey($k)) { $byExt[$k] = $app } }

# already installed (teamsApp.id)
$installed = @{}
$iu = "https://graph.microsoft.com/v1.0/teams/$TeamId/installedApps?`$expand=teamsApp(`$select=id)"
do { $r = Invoke-MgGraphRequest -Method GET -Uri $iu -OutputType PSObject; foreach($x in $r.value){ if($x.teamsApp){ $installed[$x.teamsApp.id]=$true } }; $iu = $r.'@odata.nextLink' } while ($iu)
Write-Host "already installed in team: $($installed.Count)"

$now=0; $skip=0; $fail=@()
foreach ($extId in $fleet.Keys) {
    $app = $byExt[$extId]
    $nm  = $fleet[$extId].name
    if (-not $app) { $fail += "$nm (no catalog entry)"; continue }
    if ($installed.ContainsKey($app.id)) { $skip++; continue }

    $bodyObj = @{ 'teamsApp@odata.bind' = "https://graph.microsoft.com/v1.0/appCatalogs/teamsApps/$($app.id)" }
    if ($fleet[$extId].rsc.Count -gt 0) {
        $bodyObj['consentedPermissionSet'] = @{ resourceSpecificPermissions = $fleet[$extId].rsc }
    }
    $body = $bodyObj | ConvertTo-Json -Depth 6
    $sc = 0
    try { $null = Invoke-MgGraphRequest -Method POST -Uri "https://graph.microsoft.com/v1.0/teams/$TeamId/installedApps" -Body $body -ContentType 'application/json' -OutputType Json -SkipHttpErrorCheck -StatusCodeVariable sc } catch { $sc = -1 }
    if ($sc -ge 200 -and $sc -lt 300) { $now++; Write-Host ("  [INSTALLED] {0}" -f $app.displayName) }
    elseif ($sc -eq 409) { $skip++ }
    else { $fail += "$($app.displayName) (HTTP $sc)"; Write-Host ("  [FAIL {1}] {0}" -f $app.displayName, $sc) }
}

Write-Host ""
Write-Host "==== TEAM INSTALL (with consent) ===="
Write-Host "  installed-now: $now   already/skip: $skip   failed: $($fail.Count)"
if ($fail) { $fail | ForEach-Object { Write-Host "    - $_" } }
