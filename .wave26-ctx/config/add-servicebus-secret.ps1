# add-servicebus-secret.ps1
# Store Azure Service Bus connection string in KoreNet Key Vault using all
# supported alias names consumed by modules.

param(
    [string]$VaultName = "koreconfigsa",
    [string]$DefaultNamespace = "korenet-prod",
    [string]$DefaultResourceGroup = "korenet-prod-rg"
)

$ErrorActionPreference = "Stop"

$script:AzExe = $null

$secretNames = @(
    "SERVICEBUS-CONNECTION-STRING",
    "SERVICE-BUS-CONNECTION-STRING",
    "ServiceBus-ConnectionString"
)

function Write-Info([string]$msg) { Write-Host "[INFO] $msg" -ForegroundColor Cyan }
function Write-Ok([string]$msg) { Write-Host "[OK]   $msg" -ForegroundColor Green }
function Write-Warn([string]$msg) { Write-Host "[WARN] $msg" -ForegroundColor Yellow }
function Write-Err([string]$msg) { Write-Host "[ERR]  $msg" -ForegroundColor Red }

function Resolve-AzCli {
    $cmd = Get-Command az -ErrorAction SilentlyContinue
    if ($cmd) { return $cmd.Source }

    $fallbacks = @(
        "C:\\Program Files\\Microsoft SDKs\\Azure\\CLI2\\wbin\\az.cmd",
        "C:\\Program Files (x86)\\Microsoft SDKs\\Azure\\CLI2\\wbin\\az.cmd"
    )

    foreach ($candidate in $fallbacks) {
        if (Test-Path $candidate) { return $candidate }
    }

    return $null
}

function Invoke-Az {
    param(
        [Parameter(ValueFromRemainingArguments = $true)]
        [string[]]$Args
    )

    if (-not $script:AzExe) {
        throw "Azure CLI executable is not resolved."
    }

    & $script:AzExe @Args
}

function Ensure-AzCli {
    $resolved = Resolve-AzCli
    if (-not $resolved) {
        throw "Azure CLI not found. Install from https://aka.ms/InstallAzureCLIDirect"
    }

    $script:AzExe = $resolved
    $null = Invoke-Az version --output none
    Write-Ok "Azure CLI detected at: $script:AzExe"
}

function Ensure-AzLogin {
    $account = Invoke-Az account show 2>$null
    if (-not $account) {
        Write-Warn "Not logged into Azure. Launching az login..."
        Invoke-Az login --output none | Out-Null
    }

    $current = Invoke-Az account show --output json | ConvertFrom-Json
    Write-Ok "Logged in as: $($current.user.name)"
    Write-Ok "Subscription: $($current.name) ($($current.id))"
}

