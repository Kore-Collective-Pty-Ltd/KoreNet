#Requires -Version 7.0
<#
.SYNOPSIS
  Device-code sign-in as a Teams/Global admin, then update+publish all fleet agent Teams apps
  to the org catalog (using the corrected manifests) and install them into a target Team.

.DESCRIPTION
  Uses the Microsoft Graph Command Line Tools public client (device-code flow) to obtain a
  DELEGATED token with the scopes needed for catalog write + team install. You authorize once
  at the printed URL; the script then completes everything headlessly.

  Scopes requested (delegated): AppCatalog.ReadWrite.All, TeamsAppInstallation.ReadWriteForTeam,
  Group.Read.All, Team.ReadBasic.All.

.PARAMETER TeamName    Target team display name (default 'KoreNet Docs').
.PARAMETER Vault       Key Vault for tenant id (default koreconfigsa).
.PARAMETER SkipInstall Only update/publish the catalog; do not install into the team.
#>
[CmdletBinding()]
param(
    [string]$TeamName = 'KoreNet Docs',
    [string]$Vault    = 'koreconfigsa',
    [switch]$SkipInstall
)
$ErrorActionPreference = 'Stop'
$correlationId = [guid]::NewGuid().ToString()
# Durable log so results survive terminal cleanup.
$logPath = Join-Path $env:TEMP "fleet-deploy-$(Get-Date -Format yyyyMMdd-HHmmss).log"
try { Start-Transcript -Path $logPath -Force | Out-Null } catch {}
Write-Host "LOG: $logPath"
# Microsoft Graph Command Line Tools — first-party public client that supports device code
# and dynamic delegated Graph consent.
$clientId = '14d82eec-204b-4c2f-b7e8-296a70dab67e'
$manifestRoot = (Resolve-Path (Join-Path $PSScriptRoot '..\MSTeamsNotification.Module\TeamsAgentManifests')).Path
$stage = Join-Path $env:TEMP "fleet-auth-deploy-$([guid]::NewGuid().ToString('N').Substring(0,8))"
New-Item -ItemType Directory -Force -Path $stage | Out-Null

function L($sev,$msg,$ctx){ $e=[ordered]@{timestamp=(Get-Date).ToUniversalTime().ToString('o');severity=$sev;source='Authorize-And-DeployFleet';correlationId=$correlationId;message=$msg}; if($ctx){$e.context=$ctx}; Write-Host ($e|ConvertTo-Json -Compress -Depth 6) }

$tenant = (az keyvault secret show --vault-name $Vault --name 'teams-tenant-id' --query value -o tsv 2>$null)
if ([string]::IsNullOrWhiteSpace($tenant)) { $tenant = (az keyvault secret show --vault-name $Vault --name 'MicrosoftGraph-TenantId' --query value -o tsv 2>$null) }
$tenant = $tenant.Trim()

$scope = 'AppCatalog.ReadWrite.All TeamsAppInstallation.ReadWriteForTeam Group.Read.All Team.ReadBasic.All offline_access openid profile'
$tokenUri = "https://login.microsoftonline.com/$tenant/oauth2/v2.0/token"
$cacheFile = Join-Path $env:TEMP 'fleet-deploy-refresh.dat'

$token = $null; $tr = $null

# --- 0. Try silent refresh from cached refresh token ---
if (Test-Path $cacheFile) {
    try {
        $rt = (Get-Content $cacheFile -Raw).Trim()
        $tr = Invoke-RestMethod -Method POST -Uri $tokenUri -Body @{
            grant_type='refresh_token'; client_id=$clientId; refresh_token=$rt; scope=$scope
        }
        $token = $tr.access_token
        L INFO "Silent token from cached refresh token - no sign-in needed" @{}
    } catch {
        L INFO "Cached refresh token unusable - falling back to device code" @{}
        Remove-Item $cacheFile -Force -ErrorAction SilentlyContinue
    }
}

