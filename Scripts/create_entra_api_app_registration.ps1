<#
.SYNOPSIS
  Create (idempotently) the Entra app registration that lets the KoreNet MCP
  workload identity authenticate to the KoreNet API as a read-only AUDITOR via
  the federation added to AuthMiddleware.

.WHAT IT DOES
  1. Creates an app registration "KoreNet-API" with App ID URI api://korenet-api.
  2. Defines an application app-role (Auditor.Read) and creates its service principal.
  3. Resolves the MCP workload identity (mcp-korenet-sa, client-id below) and
     assigns the app-role to it (so it may request an app-only token).
  4. Prints the exact values for:
       KORENET_ENTRA_TENANT_ID
       KORENET_ENTRA_AUDIENCE
       KORENET_ENTRA_AUDITOR_CLIENT_IDS
       KORENET_API_SCOPE   (set on the MCP deployments)

.PREREQS
  - az CLI logged in as a user who can create app registrations + assign app roles
    (Application Administrator / Cloud Application Administrator, or Global Admin).
  - The MCP workload identity already exists (client-id default below).

.NOTES
  Re-running is safe: existing app/SP/role-assignment are detected and reused.
#>
[CmdletBinding()]
param(
    [string]$DisplayName = 'KoreNet-API',
    [string]$IdentifierUri = 'api://korenet-api',
    [string]$AppRoleValue = 'Auditor.Read',
    # The shared MCP workload-identity client-id (mcp-korenet-sa).
    [string]$McpClientId = 'fa3e9230-7400-47f2-8026-4588331f4689'
)

$ErrorActionPreference = 'Stop'

function Get-Json([string]$cmd) {
    $out = Invoke-Expression $cmd 2>$null
    if (-not $out) { return $null }
    return ($out | ConvertFrom-Json)
}

Write-Host '== Tenant ==' -ForegroundColor Cyan
$tenantId = (az account show --query tenantId -o tsv)
Write-Host "tenantId = $tenantId"

# --- 1. App registration -----------------------------------------------------
Write-Host "`n== App registration ($DisplayName) ==" -ForegroundColor Cyan
$app = Get-Json "az ad app list --identifier-uri `"$IdentifierUri`" -o json" | Select-Object -First 1
if (-not $app) {
    $app = Get-Json "az ad app list --display-name `"$DisplayName`" -o json" | Select-Object -First 1
}
if (-not $app) {
    Write-Host 'Creating app registration...'
    $app = Get-Json "az ad app create --display-name `"$DisplayName`" --sign-in-audience AzureADMyOrg -o json"
}
$appId = $app.appId
Write-Host "appId (client id) = $appId"

# Ensure the identifier URI is set.
$currentUris = @($app.identifierUris)
if ($currentUris -notcontains $IdentifierUri) {
    Write-Host "Setting identifier URI $IdentifierUri ..."
    az ad app update --id $appId --identifier-uris $IdentifierUri | Out-Null
}

# --- 2. Application app-role --------------------------------------------------
Write-Host "`n== App role ($AppRoleValue) ==" -ForegroundColor Cyan
$app = Get-Json "az ad app show --id $appId -o json"
$existingRole = $app.appRoles | Where-Object { $_.value -eq $AppRoleValue } | Select-Object -First 1
if ($existingRole) {
    $roleId = $existingRole.id
    Write-Host "App role exists: id=$roleId"
}
else {
    $roleId = [guid]::NewGuid().ToString()
    $roles = @(
        [ordered]@{
            allowedMemberTypes = @('Application')
            description        = 'Read-only AUDITOR access to KoreNet API (compliance/settlement/SLA reads).'
            displayName        = 'Auditor Read'
            id                 = $roleId
            isEnabled          = $true
            value              = $AppRoleValue
        }
    )
    $rolesFile = Join-Path $env:TEMP 'korenet_api_app_roles.json'
    ($roles | ConvertTo-Json -Depth 6) | Set-Content -Path $rolesFile -Encoding utf8
    Write-Host "Adding app role id=$roleId ..."
    az ad app update --id $appId --app-roles "@$rolesFile" | Out-Null
    Remove-Item $rolesFile -ErrorAction SilentlyContinue
}

# --- 3. Service principal for the API app ------------------------------------
Write-Host "`n== API service principal ==" -ForegroundColor Cyan
$apiSp = Get-Json "az ad sp show --id $appId -o json"
if (-not $apiSp) {
    Write-Host 'Creating service principal for API app...'
    $apiSp = Get-Json "az ad sp create --id $appId -o json"
}
$apiSpId = $apiSp.id
Write-Host "API SP objectId = $apiSpId"

# --- 4. Assign app role to the MCP workload identity -------------------------
Write-Host "`n== MCP workload identity ($McpClientId) ==" -ForegroundColor Cyan
$mcpSp = Get-Json "az ad sp show --id $McpClientId -o json"
if (-not $mcpSp) {
    throw "MCP workload identity service principal not found for client-id $McpClientId. Confirm the managed identity exists."
}
$mcpSpId = $mcpSp.id
Write-Host "MCP SP objectId = $mcpSpId"

# Check for an existing assignment of this app role.
$assignments = Get-Json "az rest --method GET --uri `"https://graph.microsoft.com/v1.0/servicePrincipals/$mcpSpId/appRoleAssignments`" -o json"
$already = $false
if ($assignments -and $assignments.value) {
    $already = [bool]($assignments.value | Where-Object { $_.appRoleId -eq $roleId -and $_.resourceId -eq $apiSpId })
}
if ($already) {
    Write-Host 'App-role assignment already present.'
}
else {
    Write-Host 'Assigning Auditor.Read app role to MCP identity...'
    $body = @{ principalId = $mcpSpId; resourceId = $apiSpId; appRoleId = $roleId } | ConvertTo-Json -Compress
    $bodyFile = Join-Path $env:TEMP 'korenet_approle_assignment.json'
    $body | Set-Content -Path $bodyFile -Encoding utf8
    az rest --method POST `
        --uri "https://graph.microsoft.com/v1.0/servicePrincipals/$mcpSpId/appRoleAssignments" `
        --headers 'Content-Type=application/json' `
        --body "@$bodyFile" | Out-Null
    Remove-Item $bodyFile -ErrorAction SilentlyContinue
}

# --- 5. Output the env values ------------------------------------------------
Write-Host "`n================ SET THESE ON korenet-api ================" -ForegroundColor Green
Write-Host "KORENET_ENTRA_TENANT_ID          = $tenantId"
Write-Host "KORENET_ENTRA_AUDIENCE           = $appId"
Write-Host "   (if app-only tokens arrive with aud=$IdentifierUri instead of the"
Write-Host "    client id, set KORENET_ENTRA_AUDIENCE to $IdentifierUri)"
Write-Host "KORENET_ENTRA_AUDITOR_CLIENT_IDS = $McpClientId"
Write-Host ''
Write-Host "================ SET THIS ON THE MCP DEPLOYMENTS ================" -ForegroundColor Green
Write-Host "KORENET_API_SCOPE = $IdentifierUri/.default"
Write-Host ''
Write-Host 'Then tell the assistant these values and it will set them on korenet-api +' -ForegroundColor Yellow
Write-Host 'the three MCP deployments and run the live read test.' -ForegroundColor Yellow
