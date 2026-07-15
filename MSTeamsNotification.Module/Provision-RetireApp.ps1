#requires -Version 7
<#
  Provisions a TEMPORARY, purpose-built app registration used ONLY to retire the
  benjii / general-benjii Copilot+Teams agents from all users, then this app is
  deleted by Remove-RetireBenjii.ps1 -Cleanup. Grants (application perms, admin
  consented via direct appRoleAssignment) exactly:
    AppCatalog.ReadWrite.All, TeamsAppInstallation.ReadWriteForUser.All,
    TeamsAppInstallation.ReadWriteForTeam.All, User.Read.All, Group.Read.All.
  Uses the signed-in az CLI identity (needs Application.ReadWrite.All +
  AppRoleAssignment.ReadWrite.All + a directory admin role).
  Writes creds to $env:TEMP\retire-benjii-creds.json (deleted at the end).
#>
$ErrorActionPreference = 'Stop'
$DisplayName = 'korenet-agent-retire-cleanup-TEMP'
$GraphSpId   = '5ae7f01a-c7ea-4bd9-8de5-c1fdf41483e1'
$Roles = @{
    'AppCatalog.ReadWrite.All'                  = 'dc149144-f292-421e-b185-5953f2e98d7f'
    'TeamsAppInstallation.ReadWriteForUser.All' = '74ef0291-ca83-4d02-8c7e-d2391e6a444f'
    'TeamsAppInstallation.ReadWriteForTeam.All' = '5dad17ba-f6cc-4954-a5a2-a0dcc95154f0'
    'User.Read.All'                             = 'df021288-bdef-4463-88db-98f22de89214'
    'Group.Read.All'                            = '5b567255-7703-4780-807c-7be8301ae99b'
}

$tenantId = (az account show --query tenantId -o tsv)

# 1) Create app (reuse if it already exists).
$appId = (az ad app list --display-name $DisplayName --query "[0].appId" -o tsv)
if (-not $appId) {
    Write-Host ">> Creating app '$DisplayName'..."
    $appId = (az ad app create --display-name $DisplayName --sign-in-audience AzureADMyOrg --query appId -o tsv)
} else {
    Write-Host "   Reusing existing app appId=$appId"
}
if (-not $appId) { throw 'Failed to create/find app.' }

# 2) Ensure service principal.
$spId = (az ad sp list --filter "appId eq '$appId'" --query "[0].id" -o tsv)
if (-not $spId) {
    Write-Host '>> Creating service principal...'
    $spId = (az ad sp create --id $appId --query id -o tsv)
}
Write-Host "   appId=$appId spId=$spId"

# 3) Reset a client secret (short life).
Write-Host '>> Generating client secret...'
$secret = (az ad app credential reset --id $appId --years 1 --query password -o tsv)
if (-not $secret) { throw 'Failed to create client secret.' }

# 4) Grant + admin-consent each application role via direct appRoleAssignment.
$existing = (az rest --method GET --uri "https://graph.microsoft.com/v1.0/servicePrincipals/$spId/appRoleAssignments" -o json | ConvertFrom-Json).value
foreach ($kv in $Roles.GetEnumerator()) {
    $roleId = $kv.Value
    if ($existing | Where-Object { $_.appRoleId -eq $roleId }) {
        Write-Host "   [skip] $($kv.Key) already assigned"
        continue
    }
    $body = @{ principalId = $spId; resourceId = $GraphSpId; appRoleId = $roleId } | ConvertTo-Json -Compress
    $tmp = New-TemporaryFile
    Set-Content -Path $tmp -Value $body -Encoding utf8
    az rest --method POST --uri "https://graph.microsoft.com/v1.0/servicePrincipals/$spId/appRoleAssignments" `
        --headers "Content-Type=application/json" --body "@$tmp" -o none
    Remove-Item $tmp -Force
    Write-Host "   [ok] granted $($kv.Key)"
}

# 5) Persist creds for the executor (kept local, deleted at cleanup).
$creds = @{ tenantId = $tenantId; clientId = $appId; clientSecret = $secret; spId = $spId } | ConvertTo-Json
$credPath = Join-Path $env:TEMP 'retire-benjii-creds.json'
[IO.File]::WriteAllText($credPath, $creds, (New-Object Text.UTF8Encoding($false)))
Write-Host "   creds written to $credPath (delete after use)"
Write-Host 'PROVISION-OK'
