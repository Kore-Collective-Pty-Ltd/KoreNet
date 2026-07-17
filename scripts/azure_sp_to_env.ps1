<#
Generates a .env file from an Azure service principal JSON file.
Usage:
  pwsh -NoProfile -File scripts\azure_sp_to_env.ps1 -JsonPath ".\secrets\azure_sp.json" -OutFile ".env.sp"

Security notes: Do not commit the generated .env to git. Store it securely or populate environment variables in your CI/CD secret store.
#>
param(
    [Parameter(Mandatory=$true)][string]$JsonPath,
    [Parameter(Mandatory=$true)][string]$OutFile,
    [switch]$DryRun
)

if (-not (Test-Path -Path $JsonPath)) {
    Write-Error "JSON file not found: $JsonPath"
    exit 2
}

$raw = Get-Content -Raw -Path $JsonPath
try { $obj = $raw | ConvertFrom-Json } catch { Write-Error 'Invalid JSON'; exit 3 }

$lines = @()
$lines += "AZURE_CLIENT_ID=$($obj.clientId)"
$lines += "AZURE_CLIENT_SECRET=$($obj.clientSecret)"
$lines += "AZURE_SUBSCRIPTION_ID=$($obj.subscriptionId)"
$lines += "AZURE_TENANT_ID=$($obj.tenantId)"
$lines += "AZURE_RESOURCE_MANAGER_ENDPOINT=$($obj.resourceManagerEndpointUrl)"
$lines += "AZURE_ACTIVE_DIRECTORY_ENDPOINT=$($obj.activeDirectoryEndpointUrl)"

if ($DryRun) {
    Write-Host "[DRYRUN] Would write to $OutFile with the following keys:" -ForegroundColor Yellow
    $lines | ForEach-Object { Write-Host $_ -ForegroundColor Gray }
    return
}

$dir = Split-Path -Parent $OutFile
if ($dir -and -not (Test-Path $dir)) { New-Item -ItemType Directory -Path $dir | Out-Null }

# write file with restricted ACL
$bytes = [System.Text.Encoding]::UTF8.GetBytes(($lines -join "`n") + "`n")
[System.IO.File]::WriteAllBytes($OutFile, $bytes)

# make file readable only by the current user (Windows)
try {
    $acl = Get-Acl -Path $OutFile
    $currentUser = [System.Security.Principal.WindowsIdentity]::GetCurrent().Name
    $acl.SetAccessRuleProtection($true, $false)
    $rule = New-Object System.Security.AccessControl.FileSystemAccessRule($currentUser, 'FullControl', 'ContainerInherit,ObjectInherit', 'None', 'Allow')
    $acl.SetAccessRule($rule)
    Set-Acl -Path $OutFile -AclObject $acl
} catch {
    Write-Warning "Unable to set strict ACL on $OutFile. Please secure the file manually."
}

Write-Host "Wrote env file to $OutFile" -ForegroundColor Green
