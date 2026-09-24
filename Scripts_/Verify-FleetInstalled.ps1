#Requires -Version 7.0
<# Verify how many of the 51 fleet-agent manifests are installed in the target Team. #>
[CmdletBinding()]
param([string]$TeamName='KoreNet Docs',[string]$Vault='koreconfigsa')
$ErrorActionPreference='Stop'
$clientId='14d82eec-204b-4c2f-b7e8-296a70dab67e'
$manifestRoot=(Resolve-Path (Join-Path $PSScriptRoot '..\MSTeamsNotification.Module\TeamsAgentManifests')).Path
$cacheFile=Join-Path $env:TEMP 'fleet-deploy-refresh.dat'
$scope='AppCatalog.ReadWrite.All TeamsAppInstallation.ReadWriteForTeam Group.Read.All Team.ReadBasic.All offline_access openid profile'
$tenant=(az keyvault secret show --vault-name $Vault --name 'teams-tenant-id' --query value -o tsv 2>$null)
if([string]::IsNullOrWhiteSpace($tenant)){$tenant=(az keyvault secret show --vault-name $Vault --name 'MicrosoftGraph-TenantId' --query value -o tsv 2>$null)}
$tenant=$tenant.Trim()
$rt=(Get-Content $cacheFile -Raw).Trim()
$tr=Invoke-RestMethod -Method POST -Uri "https://login.microsoftonline.com/$tenant/oauth2/v2.0/token" -Body @{grant_type='refresh_token';client_id=$clientId;refresh_token=$rt;scope=$scope}
if($tr.refresh_token){try{Set-Content -Path $cacheFile -Value $tr.refresh_token -NoNewline}catch{}}
$hdr=@{Authorization="Bearer $($tr.access_token)"}
$grp=(Invoke-RestMethod -Uri "https://graph.microsoft.com/v1.0/groups?`$filter=displayName eq '$TeamName'&`$select=id,displayName,resourceProvisioningOptions" -Headers $hdr).value
$team=$grp|Where-Object{$_.resourceProvisioningOptions -contains 'Team'}|Select-Object -First 1; if(-not $team){$team=$grp|Select-Object -First 1}
$teamId=$team.id
$installed=(Invoke-RestMethod -Uri "https://graph.microsoft.com/v1.0/teams/$teamId/installedApps?`$expand=teamsApp" -Headers $hdr).value
$installedExt=@{}; foreach($i in $installed){ if($i.teamsApp -and $i.teamsApp.externalId){ $installedExt[$i.teamsApp.externalId.ToLower()]=$true } }
$dirs=Get-ChildItem $manifestRoot -Directory|Where-Object{Test-Path (Join-Path $_.FullName 'manifest.json')}
$present=0;$missing=@()
foreach($d in ($dirs|Sort-Object Name)){ $m=Get-Content (Join-Path $d.FullName 'manifest.json') -Raw|ConvertFrom-Json; if($installedExt[("" +$m.id).ToLower()]){$present++}else{$missing+=$d.Name} }
Write-Host "team='$TeamName' teamId=$teamId totalInstalledApps=$($installed.Count)"
Write-Host "fleetAgents=$($dirs.Count)  installed=$present  missing=$($missing.Count)"
if($missing.Count){ Write-Host "MISSING: $($missing -join ', ')" } else { Write-Host 'ALL FLEET AGENTS INSTALLED' }
