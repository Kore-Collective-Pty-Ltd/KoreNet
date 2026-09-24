#Requires -Version 7.0
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$manifestRoot = Join-Path $root 'MSTeamsNotification.Module\TeamsAgentManifests'
$sampleManifest = Get-ChildItem $manifestRoot -Directory |
    Where-Object { $_.Name -ne 'production_zips' -and (Test-Path (Join-Path $_.FullName 'manifest.json')) } |
    Select-Object -First 1
$currentVersion = '80.0.4'
if ($sampleManifest) {
    try {
        $currentVersion = (Get-Content (Join-Path $sampleManifest.FullName 'manifest.json') -Raw | ConvertFrom-Json).version
    } catch { }
}

Import-Module Microsoft.Graph.Authentication -ErrorAction Stop
if (-not (Get-MgContext)) {
    $env:AZURE_DEVICE_CODE_TIMEOUT = '600'
    Connect-MgGraph -Scopes AppCatalog.ReadWrite.All -UseDeviceAuthentication -NoWelcome
}

$next = "https://graph.microsoft.com/v1.0/appCatalogs/teamsApps?`$filter=distributionMethod eq 'organization'&`$expand=appDefinitions"
$all = @()
while ($next) {
    $page = Invoke-MgGraphRequest -Method GET -Uri $next
    $all += @($page.value)
    $next = $page.'@odata.nextLink'
}

$expected = @{}
Get-ChildItem (Join-Path $root 'MSTeamsNotification.Module/TeamsAgentManifests') -Directory |
    Where-Object { $_.Name -ne 'production_zips' } |
    ForEach-Object {
        $m = Get-Content (Join-Path $_.FullName 'manifest.json') -Raw | ConvertFrom-Json
        if ($m.id) {
            $expected[$m.id] = [pscustomobject]@{
                folder = $_.Name
                short  = $m.name.short
            }
        }
    }

$current = [System.Collections.Generic.List[string]]::new()
$old = [System.Collections.Generic.List[object]]::new()
$absent = [System.Collections.Generic.List[string]]::new()

foreach ($id in $expected.Keys) {
    $meta = $expected[$id]
    $app = @($all | Where-Object { $_.externalId -eq $id })
    if (-not $app) {
        $app = @($all | Where-Object { $_.displayName -eq $meta.short })
    }
    if (-not $app) {
        $absent.Add($meta.folder)
        continue
    }
    $pub = @($app[0].appDefinitions | Where-Object { $_.publishingState -eq 'published' })
    $versions = @($pub | ForEach-Object { $_.version } | Select-Object -Unique)
    $isCurrent = ($versions -contains $currentVersion) -or ($versions | Where-Object { $_ -like '80.0.*' }).Count -gt 0
    if ($isCurrent) {
        $current.Add($meta.folder)
    } else {
        $old.Add([pscustomobject]@{ folder = $meta.folder; versions = ($versions -join ', ') })
    }
}

[pscustomobject]@{
    expectedProduction = $expected.Count
    tenantCatalogApps  = $all.Count
    teamsCurrentV80    = $current.Count
    teamsAnyVersion    = $expected.Count - $absent.Count
    teamsAbsent        = $absent.Count
    copilotCurrentV80  = $current.Count
    currentManifestVersion = $currentVersion
    currentAgents      = @($current | Sort-Object)
    absentAgents       = @($absent | Sort-Object)
    oldVersionAgents   = @($old | Sort-Object folder)
} | ConvertTo-Json -Depth 5
