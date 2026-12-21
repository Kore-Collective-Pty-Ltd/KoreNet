#Requires -Version 7.2

[CmdletBinding()]
param(
    [ValidateSet('Status', 'Stop')]
    [string]$Mode = 'Status',

    [string]$InventoryPath = (Join-Path $PSScriptRoot '..\config\governance\system-autonomy-identities.v1.json'),

    [string]$ExpectedInventorySha256 = ''
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

$StopConfirmation = 'STOP KORENET SYSTEM AUTONOMY'
$GraphRoot = 'https://graph.microsoft.com/v1.0'

function Invoke-AzJson {
    param([Parameter(Mandatory)][string[]]$Arguments)

    $output = & az @Arguments --only-show-errors --output json
    if ($LASTEXITCODE -ne 0) {
        throw "Azure CLI failed: az $($Arguments -join ' ')"
    }

    if ([string]::IsNullOrWhiteSpace(($output -join "`n"))) {
        return $null
    }

    return ($output -join "`n") | ConvertFrom-Json -Depth 20
}

function Get-ServicePrincipal {
    param([Parameter(Mandatory)][string]$ObjectId)

    $uri = "$GraphRoot/servicePrincipals/$ObjectId`?`$select=id,appId,displayName,accountEnabled,servicePrincipalType"
    return Invoke-AzJson -Arguments @('rest', '--method', 'GET', '--uri', $uri)
}

if (-not (Get-Command az -ErrorAction SilentlyContinue)) {
    throw 'Azure CLI is required.'
}

$resolvedInventoryPath = (Resolve-Path -LiteralPath $InventoryPath).Path
$inventoryBytes = [System.IO.File]::ReadAllBytes($resolvedInventoryPath)
$actualInventorySha256 = [Convert]::ToHexString(
    [Security.Cryptography.SHA256]::HashData($inventoryBytes)
).ToLowerInvariant()
$inventory = [Text.Encoding]::UTF8.GetString($inventoryBytes) | ConvertFrom-Json -Depth 20

if ($inventory.schemaVersion -ne 1) {
    throw "Unsupported inventory schemaVersion '$($inventory.schemaVersion)'."
}
if ([string]::IsNullOrWhiteSpace([string]$inventory.tenantId)) {
    throw 'Inventory tenantId is required.'
}
if ([string]::IsNullOrWhiteSpace([string]$inventory.ownerObjectId)) {
    throw 'Inventory ownerObjectId is required.'
}
if (-not $inventory.coverageComplete) {
    throw 'Inventory coverageComplete must be true. Refusing an incomplete system-autonomy boundary.'
}
if (@($inventory.unresolvedSurfaces).Count -ne 0) {
    throw 'Inventory contains unresolved autonomy surfaces. Refusing partial enforcement.'
}
if (@($inventory.servicePrincipals).Count -eq 0) {
    throw 'Inventory servicePrincipals must contain at least one autonomous identity.'
}

if ($Mode -eq 'Stop') {
    if ($ExpectedInventorySha256 -notmatch '^[0-9a-fA-F]{64}$') {
        throw 'Stop mode requires -ExpectedInventorySha256 with the reviewed inventory SHA-256.'
    }
    if ($ExpectedInventorySha256.ToLowerInvariant() -cne $actualInventorySha256) {
        throw "Inventory hash mismatch. Expected $ExpectedInventorySha256, actual $actualInventorySha256."
    }
}

$account = Invoke-AzJson -Arguments @('account', 'show')
if ($account.tenantId -ne $inventory.tenantId) {
    throw "Azure CLI tenant '$($account.tenantId)' does not match inventory tenant '$($inventory.tenantId)'."
}
if ($account.user.type -ne 'user') {
    throw "Owner CLI requires interactive user authentication; '$($account.user.type)' is not allowed."
}

$signedInUser = Invoke-AzJson -Arguments @(
    'rest', '--method', 'GET', '--uri', "$GraphRoot/me?`$select=id,displayName,userPrincipalName"
)
if ($signedInUser.id -ne $inventory.ownerObjectId) {
    throw "Signed-in Entra object '$($signedInUser.id)' is not the configured owner."
}

$seenObjectIds = [Collections.Generic.HashSet[string]]::new([StringComparer]::OrdinalIgnoreCase)
$principals = foreach ($entry in @($inventory.servicePrincipals)) {
    $objectId = [string]$entry.objectId
    if ($objectId -notmatch '^[0-9a-fA-F-]{36}$') {
        throw "Invalid service-principal objectId '$objectId'."
    }
    if (-not $seenObjectIds.Add($objectId)) {
        throw "Duplicate service-principal objectId '$objectId'."
    }

    $principal = Get-ServicePrincipal -ObjectId $objectId
    if ($principal.appId -ne $entry.appId) {
        throw "Inventory appId mismatch for '$objectId'."
    }
    if ($principal.servicePrincipalType -notin @('Application', 'ManagedIdentity')) {
        throw "Unsupported servicePrincipalType '$($principal.servicePrincipalType)' for '$objectId'."
    }

    [pscustomobject]@{
        ObjectId = $principal.id
        AppId = $principal.appId
        DisplayName = $principal.displayName
        Surface = [string]$entry.surface
        ServicePrincipalType = $principal.servicePrincipalType
        AccountEnabled = [bool]$principal.accountEnabled
    }
}

Write-Host "Owner: $($signedInUser.displayName) <$($signedInUser.userPrincipalName)>"
Write-Host "Tenant: $($inventory.tenantId)"
Write-Host "Inventory SHA-256: $actualInventorySha256"
$principals | Sort-Object Surface, DisplayName | Format-Table Surface, DisplayName, ServicePrincipalType, AccountEnabled

if ($Mode -eq 'Status') {
    return
}

$confirmation = Read-Host "Type exactly: $StopConfirmation"
if ($confirmation -cne $StopConfirmation) {
    throw 'Confirmation mismatch. No identities were changed.'
}

$failures = [Collections.Generic.List[object]]::new()
foreach ($principal in $principals) {
    if (-not $principal.AccountEnabled) {
        Write-Host "Already stopped: $($principal.DisplayName) [$($principal.Surface)]"
        continue
    }

    try {
        $body = '{"accountEnabled":false}'
        $null = Invoke-AzJson -Arguments @(
            'rest', '--method', 'PATCH',
            '--uri', "$GraphRoot/servicePrincipals/$($principal.ObjectId)",
            '--headers', 'Content-Type=application/json',
            '--body', $body
        )
        $verified = Get-ServicePrincipal -ObjectId $principal.ObjectId
        if ($verified.accountEnabled -ne $false) {
            throw 'Graph verification still reports accountEnabled=true.'
        }
        Write-Host "Stopped: $($principal.DisplayName) [$($principal.Surface)]"
    }
    catch {
        $failures.Add([pscustomobject]@{
            ObjectId = $principal.ObjectId
            DisplayName = $principal.DisplayName
            Surface = $principal.Surface
            Error = $_.Exception.Message
        })
    }
}

if ($failures.Count -gt 0) {
    $failures | Format-Table Surface, DisplayName, ObjectId, Error -Wrap
    throw "SYSTEM AUTONOMY STOP INCOMPLETE: $($failures.Count) identity operation(s) failed."
}

Write-Host 'SYSTEM AUTONOMY STOPPED: all inventoried autonomous identities are disabled.'
Write-Host 'Previously issued access tokens can remain valid until expiry; downstream write boundaries must reject them.'