#Requires -Version 7.0
<#
.SYNOPSIS
  Single Graph sign-in for fleet catalog publish + Teams/Copilot enablement.
#>
[CmdletBinding()]
param(
    [ValidateSet('Publish', 'Enable', 'Full')]
    [string]$Mode = 'Full'
)

$ErrorActionPreference = 'Stop'

$scopeSets = @{
    Publish = @('AppCatalog.ReadWrite.All')
    Enable  = @(
        'AppCatalog.Read.All',
        'TeamsAppInstallation.ReadWriteForUser',
        'User.Read.All'
    )
    Full    = @(
        'AppCatalog.ReadWrite.All',
        'TeamsAppInstallation.ReadWriteForUser',
        'User.Read.All'
    )
}

$required = $scopeSets[$Mode]
if (-not $required) { throw "Unknown mode: $Mode" }

$env:AZURE_DEVICE_CODE_TIMEOUT = '900'

if (-not (Get-Module -ListAvailable Microsoft.Graph.Authentication)) {
    Write-Host 'Installing Microsoft.Graph.Authentication (one-time)...' -ForegroundColor Gray
    Install-Module Microsoft.Graph.Authentication -Scope CurrentUser -Force -AllowClobber
}

Import-Module Microsoft.Graph.Authentication -ErrorAction Stop

function Test-GraphScopes {
    param([string[]]$Need, $Context)
    if (-not $Context) { return $false }
    foreach ($scope in $Need) {
        $short = $scope
        $full = "https://graph.microsoft.com/$scope"
        if (($Context.Scopes -notcontains $scope) -and ($Context.Scopes -notcontains $full)) {
            return $false
        }
    }
    return $true
}

$ctx = Get-MgContext -ErrorAction SilentlyContinue
if (Test-GraphScopes -Need $required -Context $ctx) { return }

Write-Host 'Graph sign-in required (device code, up to 15 minutes).' -ForegroundColor Yellow
Write-Host 'Open https://login.microsoft.com/device and enter the code when shown.' -ForegroundColor Gray
Connect-MgGraph -Scopes ($required -join ',') -UseDeviceAuthentication -NoWelcome -ErrorAction Stop
