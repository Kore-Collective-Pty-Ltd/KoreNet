#!/usr/bin/env pwsh
<#
.SYNOPSIS
    Sync GoDaddy *.korenet.cloud TLS to CRM-only secret (isolated from cert-manager).

.DESCRIPTION
    CRM ingress uses secret `crm-portal-godaddy-tls` � NOT `wildcardcloudcert-fullchain`.
    That keeps cert-manager / Let's Encrypt from overwriting CRM's GoDaddy cert.

    Requires: kubectl, python3, repo-root complete_chain.crt (or Key Vault refresh).

.EXAMPLE
    .\services\crm-portal\Sync-GodaddyTls.ps1
    .\services\crm-portal\Sync-GodaddyTls.ps1 -RefreshFromKeyVault
#>
[CmdletBinding()]
param(
    [switch]$RefreshFromKeyVault,
    [string]$Namespace = "default",
    [string]$SecretName = "crm-portal-godaddy-tls",
    [string]$HostName = "crm.korenet.cloud"
)

$ErrorActionPreference = "Stop"
$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
Set-Location $RepoRoot

function Get-PythonCommand {
    if (Get-Command python3 -ErrorAction SilentlyContinue) { return "python3" }
    if (Get-Command python -ErrorAction SilentlyContinue) { return "python" }
    throw "python3/python not found on PATH"
}

function Get-TempDirectory {
    if (-not [string]::IsNullOrWhiteSpace($env:TEMP)) { return $env:TEMP }
    if (-not [string]::IsNullOrWhiteSpace($env:TMPDIR)) { return $env:TMPDIR }
    return "/tmp"
}

function Build-ChainFromKeyVault {
    $tmpPfx = Join-Path (Get-TempDirectory) "korenetcloud-crm.pfx.b64"
    if (Test-Path -LiteralPath $tmpPfx) { Remove-Item -LiteralPath $tmpPfx -Force }
    az keyvault secret download `
        --vault-name koreconfigsa `
        --name korenetcloud2a355947-4abf-421a-88e0-80df83a72a94 `
        --file $tmpPfx | Out-Null
    if (-not (Test-Path -LiteralPath $tmpPfx)) {
        throw "Key Vault download failed: $tmpPfx not created"
    }
    $py = Get-PythonCommand
    & $py -c @"
import base64, sys
from pathlib import Path
from cryptography import x509
from cryptography.hazmat.backends import default_backend
from cryptography.hazmat.primitives.serialization import Encoding, NoEncryption, PrivateFormat, pkcs12

pfx = base64.b64decode(Path(r'$tmpPfx').read_text().strip())
key, leaf, extras = pkcs12.load_key_and_certificates(pfx, b'')
intermediate = None
for c in (extras or []):
    if c.subject == leaf.issuer:
        intermediate = c
        break
if not intermediate and Path('godaddy_intermediate.crt').exists():
    for part in Path('godaddy_intermediate.crt').read_bytes().split(b'-----END CERTIFICATE-----'):
        if not part.strip():
            continue
        block = part + b'-----END CERTIFICATE-----'
        if b'BEGIN' not in block:
            block = b'-----BEGIN CERTIFICATE-----\n' + block
        c = x509.load_pem_x509_certificate(block, default_backend())
        if c.subject == leaf.issuer:
            intermediate = c
            break
if not intermediate:
    sys.exit('missing GoDaddy intermediate for leaf')
chain = leaf.public_bytes(Encoding.PEM) + intermediate.public_bytes(Encoding.PEM)
Path('complete_chain.crt').write_bytes(chain)
Path('infra/agent-identity/mtls-cache/godaddy-korenetcloud.key').write_bytes(
    key.private_bytes(Encoding.PEM, PrivateFormat.PKCS8, NoEncryption())
)
print('refreshed', leaf.subject.get_attributes_for_oid(x509.oid.NameOID.COMMON_NAME)[0].value)
"@
}

$certFile = Join-Path $RepoRoot "complete_chain.crt"
$keyFile = Join-Path $RepoRoot "infra/agent-identity/mtls-cache/godaddy-korenetcloud.key"

if ($RefreshFromKeyVault -and -not (Test-Path -LiteralPath $certFile)) {
    Write-Host "Refreshing GoDaddy material from Key Vault..." -ForegroundColor Cyan
    Build-ChainFromKeyVault
} elseif ($RefreshFromKeyVault) {
    Write-Host "complete_chain.crt already present; skipping Key Vault refresh" -ForegroundColor DarkGray
}

if (-not (Test-Path -LiteralPath $certFile)) {
    throw "complete_chain.crt missing at repo root. Run with -RefreshFromKeyVault after az login."
}
if (-not (Test-Path -LiteralPath $keyFile)) {
    throw "Private key missing at $keyFile. Run with -RefreshFromKeyVault."
}

Write-Host "Sync CRM TLS -> $Namespace/$SecretName" -ForegroundColor Cyan
kubectl create namespace $Namespace --dry-run=client -o yaml | kubectl apply -f - | Out-Null

# Remove cert-manager ownership if a stray Certificate was created for this secret.
$cmCert = kubectl get certificate -n $Namespace -o json 2>$null | ConvertFrom-Json
foreach ($c in ($cmCert.items | Where-Object { $_.spec.secretName -eq $SecretName })) {
    Write-Host "Removing cert-manager Certificate/$($c.metadata.name) (conflicts with GoDaddy manual TLS)" -ForegroundColor Yellow
    kubectl delete certificate $c.metadata.name -n $Namespace --wait=true | Out-Null
}

kubectl -n $Namespace delete secret $SecretName --ignore-not-found=true | Out-Null
kubectl -n $Namespace create secret tls $SecretName --cert=$certFile --key=$keyFile | Out-Null
kubectl -n $Namespace annotate secret $SecretName `
    korenet.io/tls-source=godaddy-manual `
    korenet.io/tls-host=$HostName `
    korenet.io/do-not-cert-manager=true `
    --overwrite | Out-Null

# Ensure CRM ingress points at the locked secret (idempotent).
$patch = @"
[{"op":"replace","path":"/spec/tls/0/secretName","value":"$SecretName"}]
"@
kubectl patch ingress crm-portal -n $Namespace --type=json --patch=$patch 2>$null | Out-Null

kubectl -n $Namespace annotate ingress crm-portal `
    korenet.io/tls-secret-locked=$SecretName `
    korenet.io/tls-source=godaddy-manual `
    cert-manager.io/cluster-issuer- `
    --overwrite 2>$null | Out-Null

Write-Host "[ok] $Namespace/$SecretName + ingress/crm-portal" -ForegroundColor Green
