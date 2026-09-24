#!/usr/bin/env pwsh
<#!
.SYNOPSIS
    Rotate Sentinel Log Analytics shared key with verification and Key Vault sync.

.DESCRIPTION
    - Captures pre/post hashes of workspace primary/secondary keys.
    - Attempts primary rotation using ARM endpoint variants.
    - Declares success only if primary hash changed.
    - Always syncs workspace ID secrets in Key Vault.
    - If primary rotation does not occur, defaults to setting active Key Vault key to secondary.
#>

[CmdletBinding()]
param(
    [string]$ResourceGroup = "korenetprod",
    [string]$WorkspaceName = "workspace-korenetprodzNC4",
    [string]$VaultName = "koreconfigsa",
    [switch]$DisableSecondaryFallback
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

function Get-Hash {
    param([Parameter(Mandatory = $true)][string]$Value)
    [System.BitConverter]::ToString(
        (New-Object System.Security.Cryptography.SHA256Managed).ComputeHash(
            [System.Text.Encoding]::UTF8.GetBytes($Value)
        )
    ).Replace('-', '').ToLower()
}

function Get-WorkspaceKeys {
    param([string]$RG, [string]$WS)
    $raw = az monitor log-analytics workspace get-shared-keys -g $RG -n $WS 2>&1
    if ($LASTEXITCODE -ne 0) { throw "Failed to get workspace keys: $raw" }
    return ($raw | ConvertFrom-Json)
}

function Set-KvSecret {
    param([string]$KV, [string]$Name, [string]$Value)
    $r = az keyvault secret set --vault-name $KV --name $Name --value $Value --only-show-errors 2>&1
    if ($LASTEXITCODE -ne 0) { throw "Failed to set Key Vault secret '$Name': $r" }
}

function Try-PrimaryRotation {
    param([string]$SubId, [string]$RG, [string]$WS)

    $base = "https://management.azure.com/subscriptions/$SubId/resourceGroups/$RG/providers/Microsoft.OperationalInsights/workspaces/$WS"
    $attempts = @(
        @{ uri = "$base/regenerateSharedKey?api-version=2022-10-01"; body = '{"keyType":"primarySharedKey"}' },
        @{ uri = "$base/regenerateSharedKey?api-version=2022-10-01"; body = '{"keyName":"primarySharedKey"}' },
        @{ uri = "$base/regenerateSharedKey?api-version=2020-08-01"; body = '{"keyType":"primarySharedKey"}' },
        @{ uri = "$base/sharedKeys?api-version=2020-08-01"; body = '{"keyName":"primary"}' }
    )

    foreach ($a in $attempts) {
        try {
            $null = az rest --method post --uri $a.uri --headers "Content-Type=application/json" --body $a.body --only-show-errors 2>&1
            Write-Host "  [rotate-attempt] called: $($a.uri)" -ForegroundColor DarkGray
        }
        catch {
            Write-Host "  [rotate-attempt] failed: $($a.uri)" -ForegroundColor DarkYellow
        }
    }
}

Write-Host "`n==> Step 1: Capture baseline hashes" -ForegroundColor Cyan
$subId = az account show --query id -o tsv
if (-not $subId) { throw "Unable to resolve active Azure subscription." }

$workspaceId = az monitor log-analytics workspace show -g $ResourceGroup -n $WorkspaceName --query customerId -o tsv
if (-not $workspaceId) { throw "Unable to resolve workspace customerId." }

$before = Get-WorkspaceKeys -RG $ResourceGroup -WS $WorkspaceName
if (-not $before.primarySharedKey -or -not $before.secondarySharedKey) {
    throw "Workspace primary/secondary keys unavailable."
}

$beforePrimaryHash = Get-Hash -Value $before.primarySharedKey
$beforeSecondaryHash = Get-Hash -Value $before.secondarySharedKey

Write-Host "  Workspace ID        : $workspaceId"
Write-Host "  Primary Hash (pre)  : $beforePrimaryHash"
Write-Host "  Secondary Hash (pre): $beforeSecondaryHash"

Write-Host "`n==> Step 2: Attempt primary rotation" -ForegroundColor Cyan
Try-PrimaryRotation -SubId $subId -RG $ResourceGroup -WS $WorkspaceName

Write-Host "`n==> Step 3: Verify primary hash change" -ForegroundColor Cyan
$after = Get-WorkspaceKeys -RG $ResourceGroup -WS $WorkspaceName
$afterPrimaryHash = Get-Hash -Value $after.primarySharedKey
$afterSecondaryHash = Get-Hash -Value $after.secondarySharedKey
$primaryRotated = $afterPrimaryHash -ne $beforePrimaryHash

Write-Host "  Primary Hash (post)  : $afterPrimaryHash"
Write-Host "  Secondary Hash (post): $afterSecondaryHash"

Write-Host "`n==> Step 4: Sync Key Vault secrets" -ForegroundColor Cyan
Set-KvSecret -KV $VaultName -Name "SENTINEL-WORKSPACE-ID" -Value $workspaceId
Set-KvSecret -KV $VaultName -Name "AZURE-LOG-ANALYTICS-WORKSPACE-ID" -Value $workspaceId

$resultMode = ""
if ($primaryRotated) {
    Set-KvSecret -KV $VaultName -Name "SENTINEL-SHARED-KEY" -Value $after.primarySharedKey
    Set-KvSecret -KV $VaultName -Name "AZURE-LOG-ANALYTICS-SHARED-KEY" -Value $after.primarySharedKey
    $resultMode = "PRIMARY_ROTATED_AND_ACTIVE"
}
else {
    if ($DisableSecondaryFallback) {
        throw "Primary did not rotate and secondary fallback disabled."
    }

    Set-KvSecret -KV $VaultName -Name "SENTINEL-SHARED-KEY" -Value $after.secondarySharedKey
    Set-KvSecret -KV $VaultName -Name "AZURE-LOG-ANALYTICS-SHARED-KEY" -Value $after.secondarySharedKey
    $resultMode = "PRIMARY_UNCHANGED_ACTIVE_SWITCHED_TO_SECONDARY"
}

$active = az keyvault secret show --vault-name $VaultName --name "SENTINEL-SHARED-KEY" --query value -o tsv
if (-not $active) { throw "Failed to verify SENTINEL-SHARED-KEY value." }
$activeHash = Get-Hash -Value $active

Write-Host "`n══════════════════════════════════════════════════════════════" -ForegroundColor DarkCyan
Write-Host "  SENTINEL LOG ANALYTICS KEY MAINTENANCE COMPLETE" -ForegroundColor Cyan
Write-Host "  Resource Group : $ResourceGroup" -ForegroundColor White
Write-Host "  Workspace      : $WorkspaceName" -ForegroundColor White
Write-Host "  Vault          : $VaultName" -ForegroundColor White
Write-Host "  Result         : $resultMode" -ForegroundColor White
Write-Host "  Active Key Hash: $activeHash" -ForegroundColor White
Write-Host "══════════════════════════════════════════════════════════════`n" -ForegroundColor DarkCyan
