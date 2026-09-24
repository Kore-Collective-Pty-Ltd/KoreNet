<#
stores an Azure service principal JSON into Azure Key Vault secrets.
Usage:
  pwsh -NoProfile -File scripts\store_azure_sp_to_keyvault.ps1 -JsonPath ".\secrets\azure_sp.json" -KeyVaultName koreconfigsa

Security notes:
- This script does NOT log secret values. It requires the Azure CLI (`az`) and an authenticated session.
- Do NOT commit real secret files to git. Use a local `.secrets/` folder and add it to .gitignore (this repo likely already ignores secrets).
- Consider using managed identities or Key Vault references from your deployment platform instead of distributing client secrets.
#>
param(
    [Parameter(Mandatory=$true)][string]$JsonPath,
    [Parameter(Mandatory=$true)][string]$KeyVaultName,
    [switch]$DryRun
)

function Ensure-AzCliLoggedIn {
    try {
        az account show > $null 2>&1
        if ($LASTEXITCODE -ne 0) { throw 'not-logged-in' }
        return $true
    }
    catch {
        Write-Host 'Azure CLI not authenticated. Please run: az login' -ForegroundColor Yellow
        return $false
    }
}

if (-not (Test-Path -Path $JsonPath)) {
    Write-Error "JSON file not found: $JsonPath"
    exit 2
}

$raw = Get-Content -Raw -Path $JsonPath
try { $obj = $raw | ConvertFrom-Json } catch { Write-Error 'Invalid JSON'; exit 3 }

if (-not $DryRun) {
    if (-not (Ensure-AzCliLoggedIn)) { exit 4 }
}

$map = @{
    clientId = $obj.clientId
    clientSecret = $obj.clientSecret
    subscriptionId = $obj.subscriptionId
    tenantId = $obj.tenantId
    activeDirectoryEndpointUrl = $obj.activeDirectoryEndpointUrl
    resourceManagerEndpointUrl = $obj.resourceManagerEndpointUrl
    activeDirectoryGraphResourceId = $obj.activeDirectoryGraphResourceId
    sqlManagementEndpointUrl = $obj.sqlManagementEndpointUrl
    galleryEndpointUrl = $obj.galleryEndpointUrl
    managementEndpointUrl = $obj.managementEndpointUrl
}

# Normalize and write each value as a Key Vault secret
foreach ($key in $map.Keys) {
    $value = $map[$key]
    if ([string]::IsNullOrWhiteSpace($value)) { Write-Host "Skipping empty: $key"; continue }
    # secret name: azure-sp-<key> (lowercase, replace _ with -)
    $secretName = ('azure-sp-' + $key).ToLower().Replace('_','-')

    if ($DryRun) {
        Write-Host "[DRYRUN] Would set secret: $secretName (value omitted) in vault: $KeyVaultName"
        continue
    }

    Write-Host "Setting secret: $secretName in vault: $KeyVaultName"
    $escaped = $value -replace '"','\"'    # minimal escaping

    $cmd = @(
        'az', 'keyvault', 'secret', 'set',
        '--vault-name', $KeyVaultName,
        '--name', $secretName,
        '--value', $value
    ) -join ' '

    $proc = Start-Process -FilePath az -ArgumentList @('keyvault','secret','set','--vault-name',$KeyVaultName,'--name',$secretName,'--value',$value) -NoNewWindow -Wait -PassThru -ErrorAction SilentlyContinue
    if ($proc.ExitCode -ne 0) {
        Write-Error "Failed to set secret $secretName (az exit $($proc.ExitCode)). Ensure az CLI is available and you're authenticated."; exit 5
    }
}

Write-Host 'All secrets set.' -ForegroundColor Green
