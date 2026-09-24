#requires -Version 7
<#
  Retire benjii + general-benjii from ALL users' Copilot & Teams using the
  temporary app-only creds from Provision-RetireApp.ps1. NEVER touches
  'Benjii Prime'. Order per app: uninstall from every user + every team, then
  delete the org catalog entry.
    -DryRun   : enumerate + report only, no deletions/uninstalls.
    -Cleanup  : after running, delete the temp app registration + creds file.
#>
[CmdletBinding()]
param([switch]$DryRun, [switch]$Cleanup)
$ErrorActionPreference = 'Stop'
$GraphBase = 'https://graph.microsoft.com/v1.0'
$credPath = Join-Path $env:TEMP 'retire-benjii-creds.json'
if (-not (Test-Path $credPath)) { throw "Creds not found ($credPath). Run Provision-RetireApp.ps1 first." }
$c = Get-Content $credPath -Raw | ConvertFrom-Json

function Get-Token {
    $body = @{ client_id = $c.clientId; scope = 'https://graph.microsoft.com/.default'
               client_secret = $c.clientSecret; grant_type = 'client_credentials' }
    (Invoke-RestMethod -Method POST -ContentType 'application/x-www-form-urlencoded' `
        -Uri "https://login.microsoftonline.com/$($c.tenantId)/oauth2/v2.0/token" -Body $body).access_token
}
$script:Headers = @{ Authorization = "Bearer $(Get-Token)" }

function Invoke-G {
    param([string]$Method, [string]$Uri, $Body)
    $args = @{ Method = $Method; Uri = $Uri; Headers = $script:Headers }
    if ($Body) { $args.Body = ($Body | ConvertTo-Json -Compress); $args.ContentType = 'application/json' }
    for ($try = 1; $try -le 6; $try++) {
        try { return Invoke-RestMethod @args }
        catch {
            $code = $_.Exception.Response.StatusCode.value__
            if ($code -eq 403 -and $try -lt 6) {
                Write-Host "   (403 - waiting for app-role propagation, retry $try)"; Start-Sleep 30
                $script:Headers = @{ Authorization = "Bearer $(Get-Token)" }; $args.Headers = $script:Headers; continue
            }
            throw
        }
    }
}
function Get-Paged { param([string]$Uri) $all=@(); while($Uri){ $r=Invoke-G GET $Uri; $all+=$r.value; $Uri=$r.'@odata.nextLink' }; $all }

# 1) Find retired catalog apps (exclude Benjii Prime).
$apps = Get-Paged "$GraphBase/appCatalogs/teamsApps?`$filter=distributionMethod eq 'organization'"
Write-Host "org catalog apps: $($apps.Count)"
$targets = $apps | Where-Object {
    $nm="$($_.displayName)"; $ext="$($_.externalId)"
    $prime = ($nm -match '(?i)benjii\s*prime') -or ($ext -match '(?i)benjii-prime')
    (-not $prime) -and (($nm -match '(?i)benjii') -or ($ext -match '(?i)benjii') -or ($nm -match '(?i)general\s*benjii') -or ($ext -match '(?i)general-benjii'))
}
if (-not $targets) { Write-Host 'No retired benjii/general-benjii catalog apps found - already absent.' }
else { Write-Host '>> Retired targets:'; $targets | ForEach-Object { "   id={0} ext={1} name='{2}'" -f $_.id,$_.externalId,$_.displayName } }

# Pre-fetch users + teams once (reused across targets).
if ($targets) {
    Write-Host '>> Enumerating users + teams...'
    $users = Get-Paged "$GraphBase/users?`$select=id,userPrincipalName&`$top=999"
    $teams = Get-Paged "$GraphBase/groups?`$filter=resourceProvisioningOptions/Any(x:x eq 'Team')&`$select=id,displayName&`$top=999"
    Write-Host "   users=$($users.Count) teams=$($teams.Count)"
}

foreach ($t in $targets) {
    $aid = $t.id; $name = $t.displayName
    Write-Host ">> Processing '$name' ($aid)"
    $uRemoved=0; $tRemoved=0; $uFail=0; $tFail=0

    foreach ($u in $users) {
        $inst = @()
        try { $inst = Get-Paged "$GraphBase/users/$($u.id)/teamwork/installedApps?`$expand=teamsApp&`$filter=teamsApp/id eq '$aid'" } catch { continue }
        foreach ($i in $inst) {
            if ($DryRun) { Write-Host "   [dry] user $($u.userPrincipalName)"; $uRemoved++; continue }
            try { Invoke-G DELETE "$GraphBase/users/$($u.id)/teamwork/installedApps/$($i.id)" | Out-Null; $uRemoved++; Write-Host "   [ok] user $($u.userPrincipalName)" }
            catch { $uFail++; Write-Warning "   FAIL user $($u.userPrincipalName): $($_.Exception.Message)" }
        }
    }
    foreach ($tm in $teams) {
        $inst = @()
        try { $inst = Get-Paged "$GraphBase/teams/$($tm.id)/installedApps?`$expand=teamsApp&`$filter=teamsApp/id eq '$aid'" } catch { continue }
        foreach ($i in $inst) {
            if ($DryRun) { Write-Host "   [dry] team $($tm.displayName)"; $tRemoved++; continue }
            try { Invoke-G DELETE "$GraphBase/teams/$($tm.id)/installedApps/$($i.id)" | Out-Null; $tRemoved++; Write-Host "   [ok] team $($tm.displayName)" }
            catch { $tFail++; Write-Warning "   FAIL team $($tm.displayName): $($_.Exception.Message)" }
        }
    }
    Write-Host ("   uninstall: users=$uRemoved(fail $uFail) teams=$tRemoved(fail $tFail)")

    if ($DryRun) { Write-Host "   [dry] would DELETE catalog app $aid"; continue }
    try { Invoke-G DELETE "$GraphBase/appCatalogs/teamsApps/$aid" | Out-Null; Write-Host "   [ok] catalog deleted '$name'" }
    catch { Write-Warning "   FAIL catalog delete '$name': $($_.Exception.Message)" }
}

if ($Cleanup) {
    Write-Host '>> Cleanup: deleting temp app registration + creds...'
    az ad app delete --id $c.clientId 2>&1 | Out-Null
    Remove-Item $credPath -Force -EA SilentlyContinue
    Write-Host '   temp app + creds removed.'
}
Write-Host 'DONE.'
