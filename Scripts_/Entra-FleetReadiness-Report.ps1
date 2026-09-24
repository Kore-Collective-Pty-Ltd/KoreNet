#Requires -Version 7.0
<#
.SYNOPSIS
  Entra ID readiness report for KoreNet fleet controller (read-only + optional consent).
.PARAMETER AppId
  Fleet Teams integration app (client) ID.
.PARAMETER ExportPath
  Optional JSON export path.
#>
[CmdletBinding()]
param(
    [string]$AppId = 'ec240c51-f030-4c33-8691-55d7a9dffb0b',
    [string]$ExportPath
)

$ErrorActionPreference = 'Stop'
$graphResourceId = '00000003-0000-0000-c000-000000000000'
$roleMap = @{
    'df021288-bdef-4463-88db-98f22de89214' = 'User.Read.All (Application)'
    '59a6b24b-4225-4393-8165-ebaec5f55d7a' = 'Channel.ReadBasic.All (Application)'
    '98830695-27a2-44f7-8c18-0c3ebc9698f6' = 'GroupMember.Read.All (Application)'
    '2280dda6-0bfd-44ee-a2f4-cb867cfc4c1e' = 'Team.ReadBasic.All (Application)'
    '660b7406-55f1-41ca-a0ed-0b035e182f3e' = 'TeamMember.Read.All (Application)'
    '5b567255-7703-4780-807c-7be8301ae99b' = 'Group.Read.All (Application)'
    '5dad17ba-f6cc-4954-a5a2-a0dcc95154f0' = 'TeamsAppInstallation.ReadWriteForTeam.All (Application)'
    '9f67436c-5415-4e7f-8ac1-3014a7132630' = 'TeamsAppInstallation.ReadWriteSelfForTeam.All (Application)'
    '7df5c721-7114-4ba8-9047-511f09b31342' = 'ChannelMessage.Send (Application)'
    '32fbd61c-9bf4-4127-886e-7f491c3aa95a' = 'Chat.ReadWrite.All (Application)'
}
$forbidden = @('Directory.ReadWrite.All', 'RoleManagement.ReadWrite.Directory')

$tenant = az account show --query tenantId -o tsv
$admin = az account show --query user.name -o tsv
$app = az ad app show --id $AppId -o json | ConvertFrom-Json
$sp = az ad sp show --id $AppId -o json | ConvertFrom-Json
$appRoles = az rest --method GET --uri "https://graph.microsoft.com/v1.0/servicePrincipals/$($sp.id)/appRoleAssignments" -o json | ConvertFrom-Json
$delegated = az rest --method GET --uri "https://graph.microsoft.com/v1.0/servicePrincipals/$($sp.id)/oauth2PermissionGrants" -o json | ConvertFrom-Json
$ca = az rest --method GET --uri 'https://graph.microsoft.com/v1.0/policies/conditionalAccessPolicies' -o json | ConvertFrom-Json

$report = [ordered]@{
    generatedAt = (Get-Date).ToUniversalTime().ToString('o')
    adminPrincipal = $admin
    tenantId = $tenant
    organization = (az rest --method GET --uri 'https://graph.microsoft.com/v1.0/organization' --query 'value[0].displayName' -o tsv)
    fleetControllerApp = [ordered]@{
        displayName = $app.displayName
        appId = $app.appId
        objectId = $app.id
        servicePrincipalObjectId = $sp.id
        publisherDomain = $app.publisherDomain
        replyUrls = @($app.web.redirectUris) + @($app.spa.redirectUris)
    }
    applicationPermissionsGranted = @($appRoles.value | ForEach-Object {
        [ordered]@{
            name = $roleMap[$_.appRoleId]
            appRoleId = $_.appRoleId
            consentedAt = $_.createdDateTime
        }
    })
    delegatedPermissionsGranted = @($delegated.value | ForEach-Object {
        [ordered]@{ scope = $_.scope; consentType = $_.consentType }
    })
    forbiddenPermissionsPresent = $false
    conditionalAccessPolicies = @($ca.value | ForEach-Object { [ordered]@{ id = $_.id; name = $_.displayName; state = $_.state } })
    notes = @(
        'Messaging uses Bot Framework + delegated Graph for admin/install paths.'
        'Application ChannelMessage.Send / Chat.ReadWrite.All require manual admin consent if app-only Graph send is required.'
        'Teams Admin Center: search "KoreNet Teams Integration" (matches manifest + Entra app registration name).'
        'Copilot/Agents 365 publication requires M365 Admin Center verification.'
    )
}

foreach ($p in $report.applicationPermissionsGranted) {
    if ($p.name -match ($forbidden -join '|')) { $report.forbiddenPermissionsPresent = $true }
}

Write-Host "`n=== Entra Fleet Readiness Report ===" -ForegroundColor Cyan
Write-Host "Tenant: $($report.tenantId) ($($report.organization))"
Write-Host "App: $($report.fleetControllerApp.displayName)"
Write-Host "  Client ID: $($report.fleetControllerApp.appId)"
Write-Host "  App Object ID: $($report.fleetControllerApp.objectId)"
Write-Host "  SP Object ID: $($report.fleetControllerApp.servicePrincipalObjectId)"
Write-Host "`nApplication permissions (admin consented):" -ForegroundColor Yellow
$report.applicationPermissionsGranted | ForEach-Object { Write-Host "  - $($_.name) [$($_.consentedAt)]" }
Write-Host "`nDelegated permissions:" -ForegroundColor Yellow
$report.delegatedPermissionsGranted | ForEach-Object { Write-Host "  - $($_.scope) ($($_.consentType))" }
Write-Host "`nForbidden permissions present: $($report.forbiddenPermissionsPresent)" -ForegroundColor $(if ($report.forbiddenPermissionsPresent) { 'Red' } else { 'Green' })
Write-Host "Conditional Access policies: $($report.conditionalAccessPolicies.Count)"
if ($ExportPath) {
    $report | ConvertTo-Json -Depth 6 | Set-Content $ExportPath
    Write-Host "Exported: $ExportPath" -ForegroundColor Gray
}
