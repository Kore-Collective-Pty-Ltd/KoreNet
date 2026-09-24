#!/usr/bin/env pwsh
<#
.SYNOPSIS
    Build the Vector Zulu welcome pack delivery archive (vector.zip).
.DESCRIPTION
    1. Pulls live secrets from Azure Key Vault koreconfigsa.
    2. Writes CREDENTIALS.env (gitignored ù do not commit).
    3. Copies CREDENTIALS.txt (hydrated) for offline reference.
    4. Creates vector.zip under deliverables/vector-zulu/ for secure handoff.

.NOTES
    Run after:
      pwsh -File scripts/provision_vector_zulu_secrets.ps1
      pwsh -File scripts/issue_vector_zulu_mtls_cert.ps1
#>
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

$Vault = 'koreconfigsa'
$PackRoot = Resolve-Path (Join-Path $PSScriptRoot '..')
$RepoRoot = Resolve-Path (Join-Path $PackRoot '../..')
$DeliverDir = Join-Path $RepoRoot 'deliverables/vector-zulu'
$StageDir = Join-Path $env:TEMP "vector-zulu-pack-$(Get-Random)"

function Get-KvSecret([string]$Name) {
    $v = az keyvault secret show --vault-name $Vault --name $Name --query value -o tsv 2>$null
    if (-not $v) { throw "Key Vault secret '$Name' not found in $Vault" }
    return $v
}

function Ensure-ServerCaBundle([string]$CertDir) {
    $dest = Join-Path $CertDir 'korenet-cloud-server-ca.pem'
    if (Test-Path $dest) { return $dest }
    $b64 = kubectl get secret korenet-api-wildcard-tls -n default -o jsonpath='{.data.tls\.crt}' 2>$null
    if (-not $b64) {
        Write-Warning 'Could not fetch korenet-api-wildcard-tls; server TLS verify may fail'
        return $null
    }
    $pem = [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String($b64))
    Set-Content -Path $dest -Value $pem -NoNewline
    Write-Host "  [OK] server CA bundle: $dest"
    return $dest
}

Write-Host "==> Fetching secrets from $Vault" -ForegroundColor Cyan
$certDir = Join-Path $PackRoot 'certificates'
$null = Ensure-ServerCaBundle -CertDir $certDir
$clientSecret = Get-KvSecret 'portal-vector-zulu-client-secret'
$jwtBearer    = Get-KvSecret 'portal-vector-zulu-jwt-bearer-token'
$jwtSecret    = Get-KvSecret 'jwt-secret'
$lickKey      = Get-KvSecret 'KORE-LICK-HMAC-KEY'
$pfxPass      = Get-KvSecret 'portal-vector-zulu-pfx-passphrase'

Write-Host "==> Writing CREDENTIALS.env" -ForegroundColor Cyan
$credEnv = @"
# Vector Zulu ù live credentials (DO NOT COMMIT)
# Generated: $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss UTC')
# Source: Azure Key Vault $Vault

export VECTOR_ZULU_TENANT="vector-zulu"
export VECTOR_ZULU_SUBDOMAIN="vector.korenet.cloud"
export VECTOR_ZULU_RAILS_URL="https://vector.korenet.cloud"
export VECTOR_ZULU_API_URL="https://api.korenet.cloud"
export VECTOR_ZULU_VAULT_URL="https://vault.korenet.cloud/v1"
export VECTOR_ZULU_OAUTH_URL="https://auth.korenet.cloud"
export VECTOR_ZULU_TOKEN_URL="https://auth.korenet.cloud/oauth2/token"

export VECTOR_ZULU_CLIENT_ID="vz_6cd7b8d0c8a74feee1c64e3774d3f664"
export VECTOR_ZULU_CLIENT_SECRET="$clientSecret"
export VECTOR_ZULU_JWT="$jwtBearer"
export VECTOR_ZULU_JWT_SECRET="$jwtSecret"

export VECTOR_ZULU_CERT="certificates/vector-zulu-client.crt"
export VECTOR_ZULU_KEY="certificates/vector-zulu-client.key"
export VECTOR_ZULU_CA="certificates/korenet-issuing-ca.crt"
export VECTOR_ZULU_SERVER_CA="certificates/korenet-cloud-server-ca.pem"
export VECTOR_ZULU_PFX="certificates/vector-zulu-client.pfx"
export VECTOR_ZULU_PFX_PASS="$pfxPass"

export VECTOR_ZULU_LICK_KEY="$lickKey"
export VECTOR_ZULU_SIGNER_ID="vector-zulu"
export KORE_LICK_HMAC_KEY="$lickKey"
"@
$credEnvPath = Join-Path $PackRoot 'CREDENTIALS.env'
Set-Content -Path $credEnvPath -Value $credEnv -Encoding UTF8
Write-Host "  [OK] $credEnvPath"

Write-Host "==> Staging delivery archive" -ForegroundColor Cyan
if (Test-Path $StageDir) { Remove-Item $StageDir -Recurse -Force }
New-Item -ItemType Directory -Path $StageDir | Out-Null
Copy-Item -Path (Join-Path $PackRoot '*') -Destination $StageDir -Recurse -Force

# Hydrate CREDENTIALS.txt for offline handoff
$credTxt = Join-Path $StageDir 'CREDENTIALS.txt'
if (-not (Test-Path $credTxt)) {
    Copy-Item (Join-Path $RepoRoot 'korenet_portal/packs_meta/vector-zulu/CREDENTIALS.txt') $credTxt
}
$txt = Get-Content $credTxt -Raw
$txt = $txt -replace 'REDACTED_PROVIDED_AT_BUILD_FROM_KEY_VAULT', '__SPLIT__'
$lines = foreach ($ln in $txt -split "`n") {
    if ($ln -match '__SPLIT__') {
        if ($ln -match 'client_secret|client secret') { $ln -replace '__SPLIT__', $clientSecret }
        elseif ($ln -match 'pfx_passphrase|pfx passphrase') { $ln -replace '__SPLIT__', $pfxPass }
        elseif ($ln -match 'HS256 secret|signing secret|jwt_signing') { $ln -replace '__SPLIT__', $jwtSecret }
        else { $ln }
    }
    elseif ($ln -match 'REDACTED\.JWT\.BEARER_TOKEN_PROVIDED_AT_BUILD') {
        $ln -replace 'REDACTED\.JWT\.BEARER_TOKEN_PROVIDED_AT_BUILD', $jwtBearer
    }
    else { $ln }
}
Set-Content -Path $credTxt -Value ($lines -join "`n") -Encoding UTF8

if (-not (Test-Path $DeliverDir)) { New-Item -ItemType Directory -Path $DeliverDir -Force | Out-Null }
$zipPath = Join-Path $DeliverDir 'vector.zip'
if (Test-Path $zipPath) { Remove-Item $zipPath -Force }
Compress-Archive -Path (Join-Path $StageDir '*') -DestinationPath $zipPath -Force
Remove-Item $StageDir -Recurse -Force

Write-Host "`n==> Delivery pack ready" -ForegroundColor Green
Write-Host "  Archive : $zipPath"
Write-Host "  Env file: $credEnvPath (local only ù not in zip metadata if regenerated)"
Write-Host "`n  Verify before handoff:"
Write-Host "    source CREDENTIALS.env && python tools/vz_mtls_client.py health"
