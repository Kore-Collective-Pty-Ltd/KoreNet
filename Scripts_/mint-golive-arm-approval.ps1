#requires -Version 7
<#
.SYNOPSIS
    Sovereign-signer helper: mint ONE fresh RS256 approval envelope for a KoreNet
    governed runbook, signing with a NON-EXPORTABLE Key Vault key that YOU control.

.DESCRIPTION
    This script does NOT hold or export any private key. It computes the exact
    canonical signing payload the runbook-executor verifies (see
    Tools/runbook-executor/src/approvalEnvelope.ts), then asks Azure Key Vault to
    sign that payload's SHA-256 digest via `az keyvault key sign`. Only an identity
    with `Key -> Sign` permission on the sovereign key can produce a valid result,
    so running this IS the sovereign signing act — performed by you, with your creds.

    Output: the signed approvalEnvelope JSON (paste this back to the agent) plus the
    exact parameters JSON it is bound to. The envelope is valid for <= 5 minutes.

.PARAMETER SigningKeyName
    REQUIRED. Key Vault key name of the SOVEREIGN APPROVAL-signing key whose PUBLIC
    key sits in the trusted-authority register for authority "bryan-maiden".
    (This is NOT 'runbook-approval-receipt-signing' — that is the executor's receipt key.)
    List candidates: az keyvault key list --vault-name koreconfigsa -o table

.EXAMPLE
    pwsh -File Scripts/mint-golive-arm-approval.ps1 -SigningKeyName <sovereign-key-name>
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory)] [string] $SigningKeyName,
    [string] $VaultName     = 'koreconfigsa',
    [string] $RunbookId     = 'RB-PNR-GOLIVE-ARM-20260612',
    [string] $AuthorityId   = 'bryan-maiden',
    [string] $AuthorityRole = 'sovereign-signer',
    [string] $SourceChannel = 'sovereign-quorum-approvals',
    [string] $ParametersJson = '{}',
    [guid]   $CorrelationId = [guid]::NewGuid(),
    [int]    $LifetimeSeconds = 240
)

$ErrorActionPreference = 'Stop'

# --- Faithful port of the executor's canonicalize() (sorted keys, compact, no undefined) ---
function ConvertTo-CanonicalJson {
    param([Parameter(Mandatory)] [AllowNull()] $Value)
    if ($null -eq $Value) { return 'null' }
    if ($Value -is [bool]) { if ($Value) { return 'true' } else { return 'false' } }
    if ($Value -is [string]) { return (ConvertTo-Json -InputObject $Value -Compress) }
    if ($Value -is [int] -or $Value -is [long] -or $Value -is [double] -or $Value -is [decimal]) {
        return (ConvertTo-Json -InputObject $Value -Compress)
    }
    if ($Value -is [System.Collections.IDictionary]) {
        $parts = foreach ($k in ($Value.Keys | Sort-Object)) {
            if ($null -ne $Value[$k]) {
                (ConvertTo-Json -InputObject ([string]$k) -Compress) + ':' + (ConvertTo-CanonicalJson $Value[$k])
            }
        }
        return '{' + ($parts -join ',') + '}'
    }
    if ($Value -is [System.Collections.IEnumerable]) {
        $parts = foreach ($item in $Value) { ConvertTo-CanonicalJson $item }
        return '[' + ($parts -join ',') + ']'
    }
    throw "Unsupported canonical JSON value: $($Value.GetType().FullName)"
}

function Get-Sha256Bytes { param([byte[]] $Bytes)
    $sha = [System.Security.Cryptography.SHA256]::Create()
    try { return $sha.ComputeHash($Bytes) } finally { $sha.Dispose() }
}

# --- 1. parametersSha256 = sha256(canonicalize(parameters)) in lowercase hex ---
$paramsObj = $ParametersJson | ConvertFrom-Json -AsHashtable -DateKind String
if ($null -eq $paramsObj) { $paramsObj = @{} }
$paramsCanonical = ConvertTo-CanonicalJson $paramsObj
$paramsHashHex   = (Get-Sha256Bytes ([Text.Encoding]::UTF8.GetBytes($paramsCanonical)) |
                    ForEach-Object { $_.ToString('x2') }) -join ''

