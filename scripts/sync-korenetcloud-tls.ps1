#Requires -Version 7
<#
.SYNOPSIS
  Syncs the korenetcloud wildcard TLS certificate from Azure Key Vault to the K8s korenet namespace.
#>
param(
    [string]$VaultName    = "korenet-kv",
    [string]$CertName     = "korenetcloud",
    [string]$Namespace    = "korenet",
    [string]$SecretName   = "korenetcloud",
    [switch]$DryRun
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$tmp = Join-Path ([System.IO.Path]::GetTempPath()) "kore_tls_$([Guid]::NewGuid().ToString('N').Substring(0,8))"
New-Item -ItemType Directory -Path $tmp -Force | Out-Null

try {
    # ── 1. Download PFX from Key Vault ───────────────────────────────────────────
    Write-Host "[1/4] Downloading '$CertName' from Key Vault '$VaultName'..." -ForegroundColor Cyan
    $pfxPath = Join-Path $tmp "cert.pfx"
    $dlResult = az keyvault secret download --vault-name $VaultName --name $CertName --file $pfxPath --encoding base64 2>&1
    if (-not (Test-Path $pfxPath) -or (Get-Item $pfxPath).Length -eq 0) {
        Write-Error "Download failed or file is empty. az output: $dlResult"
        exit 1
    }
    Write-Host "      OK — $((Get-Item $pfxPath).Length) bytes" -ForegroundColor Green

    # ── 2. Parse PFX and extract PEM cert + key ───────────────────────────────────
    Write-Host "[2/4] Parsing PFX with .NET X509Certificate2..." -ForegroundColor Cyan
    $certObj = [System.Security.Cryptography.X509Certificates.X509Certificate2]::new(
        $pfxPath,
        [string]::Empty,
        [System.Security.Cryptography.X509Certificates.X509KeyStorageFlags]::Exportable -bor
        [System.Security.Cryptography.X509Certificates.X509KeyStorageFlags]::EphemeralKeySet
    )
    Write-Host "      Subject : $($certObj.Subject)" -ForegroundColor Green
    Write-Host "      Issuer  : $($certObj.Issuer)" -ForegroundColor Green
    Write-Host "      NotAfter: $($certObj.NotAfter)" -ForegroundColor Green

    # PEM certificate
    $certB64 = [System.Convert]::ToBase64String($certObj.RawData, [System.Base64FormattingOptions]::InsertLineBreaks)
    $certPem = "-----BEGIN CERTIFICATE-----`n$certB64`n-----END CERTIFICATE-----`n"

    # PEM private key — try RSA first (extension method must be called statically in PS)
    $rsa = [System.Security.Cryptography.X509Certificates.RSACertificateExtensions]::GetRSAPrivateKey($certObj)
    if ($rsa) {
        $keyBytes = $rsa.ExportPkcs8PrivateKey()
        Write-Host "      Key algo: RSA $($rsa.KeySize)-bit" -ForegroundColor Green
    } else {
        $ecdsa = [System.Security.Cryptography.X509Certificates.ECDsaCertificateExtensions]::GetECDsaPrivateKey($certObj)
        if (-not $ecdsa) { Write-Error "No private key (RSA or EC) found in PFX"; exit 1 }
        $keyBytes = $ecdsa.ExportPkcs8PrivateKey()
        Write-Host "      Key algo: ECDSA" -ForegroundColor Green
    }
    $keyB64 = [System.Convert]::ToBase64String($keyBytes, [System.Base64FormattingOptions]::InsertLineBreaks)
    $keyPem = "-----BEGIN PRIVATE KEY-----`n$keyB64`n-----END PRIVATE KEY-----`n"

    $certFile = Join-Path $tmp "tls.crt"
    $keyFile  = Join-Path $tmp "tls.key"
    [System.IO.File]::WriteAllText($certFile, $certPem, [System.Text.Encoding]::ASCII)
    [System.IO.File]::WriteAllText($keyFile,  $keyPem,  [System.Text.Encoding]::ASCII)
    Write-Host "      Wrote tls.crt ($((Get-Item $certFile).Length) bytes) + tls.key ($((Get-Item $keyFile).Length) bytes)" -ForegroundColor Green

    # ── 3. Apply K8s TLS secret ───────────────────────────────────────────────────
    if ($DryRun) {
        Write-Host "[3/4] DRY RUN — showing manifest only" -ForegroundColor Yellow
        kubectl create secret tls $SecretName --cert=$certFile --key=$keyFile -n $Namespace --dry-run=client -o yaml
    } else {
        Write-Host "[3/4] Applying TLS secret '$SecretName' in namespace '$Namespace'..." -ForegroundColor Cyan
        kubectl create secret tls $SecretName --cert=$certFile --key=$keyFile -n $Namespace --dry-run=client -o yaml |
            kubectl apply -f -
    }

    # ── 4. Verify ─────────────────────────────────────────────────────────────────
    Write-Host "[4/4] Verifying..." -ForegroundColor Cyan
    kubectl get secret $SecretName -n $Namespace
    if ($LASTEXITCODE -eq 0) {
        Write-Host "`n  Secret '$SecretName' is present in namespace '$Namespace'." -ForegroundColor Green
    } else {
        Write-Host "`n  Secret not found — apply may have failed." -ForegroundColor Red
    }
} finally {
    Remove-Item -Recurse -Force $tmp -ErrorAction SilentlyContinue
}
