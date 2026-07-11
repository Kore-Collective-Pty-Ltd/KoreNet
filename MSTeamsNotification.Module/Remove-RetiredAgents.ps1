<#
.SYNOPSIS
    Retires the merged/duplicate KoreNet Copilot+Teams agents and removes every
    catalog version other than the current one, so no duplicates remain.

.DESCRIPTION
    Per the AGENTS.md merge doctrine, `benjii` and `general-benjii` are merged
    into `benjii-prime` and MUST NOT exist as standalone catalog apps. This
    script:

      1. Signs in interactively (delegated AppCatalog.ReadWrite.All) - reuses an
         existing Connect-MgGraph session if one is already active.
      2. For each retired agent (default: benjii, general-benjii): looks the app
         up in the tenant catalog by externalId (manifest.json 'id') and DELETEs
         the catalog entry (Teams + Copilot declarative agent) so it disappears
         for every user.
      3. Optionally (-CleanLocal) removes the retired agents' source manifest
         dirs, production ZIPs and Teams app packages, and prunes every
         production ZIP whose version != -KeepVersion so only the current
         version remains on disk (no stale duplicates).

    DELETE from the org catalog is destructive but explicitly requested. The
    script never deletes benjii-prime.

.NOTES
    Requires: Microsoft.Graph.Authentication, Teams App Admin / Global Admin.
    Run:  .\Remove-RetiredAgents.ps1 -DeviceCode
          .\Remove-RetiredAgents.ps1 -DeviceCode -CleanLocal -KeepVersion 100.1.1
#>

[CmdletBinding(SupportsShouldProcess)]
param(
    [string[]]$RetiredAgents = @('benjii', 'general-benjii'),
    [string]$KeepVersion = '100.1.1',
    [switch]$DeviceCode,
    [switch]$CleanLocal
)

Set-StrictMode -Version 2
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.IO.Compression.FileSystem

$ScriptDir  = $PSScriptRoot
$ManifestRoot = Join-Path $ScriptDir 'TeamsAgentManifests'
$ZipDir     = Join-Path $ManifestRoot 'production_zips'
$PkgDir     = Join-Path $ScriptDir 'TeamsAppPackages'
$GraphBase  = 'https://graph.microsoft.com/v1.0'

if ($RetiredAgents -contains 'benjii-prime') {
    throw 'Refusing to retire benjii-prime - it is the surviving merged agent.'
}

function Get-HashValue {
    param($Hash, [string]$Key)
    if ($null -eq $Hash) { return $null }
    if ($Hash -is [System.Collections.IDictionary] -and $Hash.Contains($Key)) { return $Hash[$Key] }
    return $null
}

function Get-ManifestExternalId {
    param([Parameter(Mandatory)][string]$Agent)
    # Prefer the source manifest.json; fall back to the newest production ZIP.
    $srcManifest = Join-Path $ManifestRoot "$Agent\manifest.json"
    if (Test-Path $srcManifest) {
        $json = Get-Content $srcManifest -Raw | ConvertFrom-Json
        if ($json.id) { return [string]$json.id }
    }
    $zip = Get-ChildItem $ZipDir -Filter "$Agent-copilot-manifest-v*.zip" -ErrorAction SilentlyContinue |
        Sort-Object Name -Descending | Select-Object -First 1
    if ($zip) {
        $archive = [IO.Compression.ZipFile]::OpenRead($zip.FullName)
        try {
            $entry = $archive.Entries | Where-Object { $_.FullName -eq 'manifest.json' } | Select-Object -First 1
            if ($entry) {
                $reader = New-Object IO.StreamReader($entry.Open())
                try { $m = $reader.ReadToEnd() | ConvertFrom-Json; if ($m.id) { return [string]$m.id } }
                finally { $reader.Dispose() }
            }
        } finally { $archive.Dispose() }
    }
    return $null
}

function Initialize-GraphModule {
    if (-not (Get-Module -Name Microsoft.Graph.Authentication)) {
        $available = Get-Module -ListAvailable -Name Microsoft.Graph.Authentication | Select-Object -First 1
        if (-not $available) {
            Install-Module Microsoft.Graph.Authentication -Scope CurrentUser -Force -AllowClobber
        }
        Import-Module Microsoft.Graph.Authentication -ErrorAction Stop
    }
}

function Connect-GraphIfNeeded {
    param([switch]$UseDeviceCode)
    $ctx = $null
    try { $ctx = Get-MgContext } catch { $ctx = $null }
    if ($ctx -and $ctx.Account -and (@($ctx.Scopes) -contains 'AppCatalog.ReadWrite.All')) {
        Write-Host "   Reusing Graph session ($($ctx.Account))"
        return
    }
    $scopes = @('AppCatalog.ReadWrite.All')
    Write-Host '>> Connecting to Microsoft Graph (interactive admin sign-in)...'
    if ($UseDeviceCode) { Connect-MgGraph -Scopes $scopes -UseDeviceCode -NoWelcome | Out-Null }
    else { Connect-MgGraph -Scopes $scopes -NoWelcome | Out-Null }
    $ctx = Get-MgContext
    if (-not $ctx -or -not $ctx.Account) { throw 'Graph sign-in failed.' }
    if (@($ctx.Scopes) -notcontains 'AppCatalog.ReadWrite.All') {
        throw "Signed in as $($ctx.Account) but AppCatalog.ReadWrite.All not granted."
    }
    Write-Host "   Signed in as $($ctx.Account)"
}

