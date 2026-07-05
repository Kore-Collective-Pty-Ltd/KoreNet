#Requires -Version 7.0
<#
  Proof: query the live tenant Teams/M365 Copilot org catalog via Microsoft Graph
  and cross-check every fleet agent (derived from source manifests) is published.
#>
[CmdletBinding()]
param(
    [string]$ManifestRoot = 'MSTeamsNotification.Module/TeamsAgentManifests'
)
$ErrorActionPreference = 'Stop'
Import-Module Microsoft.Graph.Authentication -ErrorAction Stop

$ctx = Get-MgContext -ErrorAction SilentlyContinue
if (-not $ctx) {
    Write-Host 'No cached Graph context; signing in (device code)...' -ForegroundColor Yellow
    Connect-MgGraph -Scopes 'AppCatalog.Read.All' -UseDeviceAuthentication -NoWelcome -ErrorAction Stop
}
Write-Host "Graph account: $((Get-MgContext).Account)  Tenant: $((Get-MgContext).TenantId)" -ForegroundColor Cyan

# Expected display names from source manifests (name.short)
$expected = @{}
Get-ChildItem $ManifestRoot -Directory | Where-Object { $_.Name -ne 'production_zips' } | ForEach-Object {
    $mf = Join-Path $_.FullName 'manifest.json'
    if (Test-Path $mf) {
        try {
            $j = Get-Content $mf -Raw | ConvertFrom-Json
            $short = $j.name.short
            if ($short) { $expected[$short] = $_.Name }
        } catch {}
    }
}
Write-Host "Expected agents (from manifests): $($expected.Count)"

# Pull org-distributed catalog apps with their app definitions (no $top allowed)
$apps = @()
$uri = "https://graph.microsoft.com/v1.0/appCatalogs/teamsApps?`$filter=distributionMethod eq 'organization'&`$expand=appDefinitions"
while ($uri) {
    $resp = Invoke-MgGraphRequest -Method GET -Uri $uri -OutputType PSObject
    $apps += $resp.value
    $uri = $resp.'@odata.nextLink'
}
Write-Host "Org-catalog apps returned by Graph: $($apps.Count)"

# Map displayName -> newest published definition
$catalog = @{}
foreach ($a in $apps) {
    foreach ($d in @($a.appDefinitions)) {
        $name = $d.displayName
        if (-not $name) { continue }
        $entry = [pscustomobject]@{ Version = $d.version; State = $d.publishingState; TeamsAppId = $a.id }
        if (-not $catalog.ContainsKey($name)) { $catalog[$name] = @() }
        $catalog[$name] += $entry
    }
}

$ok = 0; $missing = @()
Write-Host "`n=== PROOF: per-agent catalog state ===" -ForegroundColor White
foreach ($name in ($expected.Keys | Sort-Object)) {
    if ($catalog.ContainsKey($name)) {
        $defs = $catalog[$name]
        $pub = $defs | Where-Object { $_.State -eq 'published' } | Sort-Object Version -Descending | Select-Object -First 1
        if ($pub) {
            $ok++
            "  [PUBLISHED] {0,-26} v{1}  teamsAppId={2}" -f $name, $pub.Version, $pub.TeamsAppId
        } else {
            $latest = $defs | Select-Object -First 1
            "  [NOT-PUBLISHED] {0,-22} state={1} v{2}" -f $name, $latest.State, $latest.Version
            $missing += $name
        }
    } else {
        "  [ABSENT] $name"
        $missing += $name
    }
}

Write-Host "`n=== SUMMARY ===" -ForegroundColor White
Write-Host "Published in tenant org catalog: $ok / $($expected.Count)"
if ($missing.Count -gt 0) { Write-Host "Not published / absent: $($missing -join ', ')" -ForegroundColor Yellow }
else { Write-Host "ALL expected fleet agents are published org-wide. PROVEN." -ForegroundColor Green }
