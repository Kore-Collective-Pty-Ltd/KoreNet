#Requires -Version 7.0
<#
.SYNOPSIS
  Headless (app-only) publish of all KoreNet fleet agent Teams apps to the org catalog
  and install into a target Team. No interactive sign-in.

.DESCRIPTION
  Uses two app-only (client-credentials) Microsoft Graph tokens pulled from Key Vault:
    - teams-app-uploader-id/secret  -> AppCatalog.ReadWrite.All  (publish to org catalog)
    - teams-client-id/secret        -> TeamsAppInstallation.ReadWriteForTeam.All, Group.Read.All (install into team)
  Includes agents that have their own dedicated bot module (own manifest/app-id),
  not just personas on the shared bot.

.PARAMETER TeamName
  Display name of the target Team (default 'KoreNet Docs').

.PARAMETER Vault
  Key Vault name holding the secrets (default 'koreconfigsa').

.PARAMETER DryRun
  Inventory + plan only; no publish or install calls.

.NOTES
  Doctrine: structured logs w/ correlationId; secrets never printed; per-agent errors captured, loop continues.
#>
[CmdletBinding()]
param(
    [string]$TeamName = 'KoreNet Docs',
    [string]$Vault    = 'koreconfigsa',
    [switch]$UpdateExisting,
    [switch]$DryRun
)

$ErrorActionPreference = 'Stop'
$correlationId = [guid]::NewGuid().ToString()
$root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$manifestRoot = Join-Path $root 'MSTeamsNotification.Module\TeamsAgentManifests'
$stage = Join-Path $env:TEMP "fleet-team-deploy-$([guid]::NewGuid().ToString('N').Substring(0,8))"
New-Item -ItemType Directory -Force -Path $stage | Out-Null

function Write-Log {
    param([string]$Severity, [string]$Message, [hashtable]$Context)
    $entry = [ordered]@{
        timestamp     = (Get-Date).ToUniversalTime().ToString('o')
        severity      = $Severity
        source        = 'Deploy-FleetToTeam-Headless'
        correlationId = $correlationId
        message       = $Message
    }
    if ($Context) { $entry.context = $Context }
    Write-Host ($entry | ConvertTo-Json -Compress -Depth 6)
}

function Get-Secret {
    param([string]$Name)
    $v = az keyvault secret show --vault-name $Vault --name $Name --query value -o tsv 2>$null
    if ([string]::IsNullOrWhiteSpace($v)) { return $null }
    return $v.Trim()
}

function Get-AppOnlyToken {
    param([string]$Tenant, [string]$ClientId, [string]$ClientSecret)
    $body = @{
        client_id     = $ClientId
        client_secret = $ClientSecret
        scope         = 'https://graph.microsoft.com/.default'
        grant_type    = 'client_credentials'
    }
    $resp = Invoke-RestMethod -Method POST -Uri "https://login.microsoftonline.com/$Tenant/oauth2/v2.0/token" -Body $body
    return $resp.access_token
}

# --- Secrets ---
Write-Log INFO "Resolving secrets from vault $Vault" @{ vault = $Vault }
$tenant = Get-Secret 'teams-tenant-id'; if (-not $tenant) { $tenant = Get-Secret 'MicrosoftGraph-TenantId' }
$upId     = Get-Secret 'teams-app-uploader-id'
$upSecret = Get-Secret 'teams-app-uploader-secret'
$tcId     = Get-Secret 'teams-client-id'
$tcSecret = Get-Secret 'teams-client-secret'
if (-not $tenant -or -not $upId -or -not $upSecret -or -not $tcId -or -not $tcSecret) {
    Write-Log CRITICAL "Missing required secret(s)" @{ tenant = [bool]$tenant; uploaderId = [bool]$upId; uploaderSecret = [bool]$upSecret; teamsClientId = [bool]$tcId; teamsClientSecret = [bool]$tcSecret }
    throw "One or more required Key Vault secrets are empty."
}

# --- Tokens ---
$pubTok = Get-AppOnlyToken -Tenant $tenant -ClientId $upId -ClientSecret $upSecret
$pubHdr  = @{ Authorization = "Bearer $pubTok" }
$canInstall = $true
$instTok = $null
try {
    $instTok = Get-AppOnlyToken -Tenant $tenant -ClientId $tcId -ClientSecret $tcSecret
} catch {
    $canInstall = $false
    Write-Log HIGH "Install SP token failed - team install will be skipped" @{ clientId = $tcId; error = $_.Exception.Message }
}
$instHdr = if ($instTok) { @{ Authorization = "Bearer $instTok" } } else { $null }
Write-Log INFO "App-only tokens acquired" @{ publish = [bool]$pubTok; install = [bool]$instTok }

