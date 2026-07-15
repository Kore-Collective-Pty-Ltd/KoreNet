#requires -Version 7
<#
  Two-phase delegated device-code removal of retired 'General Benjii' / 'Benjii'
  Teams catalog app(s), org-wide. NEVER touches 'Benjii Prime' (survivor).

  DELETE /appCatalogs/teamsApps/{id} is NOT supported with application perms
  (per Graph docs). It requires a DELEGATED sign-in as a Teams Service admin or
  higher with AppCatalog.ReadWrite.All.

  Phase 1 (-RequestOnly): request a device code, persist state, print code, exit.
  Phase 2 (-Complete)   : redeem the saved code for a token, then delete.
#>
[CmdletBinding()]
param(
    [switch]$RequestOnly,
    [switch]$Complete,
    [switch]$DryRun,
    [string]$TenantId = 'c44685be-fd01-4433-a3b6-c46d3e11b82c',
    # Microsoft Graph Command Line Tools public client (supports device code).
    [string]$ClientId = '14d82eec-204b-4c2f-b7e8-296a70dab67e'
)
$ErrorActionPreference = 'Stop'
$GraphBase = 'https://graph.microsoft.com/v1.0'
$authority = "https://login.microsoftonline.com/$TenantId"
$StateFile = Join-Path $env:TEMP 'gb-devicecode-state.json'

if ($RequestOnly) {
    $dcBody = @{ client_id = $ClientId; scope = 'https://graph.microsoft.com/AppCatalog.ReadWrite.All offline_access openid profile' }
    $dc = Invoke-RestMethod -Method POST -Uri "$authority/oauth2/v2.0/devicecode" -Body $dcBody -ContentType 'application/x-www-form-urlencoded'
    [pscustomobject]@{
        device_code      = $dc.device_code
        user_code        = $dc.user_code
        verification_uri = $dc.verification_uri
        interval         = $dc.interval
        requested_utc    = (Get-Date).ToUniversalTime().ToString('o')
        client_id        = $ClientId
        tenant_id        = $TenantId
    } | ConvertTo-Json | Set-Content -Path $StateFile -Encoding UTF8
    Write-Host ''
    Write-Host '============================================================'
    Write-Host '  SIGN IN REQUIRED (Teams/Global admin: bryan@korenet.cloud)'
    Write-Host '============================================================'
    Write-Host ("  1. Open : {0}" -f $dc.verification_uri)
    Write-Host ("  2. Code : {0}" -f $dc.user_code)
    Write-Host '  3. Approve AppCatalog.ReadWrite.All if prompted.'
    Write-Host '============================================================'
    Write-Host "REQUEST-OK ($StateFile)"
    return
}

if (-not $Complete) { throw 'Specify -RequestOnly (phase 1) or -Complete (phase 2).' }

if (-not (Test-Path $StateFile)) { throw "No device-code state at $StateFile - run -RequestOnly first." }
$st = Get-Content $StateFile -Raw | ConvertFrom-Json

# Redeem the saved device code for a token (poll a few times in case still pending).
$interval = [int]$st.interval; if ($interval -lt 5) { $interval = 5 }
$token = $null
for ($i = 0; $i -lt 24; $i++) {
    try {
        $tBody = @{ grant_type = 'urn:ietf:params:oauth:grant-type:device_code'; client_id = $st.client_id; device_code = $st.device_code }
        $tr = Invoke-RestMethod -Method POST -Uri "https://login.microsoftonline.com/$($st.tenant_id)/oauth2/v2.0/token" -Body $tBody -ContentType 'application/x-www-form-urlencoded'
        $token = $tr.access_token; break
    } catch {
        $err = $null
        try { $err = ($_.ErrorDetails.Message | ConvertFrom-Json).error } catch { }
        if ($err -eq 'authorization_pending' -or $err -eq 'slow_down') {
            if ($err -eq 'slow_down') { $interval += 5 }
            Write-Host '   ...still waiting for sign-in...'
            Start-Sleep -Seconds $interval; continue
        }
        throw "Device-code auth failed: $err"
    }
}
if (-not $token) { throw 'Sign-in not completed in time. Re-run -RequestOnly for a fresh code.' }
Write-Host '   [ok] signed in.'
$H = @{ Authorization = "Bearer $token" }

