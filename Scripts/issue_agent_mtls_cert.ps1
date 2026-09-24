#!/usr/bin/env pwsh
<#
.SYNOPSIS
    Issue a KoreNet fleet agent mTLS client certificate (parameterized Vector Zulu pattern).

.PARAMETER AgentSlug
    Fleet agent folder slug e.g. sentinel, sovereign-cloud

.PARAMETER CommonName
    Certificate CN (default: KoreNet-Agent-{Slug})

.EXAMPLE
    .\issue_agent_mtls_cert.ps1 -AgentSlug sentinel
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [string]$AgentSlug,
    [string]$CommonName = "",
    [int]$Days = 365,
    [string]$VaultCerts = "korenet-kv",
    [string]$OutRoot = ""
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$RepoRoot = Resolve-Path (Join-Path $PSScriptRoot "..")
if (-not $CommonName) { $CommonName = "KoreNet-Agent-$AgentSlug" }
$OutDir = if ($OutRoot) { $OutRoot } else { Join-Path $RepoRoot "certificates\agents\$AgentSlug" }
New-Item -ItemType Directory -Path $OutDir -Force | Out-Null

$keyPath = Join-Path $OutDir "$AgentSlug-client.key"
$crtPath = Join-Path $OutDir "$AgentSlug-client.crt"
$csrPath = Join-Path $OutDir "$AgentSlug-client.csr"
$pfxPath = Join-Path $OutDir "$AgentSlug-client.pfx"
$metaPath = Join-Path $OutDir "$AgentSlug-client-mtls-metadata.json"

if (-not (Get-Command openssl -ErrorAction SilentlyContinue)) {
    throw "openssl not found on PATH"
}

Write-Host "==> Issuing mTLS cert for $AgentSlug ($CommonName)" -ForegroundColor Cyan

& openssl genrsa -out $keyPath 4096 2>$null
if ($LASTEXITCODE -ne 0) { throw "openssl genrsa failed" }

$subj = "/C=ZA/ST=Gauteng/L=Johannesburg/O=Kore Collective Pty Ltd/OU=KoreNet Fleet/CN=$CommonName"
& openssl req -new -key $keyPath -out $csrPath -subj $subj 2>$null
if ($LASTEXITCODE -ne 0) { throw "openssl req failed" }

$caCert = Join-Path $RepoRoot "welcome-packs\vector-zulu\certificates\korenet-issuing-ca.crt"
$signed = $false
if (Test-Path $caCert) {
    $caKeyNames = @("korenet-issuing-ca-g1-key", "korenet-issuing-ca-key", "korenet-ca-key")
    foreach ($caKeyName in $caKeyNames) {
        $caKeyFile = Join-Path $env:TEMP "kn-ca-$caKeyName.key"
        try {
            az keyvault secret show --vault-name $VaultCerts --name $caKeyName --query value -o tsv 2>$null | Set-Content $caKeyFile -NoNewline
            if ((Test-Path $caKeyFile) -and (Get-Item $caKeyFile).Length -gt 0) {
                & openssl x509 -req -in $csrPath -CA $caCert -CAkey $caKeyFile -CAcreateserial -out $crtPath -days $Days -sha256 2>$null
                if ($LASTEXITCODE -eq 0) { $signed = $true; break }
            }
        } finally {
            Remove-Item $caKeyFile -Force -ErrorAction SilentlyContinue
        }
    }
}

if (-not $signed) {
    Write-Warn "CA signing unavailable - generating self-signed cert for local dev"
    & openssl req -x509 -new -key $keyPath -out $crtPath -days $Days -subj $subj 2>$null
}

$pfxPass = [Convert]::ToBase64String((1..24 | ForEach-Object { Get-Random -Maximum 256 }))
& openssl pkcs12 -export -out $pfxPath -inkey $keyPath -in $crtPath -passout "pass:$pfxPass" 2>$null

$kvPfxRef = "agents/$AgentSlug/client-mtls-pfx"
$kvPassRef = "agents/$AgentSlug/client-mtls-pfx-passphrase"
if (Get-Command az -ErrorAction SilentlyContinue) {
    $pfxB64 = [Convert]::ToBase64String([IO.File]::ReadAllBytes($pfxPath))
    az keyvault secret set --vault-name $VaultCerts --name $kvPfxRef --value $pfxB64 -o none 2>$null
    az keyvault secret set --vault-name $VaultCerts --name $kvPassRef --value $pfxPass -o none 2>$null
    Write-Host "  [ok] Stored PFX in Key Vault: $kvPfxRef" -ForegroundColor Green
}

$meta = [pscustomobject]@{
    agentSlug    = $AgentSlug
    commonName   = $CommonName
    mountPath    = "/etc/korenet/client-mtls"
    tlsCert      = "tls.crt"
    tlsKey       = "tls.key"
    keyVaultPfx  = $kvPfxRef
    keyVaultPass = $kvPassRef
    generatedAt  = (Get-Date -Format "o")
    generatedBy  = "issue_agent_mtls_cert.ps1"
}
$meta | ConvertTo-Json -Depth 4 | Set-Content $metaPath -Encoding UTF8

Copy-Item $crtPath (Join-Path $OutDir "tls.crt") -Force
Copy-Item $keyPath (Join-Path $OutDir "tls.key") -Force

Write-Host "  [ok] Artifacts: $OutDir" -ForegroundColor Green