# --- Enumerate manifests ---
$agentDirs = Get-ChildItem $manifestRoot -Directory | Where-Object { Test-Path (Join-Path $_.FullName 'manifest.json') }
Write-Log INFO "Fleet agent manifests discovered" @{ count = $agentDirs.Count }

# --- Current org catalog ---
$catUri = "https://graph.microsoft.com/v1.0/appCatalogs/teamsApps?`$filter=distributionMethod eq 'organization'&`$expand=appDefinitions"
$catalog = (Invoke-RestMethod -Method GET -Uri $catUri -Headers $pubHdr).value
$catByExt = @{}
foreach ($a in $catalog) { if ($a.externalId) { $catByExt[$a.externalId.ToLower()] = $a } }
Write-Log INFO "Org catalog loaded" @{ count = $catalog.Count }

# --- Resolve target team (only if install token is available) ---
$teamId = $null
$installedAppIds = @{}
if ($canInstall) {
    $grpUri = "https://graph.microsoft.com/v1.0/groups?`$filter=displayName eq '$([uri]::EscapeDataString($TeamName).Replace('%20',' '))'&`$select=id,displayName,resourceProvisioningOptions"
    try {
        $groups = (Invoke-RestMethod -Method GET -Uri $grpUri -Headers $instHdr).value
        $team = $groups | Where-Object { $_.resourceProvisioningOptions -contains 'Team' } | Select-Object -First 1
        if (-not $team) { $team = $groups | Select-Object -First 1 }
        if ($team) { $teamId = $team.id }
    } catch {
        Write-Log HIGH "Team lookup failed" @{ team = $TeamName; error = $_.Exception.Message }
    }
    if (-not $teamId) {
        $canInstall = $false
        Write-Log HIGH "Target team not found - install skipped" @{ team = $TeamName }
    } else {
        Write-Log INFO "Target team resolved" @{ team = $TeamName; teamId = $teamId }
        $teamAppsUri = "https://graph.microsoft.com/v1.0/teams/$teamId/installedApps?`$expand=teamsApp"
        $installed = (Invoke-RestMethod -Method GET -Uri $teamAppsUri -Headers $instHdr).value
        foreach ($i in $installed) { if ($i.teamsApp -and $i.teamsApp.id) { $installedAppIds[$i.teamsApp.id] = $true } }
        Write-Log INFO "Team installed-apps loaded" @{ teamId = $teamId; installedCount = $installed.Count }
    }
}

$results = @()

