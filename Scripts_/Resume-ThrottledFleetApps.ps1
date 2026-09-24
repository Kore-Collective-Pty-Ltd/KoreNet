#Requires -Version 7.0
<#
.SYNOPSIS
  Resume ACM Everyone for the five fleet apps that failed AAD throttling.

.EXAMPLE
  pwsh -File Scripts/Resume-ThrottledFleetApps.ps1
#>
[CmdletBinding()]
param()

$ids = @(
    '21d55b35-d0f5-4947-884b-39d5ce023360'
    '75036a40-617b-437f-af5a-e62eb55f044d'
    '9cb2ad18-87fe-4e9d-ba77-f4fddbfeaff2'
    'abd26940-7023-4f44-83c0-50cc1ee724d8'
    '623d551c-4396-440d-b840-6b5f85086ea7'
)

& (Join-Path $PSScriptRoot 'Enable-AllFleetAppsInTenantPolicy.ps1') -TeamsAppIds $ids
