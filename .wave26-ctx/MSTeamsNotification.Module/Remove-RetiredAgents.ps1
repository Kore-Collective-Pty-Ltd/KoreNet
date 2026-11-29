<#
.SYNOPSIS
    Retires the merged/duplicate KoreNet Copilot+Teams agents so they disappear
    for every user - both the tenant catalog entry AND every per-user / per-team
    installation - leaving only benjii-prime as the latest surviving agent.

.DESCRIPTION
    Per the AGENTS.md merge doctrine, `benjii` and `general-benjii` are merged
    into `benjii-prime` and MUST NOT exist as standalone catalog apps or remain
    installed for any user. Deleting only the catalog entry is NOT enough: an
    app already installed in a user's Teams/Copilot personal scope (or in a team)
    keeps showing until the installation itself is removed. This script:

      1. Signs in interactively (delegated) - reuses an existing Connect-MgGraph
         session if one is already active. Requires AppCatalog.ReadWrite.All plus
         the installation + directory read scopes (see .NOTES).
      2. For each retired agent (default: benjii, general-benjii): resolves the
         app in the tenant catalog by externalId (manifest.json 'id') to get its
         teamsApp id.
      3. Uninstalls that app from EVERY user's personal scope
         (/users/{id}/teamwork/installedApps) and EVERY team
         (/teams/{id}/installedApps), so it is gone from all users' Copilot and
         Teams - not just the catalogue. Skip with -SkipUninstall.
      4. DELETEs the catalog entry (Teams + Copilot declarative agent) so no new
         installs are possible.
      5. Optionally (-CleanLocal) removes the retired agents' source manifest
         dirs, production ZIPs and Teams app packages, and prunes every
         production ZIP whose version != -KeepVersion so only the current
         version remains on disk (no stale duplicates).

    Uninstall + DELETE are destructive but explicitly requested. The script
    never touches benjii-prime.

.NOTES
    Requires: Microsoft.Graph.Authentication, Teams App Admin / Global Admin.

    Tenant-wide uninstall from OTHER users/teams needs APPLICATION permissions,
    so it uses app-only (client-credential) auth. Reuses the module's existing
    Graph app creds: env TEAMS_GRAPH_TENANT_ID / TEAMS_GRAPH_CLIENT_ID /
    TEAMS_GRAPH_CLIENT_SECRET (or the -TenantId / -ClientId / -ClientSecret
    params). That app registration MUST have these APPLICATION permissions with
    admin consent granted:
      AppCatalog.ReadWrite.All, TeamsAppInstallation.ReadWriteForUser.All,
      TeamsAppInstallation.ReadWriteForTeam.All, User.Read.All, Group.Read.All.

    Delegated (interactive) sign-in CANNOT uninstall an app from other users -
    that scope set does not exist as delegated. So -DeviceCode / interactive is
    only used as a fallback for the catalog delete (+ -SkipUninstall), never for
    the tenant-wide per-user uninstall.
    Run:  # tenant-wide (app-only creds from env), preview first:
          .\Remove-RetiredAgents.ps1 -WhatIf
          .\Remove-RetiredAgents.ps1
          # explicit app creds:
          .\Remove-RetiredAgents.ps1 -TenantId <t> -ClientId <c> -ClientSecret <s>
          # catalog-only via interactive admin:
          .\Remove-RetiredAgents.ps1 -DeviceCode -SkipUninstall
#>