foreach ($dir in ($agentDirs | Sort-Object Name)) {
    $slug = $dir.Name
    $manifestPath = Join-Path $dir.FullName 'manifest.json'
    $colorPath   = Join-Path $dir.FullName 'color.png'
    $outlinePath = Join-Path $dir.FullName 'outline.png'
    $rec = [ordered]@{ slug = $slug; manifestId = $null; hasOwnBot = $false; publish = 'skip'; install = 'skip'; teamsAppId = $null; error = $null }
    try {
        $m = Get-Content $manifestPath -Raw | ConvertFrom-Json
        $rec.manifestId = $m.id
        $rec.hasOwnBot = [bool]($m.bots -and $m.bots.Count -gt 0 -and $m.bots[0].botId)
        if (-not (Test-Path $colorPath) -or -not (Test-Path $outlinePath)) {
            $rec.publish = 'error'; $rec.error = 'missing icon(s)'; $results += [pscustomobject]$rec; continue
        }

        $existing = $catByExt[("" + $m.id).ToLower()]

        # --- Publish (if not already in catalog) ---
        if ($existing) {
            $rec.publish = 'exists'
            $rec.teamsAppId = $existing.id
            if ($UpdateExisting -and -not $DryRun) {
                $zip = Join-Path $stage "$slug-upd.zip"
                if (Test-Path $zip) { Remove-Item $zip -Force }
                $tmpPkg = Join-Path $stage "$slug-upd"
                New-Item -ItemType Directory -Force -Path $tmpPkg | Out-Null
                Copy-Item $manifestPath (Join-Path $tmpPkg 'manifest.json') -Force
                Copy-Item $colorPath    (Join-Path $tmpPkg 'color.png')     -Force
                Copy-Item $outlinePath  (Join-Path $tmpPkg 'outline.png')   -Force
                Compress-Archive -Path (Join-Path $tmpPkg '*') -DestinationPath $zip -Force
                $bytes = [System.IO.File]::ReadAllBytes($zip)
                try {
                    $updUri = "https://graph.microsoft.com/v1.0/appCatalogs/teamsApps/$($existing.id)/appDefinitions?@microsoft.graph.requireReview=false"
                    Invoke-RestMethod -Method POST -Uri $updUri -Headers $pubHdr -Body $bytes -ContentType 'application/zip' | Out-Null
                    $rec.publish = 'updated'
                }
                catch {
                    $detail = $_.ErrorDetails.Message
                    $rec.publish = 'update-error'
                    $rec.error = "update: $($_.Exception.Message) $detail"
                    Write-Log HIGH "Update failed" @{ slug = $slug; status = $_.Exception.Message; detail = $detail }
                }
            }
        }
        elseif ($DryRun) {
            $rec.publish = 'would-publish'
        }
        else {
            $zip = Join-Path $stage "$slug.zip"
            if (Test-Path $zip) { Remove-Item $zip -Force }
            $tmpPkg = Join-Path $stage $slug
            New-Item -ItemType Directory -Force -Path $tmpPkg | Out-Null
            Copy-Item $manifestPath (Join-Path $tmpPkg 'manifest.json') -Force
            Copy-Item $colorPath    (Join-Path $tmpPkg 'color.png')     -Force
            Copy-Item $outlinePath  (Join-Path $tmpPkg 'outline.png')   -Force
            Compress-Archive -Path (Join-Path $tmpPkg '*') -DestinationPath $zip -Force
            $bytes = [System.IO.File]::ReadAllBytes($zip)
            try {
                $pub = Invoke-RestMethod -Method POST -Uri 'https://graph.microsoft.com/v1.0/appCatalogs/teamsApps' -Headers $pubHdr -Body $bytes -ContentType 'application/zip'
                $rec.publish = 'published'
                $rec.teamsAppId = $pub.id
                $catByExt[("" + $m.id).ToLower()] = $pub
            }
            catch {
                $detail = $_.ErrorDetails.Message
                $rec.publish = 'error'
                $rec.error = "publish: $($_.Exception.Message) $detail"
                Write-Log HIGH "Publish failed" @{ slug = $slug; status = $_.Exception.Message; detail = $detail }
                $results += [pscustomobject]$rec; continue
            }
        }

        # --- Install into team (if we have a teamsAppId and it's not installed) ---
        if (-not $canInstall) {
            $rec.install = 'install-token-unavailable'
        }
        elseif (-not $rec.teamsAppId) {
            $rec.install = 'no-app-id'
        }
        elseif ($installedAppIds[$rec.teamsAppId]) {
            $rec.install = 'already-installed'
        }
        elseif ($DryRun) {
            $rec.install = 'would-install'
        }
        else {
            $body = @{ 'teamsApp@odata.bind' = "https://graph.microsoft.com/v1.0/appCatalogs/teamsApps/$($rec.teamsAppId)" } | ConvertTo-Json
            try {
                Invoke-RestMethod -Method POST -Uri "https://graph.microsoft.com/v1.0/teams/$teamId/installedApps" -Headers $instHdr -Body $body -ContentType 'application/json' | Out-Null
                $rec.install = 'installed'
                $installedAppIds[$rec.teamsAppId] = $true
            }
            catch {
                $detail = $_.ErrorDetails.Message
                if ($detail -match 'already installed|Conflict' -or $_.Exception.Message -match '409') {
                    $rec.install = 'already-installed'
                }
                else {
                    $rec.install = 'error'
                    $rec.error = "install: $($_.Exception.Message) $detail"
                    Write-Log HIGH "Install failed" @{ slug = $slug; status = $_.Exception.Message; detail = $detail }
                }
            }
        }
    }
    catch {
        $rec.error = $_.Exception.Message
        Write-Log HIGH "Agent processing error" @{ slug = $slug; error = $_.Exception.Message }
    }
    $results += [pscustomobject]$rec
}

Write-Host "`n=== FLEET -> TEAM DEPLOY SUMMARY (team=$TeamName, dryRun=$DryRun) ==="
$results | Format-Table slug, hasOwnBot, publish, install, @{n='teamsAppId';e={ if($_.teamsAppId){ $_.teamsAppId.Substring(0,8) } }}, error -AutoSize

$byPub = $results | Group-Object publish | ForEach-Object { "$($_.Name)=$($_.Count)" }
$byInst = $results | Group-Object install | ForEach-Object { "$($_.Name)=$($_.Count)" }
Write-Log INFO "Deploy complete" @{ agents = $results.Count; publish = ($byPub -join ','); install = ($byInst -join ','); ownBot = (($results | Where-Object hasOwnBot).Count) }
Write-Host "publish: $($byPub -join '  ')"
Write-Host "install: $($byInst -join '  ')"

Remove-Item $stage -Recurse -Force -ErrorAction SilentlyContinue
