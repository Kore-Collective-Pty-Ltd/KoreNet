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

# --- App-only (client credentials) path: no interactive device-code login ---
# Opt-in by exporting GRAPH_APP_TENANT_ID + GRAPH_APP_CLIENT_ID and ONE credential:
#   GRAPH_APP_CLIENT_SECRET    - client secret (operator sources it from Key Vault; NEVER hardcode)
#   GRAPH_APP_CERT_THUMBPRINT  - certificate thumbprint in the current-user store
# App-only tokens carry NO delegated scopes; the app registration must instead hold the
# admin-consented APPLICATION-permission equivalents of the requested mode:
#   Publish -> AppCatalog.ReadWrite.All
#   Enable  -> AppCatalog.Read.All, TeamsAppInstallation.ReadWriteAndConsentForUser.All, User.Read.All
#   Full    -> AppCatalog.ReadWrite.All, TeamsAppInstallation.ReadWriteAndConsentForUser.All, User.Read.All
# The fleet Graph app (federated to mcp-graph-sa) already has AppCatalog.ReadWrite.All +
# User.Read.All, so app-only PUBLISH works today; per-user INSTALL additionally requires an
# admin to grant + consent TeamsAppInstallation.ReadWriteAndConsentForUser.All.
$appTenant = $env:GRAPH_APP_TENANT_ID
$appClient = $env:GRAPH_APP_CLIENT_ID
if ($appTenant -and $appClient) {
    if ($ctx -and $ctx.AuthType -eq 'AppOnly' -and $ctx.ClientId -eq $appClient -and $ctx.TenantId -eq $appTenant) {
        return
    }
    if ($env:GRAPH_APP_CLIENT_SECRET) {
        Write-Host "Graph app-only sign-in (client secret) as app $appClient ..." -ForegroundColor Cyan
        $secure = ConvertTo-SecureString $env:GRAPH_APP_CLIENT_SECRET -AsPlainText -Force
        $appCred = [System.Management.Automation.PSCredential]::new($appClient, $secure)
        Connect-MgGraph -TenantId $appTenant -ClientSecretCredential $appCred -NoWelcome -ErrorAction Stop
        return
    }
    elseif ($env:GRAPH_APP_CERT_THUMBPRINT) {
        Write-Host "Graph app-only sign-in (certificate) as app $appClient ..." -ForegroundColor Cyan
        Connect-MgGraph -TenantId $appTenant -ClientId $appClient -CertificateThumbprint $env:GRAPH_APP_CERT_THUMBPRINT -NoWelcome -ErrorAction Stop
        return
    }
    else {
        Write-Warning 'GRAPH_APP_TENANT_ID/GRAPH_APP_CLIENT_ID set but no GRAPH_APP_CLIENT_SECRET or GRAPH_APP_CERT_THUMBPRINT provided - falling back to device code.'
    }
}

Write-Host 'Graph sign-in required (device code, up to 15 minutes).' -ForegroundColor Yellow
Write-Host 'Open https://login.microsoft.com/device and enter the code when shown.' -ForegroundColor Gray
Connect-MgGraph -Scopes ($required -join ',') -UseDeviceAuthentication -NoWelcome -ErrorAction Stop
