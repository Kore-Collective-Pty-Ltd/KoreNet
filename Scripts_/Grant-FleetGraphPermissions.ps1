#!/usr/bin/env pwsh
<#
.SYNOPSIS
    Grants optional application Graph permissions for fleet Teams integration (admin consent required).

.NOTES
    Chat.ReadWrite and ChannelMessage.Send are typically delegated; this script adds application
    equivalents only when governance requires app-only messaging.
#>
[CmdletBinding()]
param(
    [string]$AppId = 'ec240c51-f030-4c33-8691-55d7a9dffb0b',
    [switch]$WhatIf
)

$graphResourceId = '00000003-0000-0000-c000-000000000000'
# Chat.ReadWrite.All, ChannelMessage.Send (application roles \x97 verify in tenant)
$optionalAppRoles = @(
    @{ Id = '32fbd61c-9bf4-4127-886e-7f491c3aa95a'; Name = 'Chat.ReadWrite.All' },
    @{ Id = '7df5c721-7114-4ba8-9047-511f09b31342'; Name = 'ChannelMessage.Send' }
)

Write-Host "Fleet Graph permission grant for app $AppId" -ForegroundColor Cyan
foreach ($role in $optionalAppRoles) {
    Write-Host "  Requesting application permission: $($role.Name)"
    if (-not $WhatIf) {
        az ad app permission add --id $AppId --api $graphResourceId --api-permissions "$($role.Id)=Role" 2>&1 | Out-Null
    }
}

if (-not $WhatIf) {
    Write-Host "Granting admin consent..."
    az ad app permission admin-consent --id $AppId
}

Write-Host "Done. Verify in Entra portal > API permissions." -ForegroundColor Green