# Enumerate org (LOB) catalog apps.
$uri = "$GraphBase/appCatalogs/teamsApps?`$filter=distributionMethod eq 'organization'"
$apps = @()
while ($uri) {
    $r = Invoke-RestMethod -Method GET -Uri $uri -Headers $H
    $apps += @($r.value)
    $uri = $r.'@odata.nextLink'
}
Write-Host "   org catalog apps: $($apps.Count)"

# Match retired agents; NEVER benjii-prime.
$targets = $apps | Where-Object {
    $nm  = "$($_.displayName)"
    $ext = "$($_.externalId)"
    $isBenjii  = ($nm -match '(?i)benjii') -or ($ext -match '(?i)benjii')
    $isGeneral = ($nm -match '(?i)general\s*benjii') -or ($ext -match '(?i)general-benjii')
    $isPrime   = ($nm -match '(?i)benjii\s*prime') -or ($ext -match '(?i)benjii-prime')
    (($isBenjii -and -not $isPrime) -or $isGeneral)
}
if (-not $targets) {
    Write-Host '   No retired benjii/general-benjii apps in catalog - already absent.'
    $prime = $apps | Where-Object { "$($_.displayName)" -match '(?i)benjii\s*prime' -or "$($_.externalId)" -match '(?i)benjii-prime' }
    if ($prime) { $prime | ForEach-Object { "   SURVIVOR OK: benjii-prime present -> id={0} name='{1}'" -f $_.id, $_.displayName } }
    else { Write-Host '   NOTE: benjii-prime NOT found in org catalog (it may be user-published/store-scoped).' }
    Write-Host ("VERIFY: retired-remaining=0 benjii-prime-present={0} total-org-apps={1}" -f [bool]$prime, $apps.Count)
    Remove-Item $StateFile -Force -EA SilentlyContinue
    return
}

Write-Host '>> Retired apps matched:'
$targets | ForEach-Object { "   id={0} ext={1} name='{2}'" -f $_.id, $_.externalId, $_.displayName }

if ($DryRun) { Write-Host 'DryRun - no deletions performed.'; return }

foreach ($t in $targets) {
    $label = "$($t.displayName) [$($t.id)]"
    try {
        Invoke-RestMethod -Method DELETE -Uri "$GraphBase/appCatalogs/teamsApps/$($t.id)" -Headers $H | Out-Null
        Write-Host "   [ok] deleted $label"
    } catch {
        Write-Warning "   FAIL delete $label : $($_.Exception.Message)"
    }
}

# Verify removal.
$uri = "$GraphBase/appCatalogs/teamsApps?`$filter=distributionMethod eq 'organization'"
$after = @()
while ($uri) { $r = Invoke-RestMethod -Method GET -Uri $uri -Headers $H; $after += @($r.value); $uri = $r.'@odata.nextLink' }
$still = $after | Where-Object { (("$($_.displayName)" -match '(?i)benjii') -or ("$($_.externalId)" -match '(?i)benjii')) -and ("$($_.displayName)" -notmatch '(?i)benjii\s*prime') -and ("$($_.externalId)" -notmatch '(?i)benjii-prime') }
$prime = $after | Where-Object { "$($_.displayName)" -match '(?i)benjii\s*prime' -or "$($_.externalId)" -match '(?i)benjii-prime' }
Write-Host ("VERIFY: retired-remaining={0} benjii-prime-present={1} total-org-apps={2}" -f @($still).Count, [bool]$prime, $after.Count)
Remove-Item $StateFile -Force -EA SilentlyContinue
Write-Host 'Done.'
