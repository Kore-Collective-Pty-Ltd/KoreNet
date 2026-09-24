<#
.SYNOPSIS
Build the escrow signer registry (public keys only) from Key Vault.

.DESCRIPTION
For each roster entry, reads the current version of the signer's escrow-signing key,
confirms it is RSA >= 3072, non-exportable and sign-capable, and pins its exact key
version and SPKI SHA-256. Writes the JSON loaded by EscrowSignerRegistry (set
KORE_ESCROW_SIGNER_REGISTRY_PATH to its mounted path). Contains no secrets.
#>
[CmdletBinding()]
param(
    [string] $RosterPath = (Join-Path $PSScriptRoot '..\config\escrow\escrow-signers.roster.json'),
    [string] $OutputPath = (Join-Path $PSScriptRoot '..\config\escrow\escrow-signer-registry.json'),
    [string] $VaultName = 'koreconfigsa'
)
$ErrorActionPreference = 'Stop'

function ConvertFrom-Base64Url([string] $v) {
    $s = $v.Replace('-', '+').Replace('_', '/')
    [Convert]::FromBase64String($s.PadRight($s.Length + (4 - $s.Length % 4) % 4, '='))
}

$roster = Get-Content -Raw $RosterPath | ConvertFrom-Json -NoEnumerate
$seen = @{}
$signers = foreach ($entry in $roster.signers) {
    $id = [string]$entry.signerId
    if ($id -ne $id.Trim().ToLowerInvariant()) { throw "Signer id '$id' must be lowercase and trimmed." }
    if ($seen.ContainsKey($id)) { throw "Signer '$id' is listed twice." }
    $seen[$id] = $true

    $key = az keyvault key show --vault-name $VaultName --name $entry.keyName -o json | ConvertFrom-Json
    if ($LASTEXITCODE -ne 0) { throw "Cannot read key $($entry.keyName)." }
    if ($key.attributes.exportable) { throw "Key $($entry.keyName) is exportable; refusing to register it." }
    if ($key.key.keyOps -notcontains 'sign') { throw "Key $($entry.keyName) cannot sign." }

    $rsa = [Security.Cryptography.RSA]::Create()
    $rsa.ImportParameters([Security.Cryptography.RSAParameters]@{
        Modulus  = ConvertFrom-Base64Url $key.key.n
        Exponent = ConvertFrom-Base64Url $key.key.e
    })
    if ($rsa.KeySize -lt 3072) { throw "Key $($entry.keyName) is $($rsa.KeySize) bits." }

    [ordered]@{
        signerId     = $id
        keyId        = $key.key.kid
        spkiSha256   = [Convert]::ToHexString([Security.Cryptography.SHA256]::HashData($rsa.ExportSubjectPublicKeyInfo())).ToLowerInvariant()
        publicKeyPem = $rsa.ExportSubjectPublicKeyInfoPem().Replace("`r`n", "`n")
    }
}

$json = [ordered]@{ version = 1; signers = @($signers) } | ConvertTo-Json -Depth 5
[IO.File]::WriteAllText($OutputPath, $json.Replace("`r`n", "`n") + "`n", [Text.UTF8Encoding]::new($false))
"wrote $(@($signers).Count) signer(s) to $OutputPath"
