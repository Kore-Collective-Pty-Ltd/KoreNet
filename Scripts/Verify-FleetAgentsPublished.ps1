#Requires -Version 7.0
<# Verify exact production fleet identities and source versions in the org catalog. #>
[CmdletBinding()]
param(
    [string]$ManifestRoot = 'MSTeamsNotification.Module/TeamsAgentManifests',
    [string]$RegistryPath = 'MSTeamsNotification.Module/fleet-registry.json',
    [string]$TenantId = 'c44685be-fd01-4433-a3b6-c46d3e11b82c',
    [string]$CatalogSnapshot
)
$ErrorActionPreference = 'Stop'
$registry = Get-Content $RegistryPath -Raw -Encoding utf8 | ConvertFrom-Json
if (-not $registry.agents -or $registry.agentCount -ne @($registry.agents).Count) {
    throw 'Production registry count is missing or inconsistent.'
}
$expected = @()
foreach ($agent in $registry.agents) {
    if ($agent.folder -notmatch '^[a-z0-9][a-z0-9-]*$') { throw 'Invalid production agent slug.' }
    $manifest = Get-Content (Join-Path $ManifestRoot "$($agent.folder)/manifest.json") -Raw -Encoding utf8 | ConvertFrom-Json
    if (-not $manifest.id -or $manifest.id -ne $agent.botId -or -not $manifest.version) {
        throw 'Source manifest identity or version does not match the registry.'
    }
    $null = [version]$manifest.version
    $expected += [pscustomobject]@{ Slug = $agent.folder; ExternalId = ([string]$manifest.id).ToLowerInvariant(); Version = [string]$manifest.version }
}
if (@($expected.ExternalId | Sort-Object -Unique).Count -ne $expected.Count) {
    throw 'Duplicate production agent identity.'
}
$apps = @()
if ($CatalogSnapshot) {
    $snapshot = Get-Content $CatalogSnapshot -Raw -Encoding utf8 | ConvertFrom-Json
    if ($snapshot.tenantId -ne $TenantId -or $null -eq $snapshot.apps) { throw 'Snapshot tenant or catalog records invalid.' }
    $apps = @($snapshot.apps)
    $mode = 'SUPPLIED_SNAPSHOT_NOT_LIVE_PROOF'
} else {
    Import-Module Microsoft.Graph.Authentication -ErrorAction Stop
    $context = Get-MgContext
    if (-not $context -or $context.TenantId -ne $TenantId) { throw 'An authenticated Graph session for the expected tenant is required.' }
    $uri = "https://graph.microsoft.com/v1.0/appCatalogs/teamsApps?`$filter=distributionMethod eq 'organization'&`$expand=appDefinitions"
    while ($uri) {
        $page = Invoke-MgGraphRequest -Method GET -Uri $uri -OutputType PSObject
        if ($null -eq $page.value) { throw 'Incomplete Graph catalog response.' }
        $apps += @($page.value)
        $uri = $page.'@odata.nextLink'
        if ($uri -and -not $uri.StartsWith('https://graph.microsoft.com/v1.0/appCatalogs/teamsApps', [StringComparison]::Ordinal)) {
            throw 'Catalog pagination escaped the Graph catalog endpoint.'
        }
    }
    $mode = 'LIVE_GRAPH_CATALOG_READ'
}
$results = @()
foreach ($agent in $expected) {
    $matches = @($apps | Where-Object { $_.externalId -eq $agent.ExternalId })
    $status = 'ABSENT'
    if ($matches.Count -gt 1) { $status = 'AMBIGUOUS_IDENTITY' }
    elseif ($matches.Count -eq 1) {
        $app = $matches[0]
        $published = @($app.appDefinitions | Where-Object { $_.version -ceq $agent.Version -and $_.publishingState -ceq 'published' })
        $status = if ($app.id -and $app.distributionMethod -ceq 'organization' -and $published.Count -gt 0) { 'MATCHED' } else { 'VERSION_OR_PUBLICATION_MISMATCH' }
    }
    $results += [pscustomobject]@{ Slug = $agent.Slug; ExternalId = $agent.ExternalId; ExpectedVersion = $agent.Version; Status = $status }
}
$matched = @($results | Where-Object Status -eq 'MATCHED').Count
[pscustomobject]@{ Mode = $mode; TenantId = $TenantId; ExpectedAgents = $expected.Count; MatchedVersions = $matched;
    InstallationVerified = $false; FoundryVerified = $false; Results = $results } | ConvertTo-Json -Depth 6
if ($matched -ne $expected.Count) { exit 1 }