function Get-ServiceBusConnectionString {
    $useExisting = Read-Host "Retrieve from existing Service Bus namespace? (y/N)"
    if ($useExisting -match '^[Yy]$') {
        $namespace = Read-Host "Namespace name (default: $DefaultNamespace)"
        if ([string]::IsNullOrWhiteSpace($namespace)) { $namespace = $DefaultNamespace }

        $resourceGroup = Read-Host "Resource group (default: $DefaultResourceGroup)"
        if ([string]::IsNullOrWhiteSpace($resourceGroup)) { $resourceGroup = $DefaultResourceGroup }

        Write-Info "Fetching RootManageSharedAccessKey primary connection string..."
        $conn = Invoke-Az servicebus namespace authorization-rule keys list `
            --resource-group $resourceGroup `
            --namespace-name $namespace `
            --name RootManageSharedAccessKey `
            --query primaryConnectionString `
            --output tsv

        if ([string]::IsNullOrWhiteSpace($conn)) {
            throw "Failed to retrieve connection string for namespace '$namespace' in resource group '$resourceGroup'."
        }

        Write-Ok "Connection string retrieved from namespace '$namespace'"
        return $conn
    }

    Write-Info "Paste Service Bus connection string:"
    Write-Host "Format: Endpoint=sb://<namespace>.servicebus.windows.net/;SharedAccessKeyName=...;SharedAccessKey=..." -ForegroundColor Gray
    $manual = Read-Host

    if ([string]::IsNullOrWhiteSpace($manual)) {
        throw "Connection string cannot be empty."
    }

    if ($manual -notmatch '^Endpoint=sb://.*\.servicebus\.windows\.net/;.*SharedAccessKeyName=.*;SharedAccessKey=.*$') {
        throw "Invalid connection string format."
    }

    Write-Ok "Connection string format validated"
    return $manual
}

function Set-KeyVaultSecrets([string]$conn) {
    $stored = @()
    $failed = @()
    foreach ($name in $secretNames) {
        try {
            Write-Info "Setting Key Vault secret: $name"
            $result = Invoke-Az keyvault secret set `
                --vault-name $VaultName `
                --name $name `
                --value $conn `
                --output json | ConvertFrom-Json

            $stored += [PSCustomObject]@{
                Name    = $name
                Version = ($result.id -split '/')[-1]
                Created = $result.attributes.created
            }
        }
        catch {
            $failed += [PSCustomObject]@{ Name = $name; Error = $_.Exception.Message }
            Write-Warn "Failed to set secret '$name': $($_.Exception.Message)"
        }
    }

    Write-Ok "Stored $($stored.Count) Service Bus secret aliases in Key Vault '$VaultName'"
    foreach ($item in $stored) {
        Write-Host "  - $($item.Name) (version: $($item.Version))" -ForegroundColor Gray
    }

    if ($failed.Count -gt 0) {
        Write-Warn "Failed aliases: $($failed.Count)"
        foreach ($f in $failed) {
            Write-Host "  - $($f.Name)" -ForegroundColor Yellow
        }
    }
}

function Verify-Secrets {
    $verify = Read-Host "Verify stored values? (y/N)"
    if ($verify -notmatch '^[Yy]$') { return }

    foreach ($name in $secretNames) {
        $val = Invoke-Az keyvault secret show `
            --vault-name $VaultName `
            --name $name `
            --query value `
            --output tsv

        if ([string]::IsNullOrWhiteSpace($val)) {
            Write-Err "Missing/empty value for secret: $name"
            continue
        }

        $masked = $val -replace '(Endpoint=sb://[^;]+).*', '$1;...'
        Write-Ok "Verified $name => $masked"
    }
}

try {
    Write-Host "============================================================" -ForegroundColor Cyan
    Write-Host "KoreNet Service Bus Key Vault Seeder" -ForegroundColor Cyan
    Write-Host "Vault: $VaultName" -ForegroundColor Cyan
    Write-Host "============================================================" -ForegroundColor Cyan

    Ensure-AzCli
    Ensure-AzLogin

    $connectionString = Get-ServiceBusConnectionString
    Set-KeyVaultSecrets -conn $connectionString

    Write-Host "" 
    Write-Host "Environment references:" -ForegroundColor White
    Write-Host "  SERVICEBUS_CONNECTION_STRING" -ForegroundColor Yellow
    Write-Host "  SERVICE_BUS_CONNECTION_STRING" -ForegroundColor Yellow
    Write-Host "  ConnectionStrings__ServiceBus" -ForegroundColor Yellow
    Write-Host "  servicebus-connection-string" -ForegroundColor Yellow
    Write-Host "" 
    Write-Host "Key Vault references (examples):" -ForegroundColor White
    Write-Host "  @Microsoft.KeyVault(VaultName=$VaultName;SecretName=ServiceBus-ConnectionString)" -ForegroundColor Gray
    Write-Host "  @Microsoft.KeyVault(VaultName=$VaultName;SecretName=SERVICEBUS-CONNECTION-STRING)" -ForegroundColor Gray

    Verify-Secrets

    Write-Host ""
    Write-Ok "Done. Service Bus connection string aliases are stored in Key Vault '$VaultName'."
}
catch {
    Write-Err $_.Exception.Message
    exit 1
}