function Get-CatalogApp {
    param([Parameter(Mandatory)][string]$ExternalId)
    $uri = "$GraphBase/appCatalogs/teamsApps?`$filter=externalId eq '$ExternalId'"
    $resp = Invoke-MgGraphRequest -Method GET -Uri $uri -OutputType Hashtable
    $items = @(Get-HashValue $resp 'value')
    if ($items.Count -gt 0) { return $items[0] }
    return $null
}

# ---------------------------------------------------------------------------
# 1) Delete retired agents from the tenant catalog (Teams + Copilot)
# ---------------------------------------------------------------------------
Initialize-GraphModule
Connect-GraphIfNeeded -UseDeviceCode:$DeviceCode

$results = @()
foreach ($agent in $RetiredAgents) {
    $externalId = Get-ManifestExternalId -Agent $agent
    if (-not $externalId) {
        Write-Warning "SKIP $agent - could not resolve externalId (manifest id)."
        $results += [PSCustomObject]@{ Agent = $agent; Action = 'skip'; Detail = 'no externalId' }
        continue
    }
    $app = Get-CatalogApp -ExternalId $externalId
    if (-not $app) {
        Write-Host "   $agent (externalId=$externalId) not in catalog - already absent."
        $results += [PSCustomObject]@{ Agent = $agent; Action = 'absent'; Detail = $externalId }
        continue
    }
    $catalogId = Get-HashValue $app 'id'
    Write-Host ">> Deleting $agent (catalogId=$catalogId, externalId=$externalId)..."
    if ($PSCmdlet.ShouldProcess("$agent ($catalogId)", 'DELETE from Teams/Copilot catalog')) {
        try {
            Invoke-MgGraphRequest -Method DELETE -Uri "$GraphBase/appCatalogs/teamsApps/$catalogId" | Out-Null
            Write-Host "   [ok] $agent deleted from catalog."
            $results += [PSCustomObject]@{ Agent = $agent; Action = 'deleted'; Detail = $catalogId }
        } catch {
            Write-Warning "FAIL $agent delete: $($_.Exception.Message)"
            $results += [PSCustomObject]@{ Agent = $agent; Action = 'fail'; Detail = $_.Exception.Message }
        }
    }
}

# ---------------------------------------------------------------------------
# 2) Optional local source cleanup (retired dirs + non-KeepVersion ZIPs)
# ---------------------------------------------------------------------------
if ($CleanLocal) {
    Write-Host '>> Local cleanup...'
    foreach ($agent in $RetiredAgents) {
        $dir = Join-Path $ManifestRoot $agent
        if (Test-Path $dir) {
            if ($PSCmdlet.ShouldProcess($dir, 'Remove manifest dir')) { Remove-Item $dir -Recurse -Force }
            Write-Host "   removed manifest dir: $agent"
        }
        Get-ChildItem $ZipDir -Filter "$agent-copilot-manifest-v*.zip" -ErrorAction SilentlyContinue | ForEach-Object {
            if ($PSCmdlet.ShouldProcess($_.FullName, 'Remove zip')) { Remove-Item $_.FullName -Force }
            Write-Host "   removed zip: $($_.Name)"
        }
        $pkg = Join-Path $PkgDir "$agent.zip"
        if (Test-Path $pkg) {
            if ($PSCmdlet.ShouldProcess($pkg, 'Remove package')) { Remove-Item $pkg -Force }
            Write-Host "   removed package: $agent.zip"
        }
    }
    # Prune every production ZIP whose version != KeepVersion (keep only current).
    $suffix = "-copilot-manifest-v$KeepVersion.zip"
    Get-ChildItem $ZipDir -Filter '*-copilot-manifest-v*.zip' -ErrorAction SilentlyContinue | ForEach-Object {
        if ($_.Name -notlike "*$suffix") {
            if ($PSCmdlet.ShouldProcess($_.FullName, "Prune stale-version zip")) { Remove-Item $_.FullName -Force }
            Write-Host "   pruned stale zip: $($_.Name)"
        }
    }
}

Write-Host ''
Write-Host '== Retire summary =='
$results | ForEach-Object { "  {0,-16} {1,-8} {2}" -f $_.Agent, $_.Action, $_.Detail }
$fails = @($results | Where-Object { $_.Action -eq 'fail' })
if ($fails.Count -gt 0) { exit 1 }
