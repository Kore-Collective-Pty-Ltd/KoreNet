# Register the caller's public IP (or a specified IP) on the KoreNet API
# zero-trust dynamic allowlist.
#
# POST /api/v1/zero-trust/register-ip bypasses the zero-trust gate itself, so
# mTLS client cert alone is sufficient. Registrations are in-memory per API pod
# until restart \x97 for durable allowlisting also add the IP to
# KoreNet.API/appsettings.Production.json under ZeroTrust:AllowedIPs.
#
# Usage:
<<<<<<< Updated upstream
#   pwsh -File Scripts/register_zero_trust_ip.ps1
#   pwsh -File Scripts/register_zero_trust_ip.ps1 -IpAddress 203.0.113.50
#   pwsh -File Scripts/register_zero_trust_ip.ps1 -PfxPath .\vector-zulu-client.pfx -PfxPass $PASS
=======
#   pwsh -File scripts/register_zero_trust_ip.ps1
#   pwsh -File scripts/register_zero_trust_ip.ps1 -IpAddress 203.0.113.50
#   pwsh -File scripts/register_zero_trust_ip.ps1 -PfxPath .\vector-zulu-client.pfx -PfxPass $PASS
>>>>>>> Stashed changes

param(
    [string]$ApiUrl = "https://api.korenet.cloud",
    [string]$IpAddress = "",
    [string]$PfxPath = "vector-zulu-client.pfx",
    [string]$PfxPass = $env:VECTOR_ZULU_PFX_PASS,
    [string]$RegisteredBy = "vector-zulu"
)

$ErrorActionPreference = "Stop"

if (-not (Test-Path $PfxPath)) {
    Write-Error "PFX not found: $PfxPath. Set -PfxPath or place vector-zulu-client.pfx in the current directory."
}

if ([string]::IsNullOrWhiteSpace($PfxPass)) {
    $PfxPass = az keyvault secret show --vault-name koreconfigsa `
        --name portal-vector-zulu-pfx-passphrase --query value -o tsv 2>$null
}
if ([string]::IsNullOrWhiteSpace($PfxPass)) {
    Write-Error "PFX passphrase missing. Set `$env:VECTOR_ZULU_PFX_PASS or ensure az/keyvault access."
}

$cert = New-Object System.Security.Cryptography.X509Certificates.X509Certificate2(
    (Resolve-Path $PfxPath), $PfxPass,
    [System.Security.Cryptography.X509Certificates.X509KeyStorageFlags]::Exportable
)

if ([string]::IsNullOrWhiteSpace($IpAddress)) {
    Write-Host "==> Detecting public IP..."
    $IpAddress = (Invoke-RestMethod -Uri "https://api.ipify.org").Trim()
    Write-Host "    Public IP: $IpAddress"
}

$body = @{
    ipAddress     = $IpAddress
    registeredBy  = $RegisteredBy
    correlationId = [guid]::NewGuid().ToString("N")
} | ConvertTo-Json

Write-Host "==> Registering $IpAddress on zero-trust allowlist..."
$register = Invoke-RestMethod `
    -Uri "$ApiUrl/api/v1/zero-trust/register-ip" `
    -Method POST -Certificate $cert `
    -ContentType "application/json" `
    -Body $body

$register | ConvertTo-Json -Depth 5

Write-Host "==> Validating allowlist (diagnostic)..."
$validate = Invoke-RestMethod `
    -Uri "$ApiUrl/api/v1/zero-trust/validate-ip" `
    -Method GET -Certificate $cert

$validate | ConvertTo-Json -Depth 5

if (-not $validate.allowed) {
    Write-Warning "IP not yet showing as allowed from this session. Dynamic registration is per API pod; retry or ask ops to add $IpAddress to ZeroTrust:AllowedIPs in production config."
    exit 1
}

Write-Host "==> DONE. $IpAddress is on the zero-trust allowlist for this API instance."