[CmdletBinding(SupportsShouldProcess)]
param(
    [string[]]$RetiredAgents = @('benjii', 'general-benjii'),
    [string]$KeepVersion = '100.1.1',
    [switch]$DeviceCode,
    [switch]$CleanLocal,
    [switch]$SkipUninstall,
    [string]$TenantId    = $env:TEAMS_GRAPH_TENANT_ID,
    [string]$ClientId    = $env:TEAMS_GRAPH_CLIENT_ID,
    [string]$ClientSecret = $env:TEAMS_GRAPH_CLIENT_SECRET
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
    $haveAppCreds = $TenantId -and $ClientId -and $ClientSecret

    # Tenant-wide uninstall (touching OTHER users/teams) requires app-only auth.
    if (-not $SkipUninstall -and -not $haveAppCreds) {
        Write-Warning ('No app-only Graph creds (TEAMS_GRAPH_TENANT_ID / _CLIENT_ID / ' +
            '_CLIENT_SECRET). Interactive/delegated sign-in CANNOT uninstall from other ' +
            'users - forcing -SkipUninstall (catalog delete only). Supply app creds or ' +
            '-TenantId/-ClientId/-ClientSecret for full tenant-wide removal.')
        $script:SkipUninstall = $true
    }

    $ctx = $null
    try { $ctx = Get-MgContext } catch { $ctx = $null }

    if (-not $SkipUninstall -and $haveAppCreds) {
        # App-only (client credential) - application permissions from the app grant.
        if ($ctx -and $ctx.AuthType -eq 'AppOnly' -and $ctx.ClientId -eq $ClientId) {
            Write-Host "   Reusing app-only Graph session (clientId=$ClientId)"
            $script:GraphAuthMode = 'AppOnly'
            return
        }
        Write-Host ">> Connecting to Microsoft Graph (app-only, clientId=$ClientId)..."
        $sec = ConvertTo-SecureString $ClientSecret -AsPlainText -Force
        $cred = New-Object System.Management.Automation.PSCredential($ClientId, $sec)
        Connect-MgGraph -TenantId $TenantId -ClientSecretCredential $cred -NoWelcome | Out-Null
        $ctx = Get-MgContext
        if (-not $ctx -or $ctx.AuthType -ne 'AppOnly') { throw 'App-only Graph sign-in failed.' }
        Write-Host "   Connected app-only (clientId=$ClientId, tenant=$TenantId)"
        $script:GraphAuthMode = 'AppOnly'
        return
    }

    # Catalog-only via delegated interactive admin sign-in.
    $scopes = @('AppCatalog.ReadWrite.All')
    if ($ctx -and $ctx.Account -and (@($ctx.Scopes) -contains 'AppCatalog.ReadWrite.All')) {
        Write-Host "   Reusing Graph session ($($ctx.Account))"
        $script:GraphAuthMode = 'Delegated'
        return
    }
    Write-Host '>> Connecting to Microsoft Graph (interactive admin sign-in, catalog-only)...'
    if ($UseDeviceCode) { Connect-MgGraph -Scopes $scopes -UseDeviceCode -NoWelcome | Out-Null }
    else { Connect-MgGraph -Scopes $scopes -NoWelcome | Out-Null }
    $ctx = Get-MgContext
    if (-not $ctx -or -not $ctx.Account) { throw 'Graph sign-in failed.' }
    if (@($ctx.Scopes) -notcontains 'AppCatalog.ReadWrite.All') {
        throw "Signed in as $($ctx.Account) but AppCatalog.ReadWrite.All not granted."
    }
    Write-Host "   Signed in as $($ctx.Account)"
    $script:GraphAuthMode = 'Delegated'
}

function Invoke-GraphPaged {
    # Enumerate a collection endpoint, following @odata.nextLink, returning all items.
    param([Parameter(Mandatory)][string]$Uri)
    $all = @()
    $next = $Uri
    while ($next) {
        $resp = Invoke-MgGraphRequest -Method GET -Uri $next -OutputType Hashtable
        $all += @(Get-HashValue $resp 'value')
        $next = Get-HashValue $resp '@odata.nextLink'
    }
    return $all
}

function Get-CatalogApp {
    param([Parameter(Mandatory)][string]$ExternalId)
    $uri = "$GraphBase/appCatalogs/teamsApps?`$filter=externalId eq '$ExternalId'"
    $resp = Invoke-MgGraphRequest -Method GET -Uri $uri -OutputType Hashtable
    $items = @(Get-HashValue $resp 'value')
    if ($items.Count -gt 0) { return $items[0] }
    return $null
}

