#Requires -Version 7
Set-StrictMode -Version 2
$ErrorActionPreference = 'Stop'

Import-Module Microsoft.Graph.Authentication -EA Stop
Connect-MgGraph -TenantId 'c44685be-fd01-4433-a3b6-c46d3e11b82c' -Scopes 'AppCatalog.ReadWrite.All' -NoWelcome -EA Stop | Out-Null

$root = 'C:\Code\_fleetgen\MSTeamsNotification.Module\TeamsAgentManifests'
$folders = Get-ChildItem -Path $root -Directory -EA 0 |
    Where-Object { Test-Path (Join-Path $_.FullName 'manifest.json') }

Write-Host "  local agent folders: $($folders.Count)"

$rows = foreach ($f in $folders) {
    $man = Get-Content (Join-Path $f.FullName 'manifest.json') -Raw | ConvertFrom-Json
    $spec = Get-Content (Join-Path $f.FullName 'korenet-tools-openapi.json') -Raw -EA 0 | ConvertFrom-Json
    $sec = if ($spec -and $spec.security) { ($spec.security[0].PSObject.Properties.Name) -join ',' } else { 'none' }
    [pscustomobject]@{
        Folder     = $f.Name
        ExternalId = $man.id
        LocalVer   = $man.version
        Security   = $sec
    }
}

# what the tenant catalog actually has
$cat = Invoke-MgGraphRequest -Method GET -Uri 'https://graph.microsoft.com/v1.0/appCatalogs/teamsApps?$filter=distributionMethod eq ''organization''&$expand=appDefinitions'
$byExt = @{}
foreach ($a in $cat.value) {
    $pub = @($a.appDefinitions | Where-Object { $_.publishingState -eq 'published' } | Select-Object -Expand version)
    if ($a.externalId) { $byExt[[string]$a.externalId] = ($pub -join ',') }
}

$out = foreach ($r in $rows) {
    $r | Add-Member -NotePropertyName Published -NotePropertyValue ($byExt[[string]$r.ExternalId]) -PassThru
}

Write-Host "`n  === agents still on the ManagedIdentity spec (need republish) ==="
$stale = @($out | Where-Object { $_.Security -ne 'AgentApiKey' })
Write-Host "   count: $($stale.Count)"
$stale | Sort-Object Folder | Select-Object -First 60 | ForEach-Object {
    '    {0,-28} local={1,-12} published={2,-12} security={3}' -f $_.Folder, $_.LocalVer, $_.Published, $_.Security
}

Write-Host "`n  === already on AgentApiKey ==="
@($out | Where-Object { $_.Security -eq 'AgentApiKey' }) | ForEach-Object {
    '    {0,-28} local={1,-12} published={2}' -f $_.Folder, $_.LocalVer, $_.Published
}
