<#
Interactive runner for storing Azure service principal JSON into Key Vault.
Prompts for JSON path and Key Vault name, shows a masked preview, asks for confirmation, and calls the store script.

Usage:
  pwsh -NoProfile -File scripts\run_store_azure_sp_interactive.ps1
  pwsh -NoProfile -File scripts\run_store_azure_sp_interactive.ps1 -JsonPath ".\.secrets\\azure_sp.json" -KeyVaultName koreconfigsa -DryRun

This script never prints the clientSecret in cleartext; it masks it in the preview.
#>
param(
    [string]$JsonPath = ".\secrets\azure_sp.template.json",
    [string]$KeyVaultName,
    [switch]$DryRun,
    [switch]$AutoConfirm
)

function MaskSecret([string]$s) {
    if ([string]::IsNullOrEmpty($s)) { return '<empty>' }
    if ($s.Length -le 4) { return '****' }
    return ('****' + $s.Substring($s.Length - 4))
}

if (-not (Test-Path -Path $JsonPath)) {
    Write-Error "JSON file not found: $JsonPath"
    exit 2
}

$raw = Get-Content -Raw -Path $JsonPath
try { $obj = $raw | ConvertFrom-Json } catch { Write-Error 'Invalid JSON'; exit 3 }

Write-Host "Found JSON: $JsonPath"
Write-Host "Preview (sensitive values masked):"
Write-Host "  clientId: $($obj.clientId)"
Write-Host "  clientSecret: $(MaskSecret $obj.clientSecret)"
Write-Host "  subscriptionId: $($obj.subscriptionId)"
Write-Host "  tenantId: $($obj.tenantId)"

if (-not $KeyVaultName) {
    $KeyVaultName = Read-Host 'Enter target Key Vault name (e.g. koreconfigsa)'
}

Write-Host "Target Key Vault: $KeyVaultName"
if (-not $AutoConfirm) {
    $ans = Read-Host 'Proceed to store values into Key Vault? (y/N)'
    if ($ans.ToLower() -ne 'y' -and $ans.ToLower() -ne 'yes') { Write-Host 'Aborted by user.'; exit 0 }
}

$storeScript = Join-Path $PSScriptRoot 'store_azure_sp_to_keyvault.ps1'
if (-not (Test-Path $storeScript)) { Write-Error "Required helper not found: $storeScript"; exit 4 }

$params = @{ JsonPath = $JsonPath; KeyVaultName = $KeyVaultName }
if ($DryRun) { $params.DryRun = $true }

Write-Host "Invoking store script (DryRun=$DryRun)" -ForegroundColor Cyan
try {
    & $storeScript @params
} catch {
    Write-Error "Store script failed: $_"
    exit 5
}

Write-Host 'Runner completed.' -ForegroundColor Green
