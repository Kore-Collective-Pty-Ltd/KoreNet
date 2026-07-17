#!/usr/bin/env pwsh
<#
.SYNOPSIS
    Sync GoDaddy *.korenet.cloud (korenetcloud) TLS secret to AKS namespaces.

.EXAMPLE
    .\Sync-GodaddyKorenetcloudTls.ps1
#>
[CmdletBinding()]
param(
    [string[]]$Namespaces = @('korenet', 'default', 'korenet-database'),
    [string]$SecretName = 'korenetcloud'
)

$ErrorActionPreference = 'Stop'
$RepoRoot = Resolve-Path (Join-Path $PSScriptRoot '..')
Set-Location $RepoRoot

python Scripts/resolve_godaddy_korenetcloud_mtls.py --refresh | Out-Null
$paths = python Scripts/resolve_godaddy_korenetcloud_mtls.py --print-paths | ConvertFrom-Json
$certFile = $paths.cert
$keyFile = $paths.key
$caFile = Join-Path $RepoRoot 'infra/agent-identity/mtls-cache/godaddy-ca-bundle.pem'
if (-not (Test-Path $caFile)) {
    python -c @"
from pathlib import Path
from cryptography import x509
from cryptography.hazmat.backends import default_backend
from cryptography.hazmat.primitives.serialization import Encoding
pem = Path('complete_chain.crt').read_bytes()
parts = pem.split(b'-----END CERTIFICATE-----')
certs = []
for part in parts:
    part = part.strip()
    if not part: continue
    block = part + b'-----END CERTIFICATE-----'
    if b'BEGIN' not in block: block = b'-----BEGIN CERTIFICATE-----\n' + block
    certs.append(x509.load_pem_x509_certificate(block, default_backend()))
ca_pem = b''.join(c.public_bytes(Encoding.PEM) for c in certs[1:])
out = Path('infra/agent-identity/mtls-cache/godaddy-ca-bundle.pem')
out.parent.mkdir(parents=True, exist_ok=True)
out.write_bytes(ca_pem)
"@ | Out-Null
}
if (-not (Test-Path $caFile)) { $caFile = Join-Path $RepoRoot 'godaddy_intermediate.crt' }

Write-Host "`n==> Sync GoDaddy korenetcloud TLS" -ForegroundColor Cyan
Write-Host "  cert: $certFile" -ForegroundColor Gray
Write-Host "  key:  $keyFile" -ForegroundColor Gray

foreach ($ns in $Namespaces) {
    kubectl create namespace $ns --dry-run=client -o yaml | kubectl apply -f - | Out-Null
    kubectl -n $ns delete secret $SecretName --ignore-not-found=true | Out-Null
    kubectl -n $ns create secret tls $SecretName --cert=$certFile --key=$keyFile | Out-Null

    $caB64 = [Convert]::ToBase64String([IO.File]::ReadAllBytes($caFile))
    kubectl patch secret $SecretName -n $ns --type merge -p "{ `"data`": { `"ca.crt`": `"$caB64`" } }" | Out-Null
    Write-Host "  [ok] secret/$SecretName -> $ns" -ForegroundColor Green

    $ingresses = kubectl get ingress -n $ns -o json | ConvertFrom-Json |
        Select-Object -ExpandProperty items |
        Where-Object {
            ($_.spec.rules | ForEach-Object { $_.host }) -contains 'api.korenet.cloud' -or
            $_.metadata.name -match 'korenet-api'
        }

    foreach ($ing in $ingresses) {
        $name = $ing.metadata.name
        $patch = @{
            metadata = @{
                annotations = @{
                    'nginx.ingress.kubernetes.io/auth-tls-secret' = "$ns/$SecretName"
                    'nginx.ingress.kubernetes.io/auth-tls-verify-client' = 'optional'
                }
            }
        } | ConvertTo-Json -Compress
        kubectl patch ingress $name -n $ns --type merge -p $patch | Out-Null
        Write-Host "    [ok] ingress/$name auth-tls -> $ns/$SecretName (optional)" -ForegroundColor DarkGreen
    }
}

Write-Host "`nDone. GoDaddy korenetcloud TLS synced." -ForegroundColor Cyan