# --- 2. fresh binding fields ---
$envelopeCorrelationId = $CorrelationId.ToString()
$nonceBytes = [byte[]]::new(24); [System.Security.Cryptography.RandomNumberGenerator]::Fill($nonceBytes)
$nonce = [Convert]::ToBase64String($nonceBytes).TrimEnd('=').Replace('+','-').Replace('/','_')
$now   = [DateTime]::UtcNow
$issuedAt  = $now.ToString('yyyy-MM-ddTHH:mm:ss.fffZ')
$expiresAt = $now.AddSeconds($LifetimeSeconds).ToString('yyyy-MM-ddTHH:mm:ss.fffZ')

# --- 3. unsigned envelope (version is numeric 1) ---
$unsigned = [ordered]@{
    algorithm        = 'RS256'
    authorityId      = $AuthorityId
    authorityRole    = $AuthorityRole
    correlationId    = $envelopeCorrelationId
    expiresAt        = $expiresAt
    issuedAt         = $issuedAt
    nonce            = $nonce
    parametersSha256 = $paramsHashHex
    runbookId        = $RunbookId
    sourceChannel    = $SourceChannel
    version          = 1
}
$signingPayload = ConvertTo-CanonicalJson $unsigned
$digestBytes    = Get-Sha256Bytes ([Text.Encoding]::UTF8.GetBytes($signingPayload))
$digestB64      = [Convert]::ToBase64String($digestBytes)

# --- 4. Key Vault signs the digest (private key never leaves KV) ---
Write-Host "Requesting RS256 signature from Key Vault '$VaultName' key '$SigningKeyName'..." -ForegroundColor Cyan
$signRaw = az keyvault key sign --vault-name $VaultName --name $SigningKeyName `
    --algorithm RS256 --digest $digestB64 -o json 2>&1
$signText = ($signRaw | Out-String).Trim()
if ($LASTEXITCODE -ne 0) {
    throw "Key Vault sign failed (az exit $LASTEXITCODE):`n$signText`nEnsure you hold 'Key Vault Crypto User' / 'Sign' on '$SigningKeyName' in '$VaultName'."
}
$signObj = $null
try { $signObj = $signText | ConvertFrom-Json } catch {
    throw "Could not parse az sign output as JSON. Raw output:`n$signText"
}
# az CLI has used both 'result' and 'signature' across versions
$sigResult = $signObj.result
if (-not $sigResult) { $sigResult = $signObj.signature }
if (-not $sigResult) { throw "az sign returned an unexpected shape (no 'result'/'signature'). Raw:`n$signText" }
# normalize base64url -> standard base64
$sigB64 = ([string]$sigResult).Replace('-','+').Replace('_','/')
switch ($sigB64.Length % 4) { 2 { $sigB64 += '==' } 3 { $sigB64 += '=' } }

# --- 5. assemble + emit ---
$envelope = [ordered]@{
    version          = 1
    algorithm        = 'RS256'
    authorityId      = $AuthorityId
    authorityRole    = $AuthorityRole
    sourceChannel    = $SourceChannel
    runbookId        = $RunbookId
    correlationId    = $envelopeCorrelationId
    parametersSha256 = $paramsHashHex
    nonce            = $nonce
    issuedAt         = $issuedAt
    expiresAt        = $expiresAt
    signature        = $sigB64
}

Write-Host "`n===== approvalEnvelope (valid until $expiresAt UTC — paste to agent NOW) =====" -ForegroundColor Green
$envelope | ConvertTo-Json -Depth 5
Write-Host "`n===== parameters (byte-exact object the signature is bound to) =====" -ForegroundColor Green
Write-Output $paramsCanonical
Write-Host "`ncorrelationId = $envelopeCorrelationId" -ForegroundColor Yellow