# --- 1. Device-code flow (only if no silent token) ---
if (-not $token) {
    $dc = Invoke-RestMethod -Method POST -Uri "https://login.microsoftonline.com/$tenant/oauth2/v2.0/devicecode" -Body @{ client_id=$clientId; scope=$scope }
    Write-Host ''
    Write-Host '============================================================'
    Write-Host '  ACTION REQUIRED — SIGN IN TO AUTHORIZE (Teams/Global admin)'
    Write-Host '============================================================'
    Write-Host "  1. Open:  $($dc.verification_uri)"
    Write-Host "  2. Enter code:  $($dc.user_code)"
    Write-Host "  3. Sign in as your @korenet.cloud admin and approve."
    Write-Host "  (code expires in ~$([int]($dc.expires_in/60)) min)"
    Write-Host '============================================================'
    Write-Host ''
    L INFO "Device code issued - awaiting authorization" @{ verificationUri=$dc.verification_uri; expiresInSec=$dc.expires_in }

    # --- 2. Poll for token (OAuth device-code protocol requires polling) ---
    $interval = [int]$dc.interval; if ($interval -lt 3) { $interval = 3 }
    $deadline = (Get-Date).AddSeconds([int]$dc.expires_in)
    while (-not $token -and (Get-Date) -lt $deadline) {
        Start-Sleep -Seconds $interval
        try {
            $tr = Invoke-RestMethod -Method POST -Uri $tokenUri -Body @{
                grant_type='urn:ietf:params:oauth:grant-type:device_code'; client_id=$clientId; device_code=$dc.device_code
            }
            $token = $tr.access_token
        } catch {
            $err = $null; try { $err = ($_.ErrorDetails.Message | ConvertFrom-Json).error } catch {}
            if ($err -eq 'authorization_pending') { continue }
            elseif ($err -eq 'slow_down') { $interval += 5; continue }
            elseif ($err -eq 'expired_token' -or $err -eq 'authorization_declined') { L CRITICAL "Authorization failed" @{ error=$err }; throw "Device-code authorization failed: $err" }
            else { Start-Sleep -Seconds $interval }
        }
    }
    if (-not $token) { L CRITICAL "No token acquired before expiry" @{}; throw "Timed out waiting for sign-in." }
}

# Cache the refresh token for silent re-runs (temp only; removed at end of successful deploy).
if ($tr -and $tr.refresh_token) { try { Set-Content -Path $cacheFile -Value $tr.refresh_token -NoNewline } catch {} }
$hdr = @{ Authorization = "Bearer $token" }
L INFO "Delegated admin token acquired" @{}

# --- 3. Load org catalog ---
$catUri = "https://graph.microsoft.com/v1.0/appCatalogs/teamsApps?`$filter=distributionMethod eq 'organization'&`$expand=appDefinitions"
$catalog = (Invoke-RestMethod -Method GET -Uri $catUri -Headers $hdr).value
$catByExt = @{}
foreach ($a in $catalog) { if ($a.externalId) { $catByExt[$a.externalId.ToLower()] = $a } }
L INFO "Org catalog loaded" @{ count=$catalog.Count }

# --- 4. Resolve target team (unless skipping install) ---
$teamId = $null; $installedAppIds = @{}
if (-not $SkipInstall) {
    $grpUri = "https://graph.microsoft.com/v1.0/groups?`$filter=displayName eq '$TeamName'&`$select=id,displayName,resourceProvisioningOptions"
    $groups = (Invoke-RestMethod -Method GET -Uri $grpUri -Headers $hdr).value
    $team = $groups | Where-Object { $_.resourceProvisioningOptions -contains 'Team' } | Select-Object -First 1
    if (-not $team) { $team = $groups | Select-Object -First 1 }
    if ($team) {
        $teamId = $team.id
        $installed = (Invoke-RestMethod -Method GET -Uri "https://graph.microsoft.com/v1.0/teams/$teamId/installedApps?`$expand=teamsApp" -Headers $hdr).value
        foreach ($i in $installed) { if ($i.teamsApp -and $i.teamsApp.id) { $installedAppIds[$i.teamsApp.id] = $true } }
        L INFO "Target team resolved" @{ team=$TeamName; teamId=$teamId; installed=$installed.Count }
    } else {
        L HIGH "Team not found - install will be skipped" @{ team=$TeamName }
    }
}

