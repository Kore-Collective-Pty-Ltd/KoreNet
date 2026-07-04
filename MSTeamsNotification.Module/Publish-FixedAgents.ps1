<#
.SYNOPSIS
    Publishes / updates the fixed declarative agent ZIPs (default: the-scribe,
    tokoloshe) into the tenant M365 / Teams app catalog via Microsoft Graph.

.DESCRIPTION
    Teams app publishing is a DELEGATED (interactive) admin operation - app-only
    tokens get 403 on the appCatalogs endpoints. This script:

      1. Bootstraps the Microsoft.Graph.Authentication module (installs for the
         current user if missing).
      2. Signs in interactively (browser, or -DeviceCode for headless hosts)
         with the AppCatalog.ReadWrite.All delegated scope.
      3. For each agent ZIP: reads the Teams app id (manifest.json 'id'), looks
         the app up in the catalog by externalId, then either submits a new
         appDefinition (update) or creates the catalog entry (first publish).
         Updates use requiresReview=false so the new version is published
         immediately instead of stalling in admin review.
      4. Polls the app's publishingState until it reaches 'published'.
      5. Prints a per-agent summary and exits non-zero if ANY agent failed.

.NOTES
    Requires: Microsoft.Graph.Authentication, Teams App Admin / Global Admin.
    Run:  .\Publish-FixedAgents.ps1
          .\Publish-FixedAgents.ps1 -DeviceCode
          .\Publish-FixedAgents.ps1 -Agents the-scribe -Version 90.0.5
#>

[CmdletBinding()]
param(
    [string[]]$Agents = @('the-scribe', 'tokoloshe'),
    [string]$Version  = '90.0.5',
    [string]$ZipDir,
    [switch]$DeviceCode,
    [switch]$RequireReview,
    [int]$PublishTimeoutSeconds = 120
)

Set-StrictMode -Version 2
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.IO.Compression.FileSystem

$ScriptDir = $PSScriptRoot
if (-not $ZipDir) { $ZipDir = Join-Path $ScriptDir 'TeamsAgentManifests\production_zips' }
$GraphBase = 'https://graph.microsoft.com/v1.0'

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

function Get-ZipEntryText {
    param([Parameter(Mandatory)][string]$ZipPath, [Parameter(Mandatory)][string]$EntryName)
    $archive = [IO.Compression.ZipFile]::OpenRead($ZipPath)
    try {
        $entry = $archive.Entries | Where-Object { $_.FullName -eq $EntryName } | Select-Object -First 1
        if (-not $entry) { throw "Entry '$EntryName' not found in $ZipPath" }
        $reader = New-Object IO.StreamReader($entry.Open())
        try { return $reader.ReadToEnd() } finally { $reader.Dispose() }
    } finally { $archive.Dispose() }
}

# Invoke-MgGraphRequest returns a Hashtable; read a key defensively under StrictMode.
function Get-HashValue {
    param($Hash, [string]$Key)
    if ($null -eq $Hash) { return $null }
    if ($Hash -is [System.Collections.IDictionary] -and $Hash.Contains($Key)) { return $Hash[$Key] }
    return $null
}

function Initialize-GraphModule {
    if (-not (Get-Module -Name Microsoft.Graph.Authentication)) {
        $available = Get-Module -ListAvailable -Name Microsoft.Graph.Authentication | Select-Object -First 1
        if (-not $available) {
            Write-Host '>> Microsoft.Graph.Authentication not found - installing for CurrentUser...'
            Install-Module Microsoft.Graph.Authentication -Scope CurrentUser -Force -AllowClobber
        }
        Import-Module Microsoft.Graph.Authentication -ErrorAction Stop
    }
}

function Connect-Graph {
    param([switch]$UseDeviceCode)
    $scopes = @('AppCatalog.ReadWrite.All')
    Write-Host '>> Connecting to Microsoft Graph (interactive admin sign-in)...'
    if ($UseDeviceCode) {
        Connect-MgGraph -Scopes $scopes -UseDeviceCode -NoWelcome | Out-Null
    } else {
        Connect-MgGraph -Scopes $scopes -NoWelcome | Out-Null
    }
    $ctx = Get-MgContext
    if (-not $ctx -or -not $ctx.Account) { throw 'Graph sign-in failed - no delegated account context.' }
    $granted = @($ctx.Scopes)
    if ($granted -notcontains 'AppCatalog.ReadWrite.All') {
        throw "Signed in as $($ctx.Account) but AppCatalog.ReadWrite.All was not granted. An admin must consent."
    }
    Write-Host "   Signed in as $($ctx.Account)"
}

# Find the catalog app entry (if any) by the manifest id (externalId in Graph).
function Get-CatalogApp {
    param([Parameter(Mandatory)][string]$ExternalId)
    $uri = "$GraphBase/appCatalogs/teamsApps?`$filter=externalId eq '$ExternalId'"
    $resp = Invoke-MgGraphRequest -Method GET -Uri $uri -OutputType Hashtable
    $items = @(Get-HashValue $resp 'value')
    if ($items.Count -gt 0) { return $items[0] }
    return $null
}

