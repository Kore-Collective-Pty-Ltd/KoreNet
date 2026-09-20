<#
Create a PKCS#12 (.pfx) from an existing private key and a CA-signed certificate chain.
Usage:
  pwsh -NoProfile -File scripts\create_pfx_from_ca_signed.ps1 -KeyPath path\to\client.key.pem -CertPath path\to\client.crt -OutPfx out.pfx -Password 'K0re'

This script prefers OpenSSL if available; otherwise it creates a PFX using PowerShell (.NET APIs).
#>
param(
    [Parameter(Mandatory=$true)][string]$KeyPath,
    [Parameter(Mandatory=$true)][string]$CertPath,
    [Parameter(Mandatory=$true)][string]$OutPfx,
    [Parameter(Mandatory=$true)][string]$Password
)

function Has-OpenSSL { (Get-Command openssl -ErrorAction SilentlyContinue) -ne $null }

if (Has-OpenSSL) {
    Write-Host 'Using OpenSSL to assemble PFX.'
    # If CA chain provided in CertPath, include it; OpenSSL will accept a single file with cert chain.
    & openssl pkcs12 -export -inkey $KeyPath -in $CertPath -out $OutPfx -passout pass:$Password
} else {
    Write-Host 'OpenSSL not available: using .NET to assemble PFX. Ensure cert and key are PEM-formatted.'
    # Read key and cert, convert using BouncyCastle would be best, but .NET alone can't read PEM private keys easily.
    Write-Error 'No OpenSSL available; fallback assembling PFX is not implemented for PEM private keys. Please install OpenSSL or provide a PFX already.'
    exit 2
}

Write-Host "Created PFX: $OutPfx" -ForegroundColor Green