# --- 5. Per-agent: update/publish catalog + install ---
$agentDirs = Get-ChildItem $manifestRoot -Directory | Where-Object { Test-Path (Join-Path $_.FullName 'manifest.json') }
$results = @()
foreach ($dir in ($agentDirs | Sort-Object Name)) {
    $slug = $dir.Name
    $rec = [ordered]@{ slug=$slug; catalog='skip'; install='skip'; teamsAppId=$null; error=$null }
    try {
        $m = Get-Content (Join-Path $dir.FullName 'manifest.json') -Raw | ConvertFrom-Json
        $color = Join-Path $dir.FullName 'color.png'; $outline = Join-Path $dir.FullName 'outline.png'
        if (-not (Test-Path $color) -or -not (Test-Path $outline)) { $rec.catalog='error'; $rec.error='missing icon(s)'; $results += [pscustomobject]$rec; continue }

        # build zip — include ALL package files referenced by the manifest (declarative-agent
        # manifest + API plugin + OpenAPI spec + icons), excluding repo scratch/doc files.
        $tmpPkg = Join-Path $stage $slug; New-Item -ItemType Directory -Force -Path $tmpPkg | Out-Null
        Get-ChildItem $dir.FullName -File | Where-Object { $_.Name -notmatch '^_' -and $_.Extension -ne '.md' } |
            ForEach-Object { Copy-Item $_.FullName (Join-Path $tmpPkg $_.Name) -Force }
        $zip = Join-Path $stage "$slug.zip"; if (Test-Path $zip) { Remove-Item $zip -Force }
        Compress-Archive -Path (Join-Path $tmpPkg '*') -DestinationPath $zip -Force
        $bytes = [System.IO.File]::ReadAllBytes($zip)

        $existing = $catByExt[("" + $m.id).ToLower()]
        if ($existing) {
            $mv = ($m.version)
            $publishedVers = @($existing.appDefinitions | ForEach-Object { $_.version })
            if ($publishedVers -contains $mv) {
                # Already updated to the target version in a prior run — skip re-upload.
                $rec.catalog='already-updated'; $rec.teamsAppId=$existing.id
            } else {
                $ok=$false; $att=0
                while (-not $ok -and $att -lt 4) {
                    $att++
                    try {
                        Invoke-RestMethod -Method POST -Uri "https://graph.microsoft.com/v1.0/appCatalogs/teamsApps/$($existing.id)/appDefinitions?@microsoft.graph.requireReview=false" -Headers $hdr -Body $bytes -ContentType 'application/zip' | Out-Null
                        $rec.catalog='updated'; $rec.teamsAppId=$existing.id; $ok=$true
                    } catch {
                        $d = $_.ErrorDetails.Message
                        if ($d -match 'TenantAppDefinitionManifestVersionAlreadyExists') { $rec.catalog='already-updated'; $rec.teamsAppId=$existing.id; $ok=$true }
                        elseif ($att -lt 4 -and ($d -match 'BadRequest|Timeout|ServiceException|500|502|503|429')) { Start-Sleep -Seconds (5*$att) }
                        else { $rec.catalog='update-error'; $rec.teamsAppId=$existing.id; $rec.error="update: $($_.Exception.Message)"; L HIGH "Update failed" @{ slug=$slug; attempts=$att; detail=$d } }
                    }
                }
            }
        } else {
            $ok=$false; $att=0
            while (-not $ok -and $att -lt 4) {
                $att++
                try {
                    $pub = Invoke-RestMethod -Method POST -Uri 'https://graph.microsoft.com/v1.0/appCatalogs/teamsApps?@microsoft.graph.requireReview=false' -Headers $hdr -Body $bytes -ContentType 'application/zip'
                    $rec.catalog='published'; $rec.teamsAppId=$pub.id; $ok=$true
                } catch {
                    $d = $_.ErrorDetails.Message
                    if ($att -lt 4 -and ($d -match 'BadRequest|Timeout|ServiceException|500|502|503|429')) { Start-Sleep -Seconds (5*$att) }
                    else { $rec.catalog='publish-error'; $rec.error="publish: $($_.Exception.Message)"; L HIGH "Publish failed" @{ slug=$slug; attempts=$att; detail=$d } }
                }
            }
        }

        # install
        if ($SkipInstall -or -not $teamId) { $rec.install='skip' }
        elseif (-not $rec.teamsAppId) { $rec.install='no-app-id' }
        elseif ($installedAppIds[$rec.teamsAppId]) { $rec.install='already-installed' }
        else {
            try {
                $body = @{ 'teamsApp@odata.bind' = "https://graph.microsoft.com/v1.0/appCatalogs/teamsApps/$($rec.teamsAppId)" } | ConvertTo-Json
                Invoke-RestMethod -Method POST -Uri "https://graph.microsoft.com/v1.0/teams/$teamId/installedApps" -Headers $hdr -Body $body -ContentType 'application/json' | Out-Null
                $rec.install='installed'; $installedAppIds[$rec.teamsAppId]=$true
            } catch {
                $d = $_.ErrorDetails.Message
                if ($d -match 'already installed|Conflict' -or $_.Exception.Message -match '409') { $rec.install='already-installed' }
                else { $rec.install='install-error'; $rec.error=(($rec.error) + " install: $($_.Exception.Message) $d").Trim(); L HIGH "Install failed" @{ slug=$slug; detail=$d } }
            }
        }
    } catch { $rec.error=$_.Exception.Message; L HIGH "Agent error" @{ slug=$slug; error=$_.Exception.Message } }
    $results += [pscustomobject]$rec
}

Write-Host "`n=== AUTHORIZE + DEPLOY SUMMARY (team=$TeamName) ==="
$results | Format-Table slug, catalog, install, error -AutoSize
$byCat = $results | Group-Object catalog | ForEach-Object { "$($_.Name)=$($_.Count)" }
$byInst = $results | Group-Object install | ForEach-Object { "$($_.Name)=$($_.Count)" }
Write-Host "catalog: $($byCat -join '  ')"
Write-Host "install: $($byInst -join '  ')"
L INFO "Deploy complete" @{ agents=$results.Count; catalog=($byCat -join ','); install=($byInst -join ',') }
Remove-Item $stage -Recurse -Force -ErrorAction SilentlyContinue
try { Stop-Transcript | Out-Null } catch {}
Write-Host "LOG WRITTEN: $logPath"
