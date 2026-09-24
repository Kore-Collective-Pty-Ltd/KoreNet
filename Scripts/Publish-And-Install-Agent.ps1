#Requires -Version 7.0
<#
.SYNOPSIS
  Targeted publish (to org catalog) + install (into target Team) for a single fleet agent.
  Used to recover an agent whose catalog publish failed during the full deploy
  (e.g. transient "Copilot GPT profile update failed" / RAI classifier hiccup).

  Auth: silent refresh-token from the deploy cache (%TEMP%\fleet-deploy-refresh.dat).
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$Slug,
    [string]$TeamName = 'KoreNet Docs',
    [string]$Vault    = 'koreconfigsa',
    [int]$MaxAttempts = 6,
    # Publish as a bot-only Teams app: strips the copilotAgents (declarative agent) block
    # and excludes the declarative-agent-manifest.json from the package (in the staged copy
    # only - source files are never modified). Used when the declarative Copilot content is
    # rejected by the Teams RAI classifier so the agent can still be installed as a bot.
    [switch]$BotOnly
)
$ErrorActionPreference = 'Stop'
$correlationId = [guid]::NewGuid().ToString()
$logPath = Join-Path $env:TEMP "fleet-single-$(Get-Date -Format yyyyMMdd-HHmmss).log"
try { Start-Transcript -Path $logPath -Force | Out-Null } catch {}
Write-Host "LOG: $logPath"
function L($sev,$msg,$ctx){ $e=[ordered]@{timestamp=(Get-Date).ToUniversalTime().ToString('o');severity=$sev;source='Publish-And-Install-Agent';correlationId=$correlationId;message=$msg}; if($ctx){$e.context=$ctx}; Write-Host ($e|ConvertTo-Json -Compress -Depth 6) }

$clientId  = '14d82eec-204b-4c2f-b7e8-296a70dab67e'
$manifestRoot = (Resolve-Path (Join-Path $PSScriptRoot '..\MSTeamsNotification.Module\TeamsAgentManifests')).Path
$cacheFile = Join-Path $env:TEMP 'fleet-deploy-refresh.dat'
$scope = 'AppCatalog.ReadWrite.All TeamsAppInstallation.ReadWriteForTeam Group.Read.All Team.ReadBasic.All offline_access openid profile'
$stage = Join-Path $env:TEMP "fleet-single-$([guid]::NewGuid().ToString('N').Substring(0,8))"
New-Item -ItemType Directory -Force -Path $stage | Out-Null

$tenant = (az keyvault secret show --vault-name $Vault --name 'teams-tenant-id' --query value -o tsv 2>$null)
if ([string]::IsNullOrWhiteSpace($tenant)) { $tenant = (az keyvault secret show --vault-name $Vault --name 'MicrosoftGraph-TenantId' --query value -o tsv 2>$null) }
$tenant = $tenant.Trim()
$tokenUri = "https://login.microsoftonline.com/$tenant/oauth2/v2.0/token"

if (-not (Test-Path $cacheFile)) { L CRITICAL "No cached refresh token" @{}; throw "No token cache." }
$rt = (Get-Content $cacheFile -Raw).Trim()
$tr = Invoke-RestMethod -Method POST -Uri $tokenUri -Body @{ grant_type='refresh_token'; client_id=$clientId; refresh_token=$rt; scope=$scope }
$token = $tr.access_token
if ($tr.refresh_token) { try { Set-Content -Path $cacheFile -Value $tr.refresh_token -NoNewline } catch {} }
$hdr = @{ Authorization = "Bearer $token" }
L INFO "Silent token acquired" @{}

# Resolve team
$grpUri = "https://graph.microsoft.com/v1.0/groups?`$filter=displayName eq '$TeamName'&`$select=id,displayName,resourceProvisioningOptions"
$groups = (Invoke-RestMethod -Method GET -Uri $grpUri -Headers $hdr).value
$team = $groups | Where-Object { $_.resourceProvisioningOptions -contains 'Team' } | Select-Object -First 1
if (-not $team) { $team = $groups | Select-Object -First 1 }
$teamId = $team.id
$installed = (Invoke-RestMethod -Method GET -Uri "https://graph.microsoft.com/v1.0/teams/$teamId/installedApps?`$expand=teamsApp" -Headers $hdr).value
$installedAppIds = @{}; foreach ($i in $installed) { if ($i.teamsApp -and $i.teamsApp.id) { $installedAppIds[$i.teamsApp.id] = $true } }
L INFO "Target team resolved" @{ team=$TeamName; teamId=$teamId; installed=$installed.Count }

# Load catalog
$catUri = "https://graph.microsoft.com/v1.0/appCatalogs/teamsApps?`$filter=distributionMethod eq 'organization'&`$expand=appDefinitions"
$catalog = (Invoke-RestMethod -Method GET -Uri $catUri -Headers $hdr).value
$catByExt = @{}; foreach ($a in $catalog) { if ($a.externalId) { $catByExt[$a.externalId.ToLower()] = $a } }
L INFO "Org catalog loaded" @{ count=$catalog.Count }

