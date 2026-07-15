#requires -Version 7
<#
  Delegated Global-Admin removal of the retired benjii / general-benjii
  Copilot+Teams catalog apps (org-wide). Excludes 'Benjii Prime' (survivor).
  Interactive sign-in (WAM or -DeviceCode) with AppCatalog.ReadWrite.All.

  Catalog delete removes the LOB app for all users org-wide. Per-user personal
  installed instances (belt-and-suspenders) need app-only application perms and
  are handled by Remove-RetiredAgents.ps1 when app creds are supplied.
#>
[CmdletBinding()]
param([switch]$DeviceCode, [switch]$DryRun)
$ErrorActionPreference = 'Stop'
$GraphBase = 'https://graph.microsoft.com/v1.0'

if (-not (Get-Module -ListAvailable Microsoft.Graph.Authentication)) {
    Install-Module Microsoft.Graph.Authentication -Scope CurrentUser -Force -AllowClobber
}
Import-Module Microsoft.Graph.Authentication -ErrorAction Stop

$ctx = $null; try { $ctx = Get-MgContext } catch { }
if (-not ($ctx -and $ctx.Account -and (@($ctx.Scopes) -contains 'AppCatalog.ReadWrite.All'))) {
    Write-Host '>> Sign in (Global/Teams admin, AppCatalog.ReadWrite.All)...'
    if ($DeviceCode) { Connect-MgGraph -Scopes 'AppCatalog.ReadWrite.All' -UseDeviceCode -NoWelcome | Out-Null }
    else { Connect-MgGraph -Scopes 'AppCatalog.ReadWrite.All' -NoWelcome | Out-Null }
    $ctx = Get-MgContext
}
if (-not $ctx -or -not $ctx.Account) { throw 'Graph sign-in failed.' }
Write-Host "   Signed in as $($ctx.Account)"

# Enumerate org (LOB) catalog apps, page through nextLink.
$uri = "$GraphBase/appCatalogs/teamsApps?`$filter=distributionMethod eq 'organization'"
$apps = @()
while ($uri) {
    $r = Invoke-MgGraphRequest -Method GET -Uri $uri -OutputType Hashtable
    $apps += @($r['value'])
    $uri = $r['@odata.nextLink']
}
Write-Host "   org catalog apps: $($apps.Count)"

# Match retired agents by displayName / externalId; NEVER match benjii-prime.
$targets = $apps | Where-Object {
    $nm  = "$($_.displayName)"
    $ext = "$($_.externalId)"
    $isBenjii  = ($nm -match '(?i)benjii') -or ($ext -match '(?i)benjii')
    $isGeneral = ($nm -match '(?i)general\s*benjii') -or ($ext -match '(?i)general-benjii')
    $isPrime   = ($nm -match '(?i)benjii\s*prime') -or ($ext -match '(?i)benjii-prime')
    (($isBenjii -and -not $isPrime) -or $isGeneral)
}

if (-not $targets) { Write-Host '   No retired benjii/general-benjii apps in catalog - already absent.'; return }

Write-Host '>> Retired apps matched:'
$targets | ForEach-Object { "   id={0} ext={1} name='{2}'" -f $_.id, $_.externalId, $_.displayName }

if ($DryRun) { Write-Host 'DryRun - no deletions performed.'; return }

foreach ($t in $targets) {
    $label = "$($t.displayName) [$($t.id)]"
    try {
        Invoke-MgGraphRequest -Method DELETE -Uri "$GraphBase/appCatalogs/teamsApps/$($t.id)" | Out-Null
        Write-Host "   [ok] deleted $label"
    } catch {
        Write-Warning "   FAIL delete $label : $($_.Exception.Message)"
    }
}
Write-Host 'Done.'