# Poll the catalog app until publishingState == 'published' (or timeout).
function Wait-Published {
    param([Parameter(Mandatory)][string]$CatalogId, [int]$TimeoutSeconds = 120)
    $deadline = (Get-Date).AddSeconds($TimeoutSeconds)
    do {
        try {
            $app = Invoke-MgGraphRequest -Method GET -Uri "$GraphBase/appCatalogs/teamsApps/$CatalogId" -OutputType Hashtable
            $state = [string](Get-HashValue $app 'publishingState')
        } catch {
            $state = 'unknown'
        }
        if ($state -eq 'published') { return $state }
        if ($state -eq 'rejected') { return $state }
        Start-Sleep -Seconds 3
    } while ((Get-Date) -lt $deadline)
    return $state
}

# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

Initialize-GraphModule
Connect-Graph -UseDeviceCode:$DeviceCode

$reviewQuery = if ($RequireReview) { 'true' } else { 'false' }
$results = New-Object System.Collections.Generic.List[object]

try {
    foreach ($agent in $Agents) {
        $zip = Join-Path $ZipDir "$agent-copilot-manifest-v$Version.zip"
        if (-not (Test-Path $zip)) {
            Write-Warning "SKIP $agent - ZIP not found: $zip"
            $results.Add([pscustomobject]@{ Agent = $agent; Action = 'skip'; State = 'zip-missing'; AppId = ''; Ok = $false })
            continue
        }

        $zipPath = (Resolve-Path $zip).Path
        try {
            $manifest   = Get-ZipEntryText -ZipPath $zipPath -EntryName 'manifest.json' | ConvertFrom-Json
            $teamsAppId = [string]$manifest.id
            $mfVersion  = [string]$manifest.version
            if ([string]::IsNullOrWhiteSpace($teamsAppId)) { throw "manifest.json has no 'id'" }
            $bytes = [IO.File]::ReadAllBytes($zipPath)

            Write-Host ">> $agent  (appId=$teamsAppId, v$mfVersion)"

            $appEntry  = Get-CatalogApp -ExternalId $teamsAppId
            $catalogId = $null
            $action    = $null

            if ($appEntry) {
                # UPDATE: submit a new appDefinition under the existing catalog app.
                $catalogId = [string](Get-HashValue $appEntry 'id')
                $action    = 'update'
                Write-Host "   updating existing catalog app id=$catalogId (requiresReview=$reviewQuery)"
                Invoke-MgGraphRequest -Method POST `
                    -Uri "$GraphBase/appCatalogs/teamsApps/$catalogId/appDefinitions?requiresReview=$reviewQuery" `
                    -ContentType 'application/zip' -Body $bytes -OutputType Hashtable | Out-Null
            } else {
                # CREATE: first-time publish into the tenant catalog.
                $action = 'create'
                Write-Host '   app not in catalog - creating new entry'
                $created   = Invoke-MgGraphRequest -Method POST `
                    -Uri "$GraphBase/appCatalogs/teamsApps" `
                    -ContentType 'application/zip' -Body $bytes -OutputType Hashtable
                $catalogId = [string](Get-HashValue $created 'id')
            }

            if ([string]::IsNullOrWhiteSpace($catalogId)) {
                # Fall back to re-resolving by externalId if the POST body was empty.
                $appEntry  = Get-CatalogApp -ExternalId $teamsAppId
                if ($appEntry) { $catalogId = [string](Get-HashValue $appEntry 'id') }
            }
            if ([string]::IsNullOrWhiteSpace($catalogId)) { throw 'publish succeeded but no catalog id was returned' }

            $state = Wait-Published -CatalogId $catalogId -TimeoutSeconds $PublishTimeoutSeconds
            $ok = ($state -eq 'published') -or ($RequireReview -and $state -in @('submitted', 'unknown'))
            $marker = if ($ok) { '[ok]' } else { '[!!]' }
            Write-Host "   $marker $agent $action v$mfVersion -> publishingState=$state"

            $results.Add([pscustomobject]@{ Agent = $agent; Action = $action; State = $state; AppId = $catalogId; Ok = $ok })
        } catch {
            Write-Warning "FAIL $agent - $($_.Exception.Message)"
            $results.Add([pscustomobject]@{ Agent = $agent; Action = 'error'; State = $_.Exception.Message; AppId = ''; Ok = $false })
        }
    }
} finally {
    Disconnect-MgGraph -ErrorAction SilentlyContinue | Out-Null
}

Write-Host ''
Write-Host '================ Publish summary ================'
$results | Format-Table Agent, Action, State, AppId -AutoSize | Out-String | Write-Host
$failed = @($results | Where-Object { -not $_.Ok })
if ($failed.Count -gt 0) {
    Write-Host ">> $($failed.Count) agent(s) did NOT reach a published state. Verify in Teams Admin Center > Manage apps." -ForegroundColor Yellow
    exit 1
}
Write-Host '>> All agents published. Verify in Teams Admin Center > Manage apps.' -ForegroundColor Green
exit 0
