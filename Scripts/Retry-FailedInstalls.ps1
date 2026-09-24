#Requires -Version 7.0
<#
.SYNOPSIS
  Targeted retry: install a specific set of fleet agents into the target Team.
  Used to recover from transient Teams backend errors
  ("Failed to execute Skype backend S2S request BulkMembershipS2SRequest")
  that hit some agents during the full deploy. Paces installs to avoid throttling
  and retries each agent with backoff.

  Auth: silent refresh-token from the deploy cache (%TEMP%\fleet-deploy-refresh.dat).
  If the cache is missing/expired, run Authorize-And-DeployFleet.ps1 once to re-seed it.
#>
[CmdletBinding()]
param(
    [string]$TeamName = 'KoreNet Docs',
    [string]$Vault    = 'koreconfigsa',
    [string[]]$Slugs  = @('bob-the-builder','bryan-fury','captain-benton','invisible-force','invisible-hand','koredoctor','morrison'),
    [int]$MaxAttempts = 5,
    [int]$BetweenAgentsSec = 12
)
$ErrorActionPreference = 'Stop'
$correlationId = [guid]::NewGuid().ToString()
$logPath = Join-Path $env:TEMP "fleet-retry-$(Get-Date -Format yyyyMMdd-HHmmss).log"
try { Start-Transcript -Path $logPath -Force | Out-Null } catch {}
Write-Host "LOG: $logPath"

function L($sev,$msg,$ctx){ $e=[ordered]@{timestamp=(Get-Date).ToUniversalTime().ToString('o');severity=$sev;source='Retry-FailedInstalls';correlationId=$correlationId;message=$msg}; if($ctx){$e.context=$ctx}; Write-Host ($e|ConvertTo-Json -Compress -Depth 6) }

$clientId  = '14d82eec-204b-4c2f-b7e8-296a70dab67e'
$manifestRoot = (Resolve-Path (Join-Path $PSScriptRoot '..\MSTeamsNotification.Module\TeamsAgentManifests')).Path
$cacheFile = Join-Path $env:TEMP 'fleet-deploy-refresh.dat'
$scope = 'AppCatalog.ReadWrite.All TeamsAppInstallation.ReadWriteForTeam Group.Read.All Team.ReadBasic.All offline_access openid profile'

$tenant = (az keyvault secret show --vault-name $Vault --name 'teams-tenant-id' --query value -o tsv 2>$null)
if ([string]::IsNullOrWhiteSpace($tenant)) { $tenant = (az keyvault secret show --vault-name $Vault --name 'MicrosoftGraph-TenantId' --query value -o tsv 2>$null) }
$tenant = $tenant.Trim()
$tokenUri = "https://login.microsoftonline.com/$tenant/oauth2/v2.0/token"

# --- Silent token from cached refresh token ---
if (-not (Test-Path $cacheFile)) { L CRITICAL "No cached refresh token - run Authorize-And-DeployFleet.ps1 first" @{}; throw "No token cache." }
$rt = (Get-Content $cacheFile -Raw).Trim()
$tr = Invoke-RestMethod -Method POST -Uri $tokenUri -Body @{ grant_type='refresh_token'; client_id=$clientId; refresh_token=$rt; scope=$scope }
$token = $tr.access_token
if ($tr.refresh_token) { try { Set-Content -Path $cacheFile -Value $tr.refresh_token -NoNewline } catch {} }
$hdr = @{ Authorization = "Bearer $token" }
L INFO "Silent token acquired" @{}

# --- Resolve team + already-installed apps ---
$grpUri = "https://graph.microsoft.com/v1.0/groups?`$filter=displayName eq '$TeamName'&`$select=id,displayName,resourceProvisioningOptions"
$groups = (Invoke-RestMethod -Method GET -Uri $grpUri -Headers $hdr).value
$team = $groups | Where-Object { $_.resourceProvisioningOptions -contains 'Team' } | Select-Object -First 1
if (-not $team) { $team = $groups | Select-Object -First 1 }
if (-not $team) { L CRITICAL "Team not found" @{ team=$TeamName }; throw "Team not found." }
$teamId = $team.id
$installed = (Invoke-RestMethod -Method GET -Uri "https://graph.microsoft.com/v1.0/teams/$teamId/installedApps?`$expand=teamsApp" -Headers $hdr).value
$installedAppIds = @{}; foreach ($i in $installed) { if ($i.teamsApp -and $i.teamsApp.id) { $installedAppIds[$i.teamsApp.id] = $true } }
L INFO "Target team resolved" @{ team=$TeamName; teamId=$teamId; installed=$installed.Count }

