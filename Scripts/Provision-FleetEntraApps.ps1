<#
.SYNOPSIS
    Provision Entra app registrations for KoreNet fleet bots pending Entra (operator: bryan@korenet.cloud).
#>
[CmdletBinding()]
param(
    [string]$KeyVaultName = "koreconfigsa"
)

Set-StrictMode -Version 2
$ErrorActionPreference = "Stop"

$RepoRoot = Split-Path $PSScriptRoot -Parent
$PendingFile = Join-Path $RepoRoot "infra\agent-registry\pending-entra.json"
$ResultsFile = Join-Path $RepoRoot "infra\agent-registry\provision-results.json"

$Pending = Get-Content -Raw -Path $PendingFile | ConvertFrom-Json
$Operator = (az ad signed-in-user show --query userPrincipalName -o tsv).Trim()
Write-Host "Operator: $Operator" -ForegroundColor Cyan

function Get-ExistingAppId {
    param([string]$DisplayName)
    $matches = az ad app list --display-name $DisplayName --query "[].appId" -o tsv 2>$null
    if ($matches) { return ($matches | Select-Object -First 1).Trim() }
    return $null
}

function New-KoreNetBotApp {
    param([string]$Slug, [string]$DisplayName)

    Write-Host ">> $DisplayName ($Slug)" -ForegroundColor Cyan
    $appId = Get-ExistingAppId -DisplayName $DisplayName
    $objectId = $null

    if ($appId) {
        Write-Host "  [ok] Reusing existing appId $appId" -ForegroundColor Yellow
        $objectId = (az ad app show --id $appId --query id -o tsv).Trim()
    } else {
        $app = az ad app create --display-name $DisplayName --sign-in-audience AzureADMyOrg -o json | ConvertFrom-Json
        $appId = $app.appId
        $objectId = $app.id
        az ad sp create --id $appId | Out-Null
        az ad app update --id $appId --identifier-uris "api://teams-bot.korenet.cloud/$appId" | Out-Null
        Write-Host "  [ok] Created appId $appId" -ForegroundColor Green
    }

    $spExists = az ad sp show --id $appId -o tsv 2>$null
    if (-not $spExists) { az ad sp create --id $appId | Out-Null }

    $cred = az ad app credential reset --id $appId --display-name "KoreNet Bot Framework" --years 2 --append -o json | ConvertFrom-Json

    $result = [ordered]@{
        slug          = $Slug
        displayName   = $DisplayName
        appId         = $appId
        objectId      = $objectId
        secret        = $cred.password
        provisionedAt = (Get-Date).ToUniversalTime().ToString("o")
        provisionedBy = $Operator
        provisioned   = $true
    }

    if ($KeyVaultName) {
        try {
            $secretName = "bot-secret-$Slug"
            az keyvault secret set --vault-name $KeyVaultName --name $secretName --value $cred.password -o none 2>$null | Out-Null
            if ($LASTEXITCODE -eq 0) {
                $result.keyVaultSecret = $secretName
                Write-Host "  [ok] Key Vault: $KeyVaultName/$secretName" -ForegroundColor Green
            }
        } catch {
            Write-Warning "  Key Vault skipped: $_"
        }
    }

    return [pscustomobject]$result
}

$results = @()
foreach ($entry in $Pending.agents) {
    $results += New-KoreNetBotApp -Slug $entry.slug -DisplayName $entry.displayName
}

$payload = [ordered]@{
    provisionedAt = (Get-Date).ToUniversalTime().ToString("o")
    provisionedBy = $Operator
    tenantId      = (az account show --query tenantId -o tsv).Trim()
    keyVault      = $KeyVaultName
    agents        = $results
}

$payload | ConvertTo-Json -Depth 6 | Set-Content -Path $ResultsFile -Encoding UTF8
Write-Host "Wrote $ResultsFile ($($results.Count) agents)" -ForegroundColor Green