function Remove-AppFromAllUsers {
    # Uninstall a Teams/Copilot app from every user's personal scope.
    param([Parameter(Mandatory)][string]$TeamsAppId, [Parameter(Mandatory)][string]$Agent)
    $removed = 0; $failed = 0
    $users = Invoke-GraphPaged -Uri "$GraphBase/users?`$select=id,userPrincipalName&`$top=999"
    Write-Host "   scanning $($users.Count) user(s) for $Agent installations..."
    foreach ($u in $users) {
        $uid = Get-HashValue $u 'id'
        $upn = Get-HashValue $u 'userPrincipalName'
        if (-not $uid) { continue }
        $instUri = "$GraphBase/users/$uid/teamwork/installedApps?`$expand=teamsApp&`$filter=teamsApp/id eq '$TeamsAppId'"
        try { $installs = Invoke-GraphPaged -Uri $instUri }
        catch { continue }   # some users (guests/unlicensed) 404 on teamwork; skip quietly
        foreach ($inst in $installs) {
            $instId = Get-HashValue $inst 'id'
            if (-not $instId) { continue }
            if ($PSCmdlet.ShouldProcess("$upn", "Uninstall $Agent")) {
                try {
                    Invoke-MgGraphRequest -Method DELETE -Uri "$GraphBase/users/$uid/teamwork/installedApps/$instId" | Out-Null
                    $removed++
                    Write-Host "     [ok] uninstalled from user $upn"
                } catch {
                    $failed++
                    Write-Warning "     FAIL uninstall from user ${upn}: $($_.Exception.Message)"
                }
            }
        }
    }
    return [PSCustomObject]@{ Removed = $removed; Failed = $failed }
}

function Remove-AppFromAllTeams {
    # Uninstall a Teams/Copilot app from every team.
    param([Parameter(Mandatory)][string]$TeamsAppId, [Parameter(Mandatory)][string]$Agent)
    $removed = 0; $failed = 0
    # Enumerate teams via unified groups with the Team resourceProvisioningOption.
    $teams = Invoke-GraphPaged -Uri "$GraphBase/groups?`$filter=resourceProvisioningOptions/Any(x:x eq 'Team')&`$select=id,displayName&`$top=999"
    Write-Host "   scanning $($teams.Count) team(s) for $Agent installations..."
    foreach ($t in $teams) {
        $tid = Get-HashValue $t 'id'
        $name = Get-HashValue $t 'displayName'
        if (-not $tid) { continue }
        $instUri = "$GraphBase/teams/$tid/installedApps?`$expand=teamsApp&`$filter=teamsApp/id eq '$TeamsAppId'"
        try { $installs = Invoke-GraphPaged -Uri $instUri }
        catch { continue }
        foreach ($inst in $installs) {
            $instId = Get-HashValue $inst 'id'
            if (-not $instId) { continue }
            if ($PSCmdlet.ShouldProcess("$name", "Uninstall $Agent")) {
                try {
                    Invoke-MgGraphRequest -Method DELETE -Uri "$GraphBase/teams/$tid/installedApps/$instId" | Out-Null
                    $removed++
                    Write-Host "     [ok] uninstalled from team $name"
                } catch {
                    $failed++
                    Write-Warning "     FAIL uninstall from team ${name}: $($_.Exception.Message)"
                }
            }
        }
    }
    return [PSCustomObject]@{ Removed = $removed; Failed = $failed }
}

# ---------------------------------------------------------------------------
# 1) Uninstall retired agents from all users/teams, then delete from catalog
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

    # 1a) Uninstall from every user + every team while the app is still resolvable.
    if (-not $SkipUninstall) {
        Write-Host ">> Uninstalling $agent from all users and teams (teamsAppId=$catalogId)..."
        $u = Remove-AppFromAllUsers -TeamsAppId $catalogId -Agent $agent
        $t = Remove-AppFromAllTeams -TeamsAppId $catalogId -Agent $agent
        Write-Host ("   uninstalled: users={0} (fail {1}), teams={2} (fail {3})" -f $u.Removed, $u.Failed, $t.Removed, $t.Failed)
        $results += [PSCustomObject]@{
            Agent  = $agent
            Action = 'uninstalled'
            Detail = "users=$($u.Removed)/fail=$($u.Failed) teams=$($t.Removed)/fail=$($t.Failed)"
        }
    }

    # 1b) Delete the catalog entry so no new installs are possible.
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