# --- Load org catalog (externalId -> catalog app) ---
$catUri = "https://graph.microsoft.com/v1.0/appCatalogs/teamsApps?`$filter=distributionMethod eq 'organization'&`$expand=appDefinitions"
$catalog = (Invoke-RestMethod -Method GET -Uri $catUri -Headers $hdr).value
$catByExt = @{}; foreach ($a in $catalog) { if ($a.externalId) { $catByExt[$a.externalId.ToLower()] = $a } }
L INFO "Org catalog loaded" @{ count=$catalog.Count }

# --- Retry install for each requested slug ---
$results = @()
foreach ($slug in $Slugs) {
    $rec = [ordered]@{ slug=$slug; teamsAppId=$null; install='skip'; attempts=0; error=$null }
    $mpath = Join-Path (Join-Path $manifestRoot $slug) 'manifest.json'
    if (-not (Test-Path $mpath)) { $rec.install='no-manifest'; $results += [pscustomobject]$rec; L HIGH "Manifest missing" @{ slug=$slug }; continue }
    $m = Get-Content $mpath -Raw | ConvertFrom-Json
    $app = $catByExt[("" + $m.id).ToLower()]
    if (-not $app) { $rec.install='no-app-id'; $results += [pscustomobject]$rec; L HIGH "No catalog app for slug" @{ slug=$slug; externalId=$m.id }; continue }
    $rec.teamsAppId = $app.id
    if ($installedAppIds[$app.id]) { $rec.install='already-installed'; $results += [pscustomobject]$rec; continue }

    $body = @{ 'teamsApp@odata.bind' = "https://graph.microsoft.com/v1.0/appCatalogs/teamsApps/$($app.id)" } | ConvertTo-Json
    $ok=$false
    while (-not $ok -and $rec.attempts -lt $MaxAttempts) {
        $rec.attempts++
        try {
            Invoke-RestMethod -Method POST -Uri "https://graph.microsoft.com/v1.0/teams/$teamId/installedApps" -Headers $hdr -Body $body -ContentType 'application/json' | Out-Null
            $rec.install='installed'; $installedAppIds[$app.id]=$true; $ok=$true
        } catch {
            $d = $_.ErrorDetails.Message
            if ($d -match 'already installed|Conflict' -or $_.Exception.Message -match '409') { $rec.install='already-installed'; $ok=$true }
            elseif ($rec.attempts -lt $MaxAttempts -and ($d -match 'BulkMembershipS2SRequest|BadRequest|ServiceException|Timeout|500|502|503|429')) {
                $wait = 8 * $rec.attempts
                L INFO "Transient install error - backing off" @{ slug=$slug; attempt=$rec.attempts; waitSec=$wait }
                Start-Sleep -Seconds $wait
            } else {
                $rec.install='install-error'; $rec.error=$d; L HIGH "Install failed" @{ slug=$slug; attempts=$rec.attempts; detail=$d }; $ok=$true
            }
        }
    }
    $results += [pscustomobject]$rec
    Start-Sleep -Seconds $BetweenAgentsSec
}

Write-Host "`n=== RETRY SUMMARY (team=$TeamName) ==="
$results | Format-Table slug, install, attempts, teamsAppId -AutoSize
$byInst = $results | Group-Object install | ForEach-Object { "$($_.Name)=$($_.Count)" }
Write-Host "install: $($byInst -join '  ')"
L INFO "Retry complete" @{ agents=$results.Count; install=($byInst -join ',') }
try { Stop-Transcript | Out-Null } catch {}
Write-Host "LOG WRITTEN: $logPath"