# Build zip
$dir = Join-Path $manifestRoot $Slug
$m = Get-Content (Join-Path $dir 'manifest.json') -Raw | ConvertFrom-Json
$tmpPkg = Join-Path $stage $Slug; New-Item -ItemType Directory -Force -Path $tmpPkg | Out-Null
$declFile = $null
if ($BotOnly -and $m.PSObject.Properties['copilotAgents'] -and $m.copilotAgents.declarativeAgents) {
    # capture referenced declarative file names so we can exclude them from the package
    $declFile = @($m.copilotAgents.declarativeAgents | ForEach-Object { $_.file })
    $m.PSObject.Properties.Remove('copilotAgents')
    L INFO "Bot-only mode - stripped copilotAgents (declarative RAI bypass)" @{ slug=$Slug; excluded=($declFile -join ',') }
}
Get-ChildItem $dir -File | Where-Object { $_.Name -notmatch '^_' -and $_.Extension -ne '.md' -and ($declFile -notcontains $_.Name) } |
    ForEach-Object { Copy-Item $_.FullName (Join-Path $tmpPkg $_.Name) -Force }
if ($BotOnly) {
    # write the mutated (copilotAgents-stripped) manifest into the staged package
    ($m | ConvertTo-Json -Depth 40) | Set-Content -Path (Join-Path $tmpPkg 'manifest.json') -Encoding UTF8
}
$zip = Join-Path $stage "$Slug.zip"; if (Test-Path $zip) { Remove-Item $zip -Force }
Compress-Archive -Path (Join-Path $tmpPkg '*') -DestinationPath $zip -Force
$bytes = [System.IO.File]::ReadAllBytes($zip)

# Publish (update if already in catalog, else create) with retry
$existing = $catByExt[("" + $m.id).ToLower()]
$appId = $null; $catState='skip'
$ok=$false; $att=0
while (-not $ok -and $att -lt $MaxAttempts) {
    $att++
    try {
        if ($existing) {
            Invoke-RestMethod -Method POST -Uri "https://graph.microsoft.com/v1.0/appCatalogs/teamsApps/$($existing.id)/appDefinitions?@microsoft.graph.requireReview=false" -Headers $hdr -Body $bytes -ContentType 'application/zip' | Out-Null
            $appId=$existing.id; $catState='updated'; $ok=$true
        } else {
            $pub = Invoke-RestMethod -Method POST -Uri 'https://graph.microsoft.com/v1.0/appCatalogs/teamsApps?@microsoft.graph.requireReview=false' -Headers $hdr -Body $bytes -ContentType 'application/zip'
            $appId=$pub.id; $catState='published'; $ok=$true
        }
    } catch {
        $d = $_.ErrorDetails.Message
        if ($d -match 'TenantAppDefinitionManifestVersionAlreadyExists') { $appId=$existing.id; $catState='already-updated'; $ok=$true }
        elseif ($att -lt $MaxAttempts) { $wait=8*$att; L INFO "Publish transient - backing off" @{ slug=$Slug; attempt=$att; waitSec=$wait; detail=$d }; Start-Sleep -Seconds $wait }
        else { $catState='publish-error'; L HIGH "Publish failed" @{ slug=$Slug; attempts=$att; detail=$d } }
    }
}
L INFO "Catalog result" @{ slug=$Slug; state=$catState; appId=$appId }

# Install
$instState='skip'
if ($appId) {
    if ($installedAppIds[$appId]) { $instState='already-installed' }
    else {
        $body = @{ 'teamsApp@odata.bind' = "https://graph.microsoft.com/v1.0/appCatalogs/teamsApps/$appId" } | ConvertTo-Json
        $ok=$false; $att=0
        while (-not $ok -and $att -lt $MaxAttempts) {
            $att++
            try {
                Invoke-RestMethod -Method POST -Uri "https://graph.microsoft.com/v1.0/teams/$teamId/installedApps" -Headers $hdr -Body $body -ContentType 'application/json' | Out-Null
                $instState='installed'; $ok=$true
            } catch {
                $d = $_.ErrorDetails.Message
                if ($d -match 'already installed|Conflict' -or $_.Exception.Message -match '409') { $instState='already-installed'; $ok=$true }
                elseif ($att -lt $MaxAttempts -and ($d -match 'BulkMembershipS2SRequest|BadRequest|ServiceException|Timeout|500|502|503|429')) { $wait=8*$att; L INFO "Install transient - backing off" @{ slug=$Slug; attempt=$att; waitSec=$wait }; Start-Sleep -Seconds $wait }
                else { $instState='install-error'; L HIGH "Install failed" @{ slug=$Slug; attempts=$att; detail=$d }; $ok=$true }
            }
        }
    }
}

Write-Host "`n=== $Slug : catalog=$catState install=$instState appId=$appId ==="
L INFO "Single-agent complete" @{ slug=$Slug; catalog=$catState; install=$instState; appId=$appId }
Remove-Item $stage -Recurse -Force -ErrorAction SilentlyContinue
try { Stop-Transcript | Out-Null } catch {}
Write-Host "LOG WRITTEN: $logPath"
