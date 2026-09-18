<#
.SYNOPSIS
    Sets the FNB inbound-webhook shared secret.

.DESCRIPTION
    Prompts for the secret locally, stores it in Key Vault and in the
    korenet-secrets Kubernetes secret, and prints only a fingerprint.

    The value is never echoed, never written to disk, and never leaves this
    machine except to Key Vault and the cluster. Run it yourself — do not paste
    the secret into a chat window.

    Use -Generate to create a strong random secret instead of typing one.
    Use FNB's value if they issue the shared secret; otherwise generate.
#>
[CmdletBinding()]
param(
    [string] $VaultName  = 'kv-edge-fnb',
    [string] $SecretName = 'FNB-WEBHOOK-SECRET',
    [string] $Namespace  = 'default',
    [string] $K8sSecret  = 'korenet-secrets',
    [string] $K8sKey     = 'FNB_WEBHOOK_SECRET',
    [string] $Context    = 'akskoreneet',
    [switch] $Generate
)

$ErrorActionPreference = 'Stop'

# $ErrorActionPreference does not trap native-command exit codes, so every az/kubectl
# call has to be checked explicitly or a failed write reports success.
function Assert-NativeSuccess([string] $What) {
    if ($LASTEXITCODE -ne 0) { throw "$What failed with exit code $LASTEXITCODE." }
}

function Get-PlainText([System.Security.SecureString] $s) {
    $p = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($s)
    try { [Runtime.InteropServices.Marshal]::PtrToStringBSTR($p) }
    finally { [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($p) }
}

if ($Generate) {
    $bytes = [byte[]]::new(36)
    [System.Security.Cryptography.RandomNumberGenerator]::Fill($bytes)
    $plain = [Convert]::ToBase64String($bytes).TrimEnd('=').Replace('+', '-').Replace('/', '_')
    Write-Host 'Generated a 288-bit random secret.' -ForegroundColor Green
}
else {
    $a = Read-Host -AsSecureString 'FNB webhook secret'
    $b = Read-Host -AsSecureString 'Confirm'
    $plain = Get-PlainText $a
    if ($plain -cne (Get-PlainText $b)) { throw 'Entries do not match.' }
}

if ([string]::IsNullOrWhiteSpace($plain)) { throw 'Secret is empty.' }
if ($plain.Length -lt 24) { throw "Secret is $($plain.Length) chars; use at least 24." }

$fingerprint = [Convert]::ToHexString(
    [System.Security.Cryptography.SHA256]::HashData(
        [Text.Encoding]::UTF8.GetBytes($plain))).ToLowerInvariant().Substring(0, 16)

az keyvault secret set --vault-name $VaultName --name $SecretName --value $plain --output none
Assert-NativeSuccess "Key Vault write to $VaultName/$SecretName"
Write-Host "Stored in Key Vault $VaultName/$SecretName" -ForegroundColor Green

$b64 = [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($plain))
$patch = (@{ data = @{ $K8sKey = $b64 } } | ConvertTo-Json -Compress)
kubectl --context $Context -n $Namespace patch secret $K8sSecret --type merge -p $patch | Out-Null
Assert-NativeSuccess "Kubernetes patch of secret/$K8sSecret"
Write-Host "Patched secret/$K8sSecret key $K8sKey" -ForegroundColor Green

Remove-Variable plain, b64, patch -ErrorAction SilentlyContinue
[System.GC]::Collect()

Write-Host ''
Write-Host "Fingerprint (SHA-256, first 16): $fingerprint" -ForegroundColor Cyan
Write-Host 'Give FNB the secret itself over a secure channel. Compare this'
Write-Host 'fingerprint with them to confirm you both hold the same value.'
Write-Host ''
Write-Host 'Retrieve it when you need to share it:' -ForegroundColor Yellow
Write-Host "  az keyvault secret show --vault-name $VaultName --name $SecretName --query value -o tsv"
Write-Host ''
Write-Host 'Then wire it to the deployment (triggers a rollout):' -ForegroundColor Yellow
Write-Host "  kubectl --context $Context -n $Namespace set env deploy/korenet-korenet-api ``"
Write-Host "    FNB_WEBHOOK_SECRET=secretKeyRef:$K8sSecret/$K8sKey"
Write-Host ''
Write-Host 'Until that env var is set, inbound FNB acknowledgements are REJECTED' -ForegroundColor Yellow
Write-Host '(fail-closed, per PR #7095).'
