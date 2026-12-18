#requires -Version 7
<#
  Delegated device-code removal of retired 'General Benjii' / 'Benjii' Teams
  catalog app(s), org-wide. NEVER touches 'Benjii Prime' (survivor).

  DELETE /appCatalogs/teamsApps/{id} is NOT supported with application perms
  (per Graph docs) - it requires a DELEGATED sign-in as a Teams Service admin
  or higher with AppCatalog.ReadWrite.All. This script drives a raw OAuth2
  device-code flow (no browser popup on this host) and prints the code so the
  operator can authenticate from any device, then performs the deletion.
#>
[CmdletBinding()]
param(
    [string]$TenantId = 'c44685be-fd01-4433-a3b6-c46d3e11b82c',
    # Microsoft Graph Command Line Tools public client (supports device code).
    [string]$ClientId = '14d82eec-204b-4c2f-b7e8-296a70dab67e',
    [switch]$DryRun
)
$ErrorActionPreference = 'Stop'
$GraphBase = 'https://graph.microsoft.com/v1.0'
$authority = "https://login.microsoftonline.com/$TenantId"

function Flush { [Console]::Out.Flush() }

# 1. Request device code.
$dcBody = @{ client_id = $ClientId; scope = 'https://graph.microsoft.com/AppCatalog.ReadWrite.All offline_access openid profile' }
$dc = Invoke-RestMethod -Method POST -Uri "$authority/oauth2/v2.0/devicecode" -Body $dcBody -ContentType 'application/x-www-form-urlencoded'

Write-Host ''
Write-Host '============================================================'
Write-Host '  SIGN IN REQUIRED (Teams/Global admin: bryan@korenet.cloud)'
Write-Host '============================================================'
Write-Host ("  1. Open : {0}" -f $dc.verification_uri)
Write-Host ("  2. Code : {0}" -f $dc.user_code)
Write-Host '  3. Approve AppCatalog.ReadWrite.All if prompted.'
Write-Host '============================================================'
Write-Host ''
Flush

# 2. Poll for token.
$interval = [int]$dc.interval; if ($interval -lt 5) { $interval = 5 }
$deadline = (Get-Date).AddSeconds([int]$dc.expires_in)
$token = $null
while ((Get-Date) -lt $deadline) {
    Start-Sleep -Seconds $interval
    try {
        $tBody = @{ grant_type = 'urn:ietf:params:oauth:grant-type:device_code'; client_id = $ClientId; device_code = $dc.device_code }
        $tr = Invoke-RestMethod -Method POST -Uri "$authority/oauth2/v2.0/token" -Body $tBody -ContentType 'application/x-www-form-urlencoded'
        $token = $tr.access_token
        break
    } catch {
        $err = $null
        try { $err = ($_.ErrorDetails.Message | ConvertFrom-Json).error } catch { }
        if ($err -eq 'authorization_pending' -or $err -eq 'slow_down') {
            if ($err -eq 'slow_down') { $interval += 5 }
            Write-Host '   ...waiting for sign-in...'; Flush
            continue
        }
        throw "Device-code auth failed: $err"
    }
}
if (-not $token) { throw 'Device-code sign-in timed out.' }
Write-Host '   [ok] signed in.'; Flush
$H = @{ Authorization = "Bearer $token" }

# 3. Enumerate org (LOB) catalog apps.
$uri = "$GraphBase/appCatalogs/teamsApps?`$filter=distributionMethod eq 'organization'"
$apps = @()
while ($uri) {
    $r = Invoke-RestMethod -Method GET -Uri $uri -Headers $H
    $apps += @($r.value)
    $uri = $r.'@odata.nextLink'
}
Write-Host "   org catalog apps: $($apps.Count)"; Flush

# 4. Match retired agents; NEVER benjii-prime.
$targets = $apps | Where-Object {
    $nm  = "$($_.displayName)"
    $ext = "$($_.externalId)"
    $isBenjii  = ($nm -match '(?i)benjii') -or ($ext -match '(?i)benjii')
    $isGeneral = ($nm -match '(?i)general\s*benjii') -or ($ext -match '(?i)general-benjii')
    $isPrime   = ($nm -match '(?i)benjii\s*prime') -or ($ext -match '(?i)benjii-prime')
    (($isBenjii -and -not $isPrime) -or $isGeneral)
}
$prime = $apps | Where-Object { "$($_.displayName)" -match '(?i)benjii\s*prime' -or "$($_.externalId)" -match '(?i)benjii-prime' }
if ($prime) { $prime | ForEach-Object { "   SURVIVOR OK: benjii-prime present -> id={0} name='{1}'" -f $_.id, $_.displayName } }
else { Write-Host '   NOTE: benjii-prime NOT found in org catalog (may be user-published/store-scoped).' }
Flush

if (-not $targets) {
    Write-Host ("VERIFY: retired-remaining=0 benjii-prime-present={0} total-org-apps={1}" -f [bool]$prime, $apps.Count)
    Write-Host '   No retired benjii/general-benjii apps in catalog - already absent.'
    return
}

Write-Host '>> Retired apps matched:'
$targets | ForEach-Object { "   id={0} ext={1} name='{2}'" -f $_.id, $_.externalId, $_.displayName }
Flush

if ($DryRun) { Write-Host 'DryRun - no deletions performed.'; return }

# 5. Delete each.
foreach ($t in $targets) {
    $label = "$($t.displayName) [$($t.id)]"
    try {
        Invoke-RestMethod -Method DELETE -Uri "$GraphBase/appCatalogs/teamsApps/$($t.id)" -Headers $H | Out-Null
        Write-Host "   [ok] deleted $label"
    } catch {
        Write-Warning "   FAIL delete $label : $($_.Exception.Message)"
    }
    Flush
}
Write-Host 'Done.'
Flush
