<#
.SYNOPSIS
Sign one escrow approval with your own non-exportable Key Vault key.

.DESCRIPTION
Builds the korenet-escrow-approval/v1 canonical payload (byte-identical to
Common.Fabric.Security.EscrowApprovalVerifier.BuildCanonicalPayload), asks Key Vault to
RS256-sign its SHA-256 digest with the caller's escrow-signing key, verifies the result
against that key's public half, and prints the approval JSON for the release request.
The private key never leaves Key Vault; the caller needs Key Vault Crypto User on it.

.EXAMPLE
pwsh Scripts/sign-escrow-approval.ps1 -EscrowId ESC-123 -SignerId lara@korenet.cloud -KeyName escrow-signing-lara-lavi
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory)] [string] $EscrowId,
    [Parameter(Mandatory)] [string] $SignerId,
    [Parameter(Mandatory)] [string] $KeyName,
    [string] $Action = 'omega-escrow.release',
    [string] $VaultName = 'koreconfigsa',
    [ValidateRange(30, 300)] [int] $LifetimeSeconds = 240,
    [switch] $CanonicalOnly
)
$ErrorActionPreference = 'Stop'

function Assert-Field([string] $Name, [string] $Value) {
    if ([string]::IsNullOrEmpty($Value) -or $Value -ne $Value.Trim() -or $Value -match '[\x00-\x1f\x7f]') {
        throw "$Name is empty, padded, or contains control characters."
    }
}

$SignerId = $SignerId.ToLowerInvariant()
Assert-Field 'EscrowId' $EscrowId
Assert-Field 'SignerId' $SignerId
if ($Action -notmatch '^[a-z][a-z0-9.-]{0,63}$') { throw 'Action is malformed.' }

$key = az keyvault key show --vault-name $VaultName --name $KeyName -o json | ConvertFrom-Json
if ($LASTEXITCODE -ne 0 -or -not $key.key.kid) { throw "Cannot read key $KeyName in $VaultName." }
if ($key.key.kty -notin 'RSA', 'RSA-HSM') { throw "Key $KeyName is not RSA." }
$keyId = $key.key.kid

$issued = [DateTimeOffset]::UtcNow.ToUnixTimeSeconds()
$nonce = [Convert]::ToHexString([Security.Cryptography.RandomNumberGenerator]::GetBytes(16))
$canonical = @(
    'korenet-escrow-approval/v1'
    "escrowId=$EscrowId"
    "action=$Action"
    "signer=$SignerId"
    "keyId=$keyId"
    "nonce=$nonce"
    "issuedAt=$issued"
    "expiresAt=$($issued + $LifetimeSeconds)"
) -join "`n"

if ($CanonicalOnly) { $canonical; return }

$bytes = [Text.Encoding]::UTF8.GetBytes($canonical)
$digest = [Convert]::ToBase64String([Security.Cryptography.SHA256]::HashData($bytes))
$signed = az keyvault key sign --id $keyId --algorithm RS256 --digest $digest -o json | ConvertFrom-Json
if ($LASTEXITCODE -ne 0 -or -not $signed.signature) { throw 'Key Vault signing failed.' }

$sig = $signed.signature.Replace('-', '+').Replace('_', '/')
$sig = $sig.PadRight($sig.Length + (4 - $sig.Length % 4) % 4, '=')

function ConvertFrom-Base64Url([string] $v) {
    $s = $v.Replace('-', '+').Replace('_', '/')
    [Convert]::FromBase64String($s.PadRight($s.Length + (4 - $s.Length % 4) % 4, '='))
}
$rsa = [Security.Cryptography.RSA]::Create()
$rsa.ImportParameters([Security.Cryptography.RSAParameters]@{
    Modulus  = ConvertFrom-Base64Url $key.key.n
    Exponent = ConvertFrom-Base64Url $key.key.e
})
if (-not $rsa.VerifyData($bytes, [Convert]::FromBase64String($sig),
        [Security.Cryptography.HashAlgorithmName]::SHA256, [Security.Cryptography.RSASignaturePadding]::Pkcs1)) {
    throw 'Signature did not verify against the key it was made with; not emitting it.'
}

[ordered]@{
    signerId      = $SignerId
    keyId         = $keyId
    action        = $Action
    nonce         = $nonce
    issuedAtUnix  = $issued
    expiresAtUnix = $issued + $LifetimeSeconds
    signature     = $sig
} | ConvertTo-Json -Compress
