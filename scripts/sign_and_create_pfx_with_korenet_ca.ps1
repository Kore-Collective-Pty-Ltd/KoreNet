param(
    [string]$CACertPath = "Infrastructure/helm/korenet-temp.crt",
    [string]$CAKeyPath  = "Infrastructure/helm/korenet-temp.key",
    [string]$Password   = 'K0re',
    [string]$OpenSslPath = ''
)

Write-Host "Signing CSRs under deliverables/welcome_packs using CA cert: $CACertPath and CA key: $CAKeyPath"

# locate OpenSSL
if ($OpenSslPath -and (Test-Path $OpenSslPath)) {
    # Use explicit binary if provided (helps when PATH resolution fails)
    $openssl = (Resolve-Path -Path $OpenSslPath -ErrorAction SilentlyContinue)?.ProviderPath
    Write-Host "Using explicit OpenSSL path: $openssl"
} else {
    $openssl = (Get-Command openssl -ErrorAction SilentlyContinue)?.Path
}

if (-not $openssl) {
    Write-Host "OpenSSL not found in PATH or via -OpenSslPath. This script requires OpenSSL to sign CSRs and assemble PFXs." -ForegroundColor Red
    exit 2
}

$base = Join-Path $PSScriptRoot "..\deliverables\welcome_packs" | Resolve-Path -ErrorAction Stop
$csrFiles = Get-ChildItem -Path $base -Recurse -Filter *.csr.pem -File -ErrorAction SilentlyContinue
if (-not $csrFiles -or $csrFiles.Count -eq 0) {
    Write-Host "No CSR files found under $base" -ForegroundColor Yellow
    exit 0
}

$report = @()
foreach ($csr in $csrFiles) {
    $folder = $csr.DirectoryName
    $name = $csr.Name
    # extract client name e.g. elite.csr.pem -> elite
    $client = $name -replace '\.csr\.pem$',''
    $keyPath = Join-Path $folder ("$client.key.pem")
    $signed = Join-Path $folder ("$client.signed.crt")
    $pfxOut = Join-Path $folder ("$client-client-cert-K0re.pfx")

    if (-not (Test-Path $keyPath)) {
        Write-Host "[SKIP] ${client}: private key not found at $keyPath" -ForegroundColor Yellow
        $report += [pscustomobject]@{Client=$client; CSR=$csr.FullName; KeyPresent=$false; Signed= $false; PfxCreated=$false}
        continue
    }

    Write-Host "Signing CSR for $client..."
    # Use the 'x509' subcommand to sign a CSR into a certificate
    $x509Args = @('x509','-req','-in', $csr.FullName, '-CA', $CACertPath, '-CAkey', $CAKeyPath, '-CAcreateserial', '-out', $signed, '-days', '825', '-sha256')
    $proc = & $openssl @x509Args 2>&1
    if ($LASTEXITCODE -ne 0) {
        Write-Host "[ERROR] signing $client failed: $proc" -ForegroundColor Red
        $report += [pscustomobject]@{Client=$client; CSR=$csr.FullName; KeyPresent=$true; Signed= $false; PfxCreated=$false}
        continue
    }

    Write-Host "Creating PFX for $client..."
    # Build OpenSSL pkcs12 export arguments
    $pkcs12Args = @('pkcs12','-export','-inkey', $keyPath, '-in', $signed, '-certfile', $CACertPath, '-out', $pfxOut, '-passout', "pass:$Password")
    $proc2 = & $openssl @pkcs12Args 2>&1
    if ($LASTEXITCODE -ne 0) {
        Write-Host "[ERROR] creating PFX for $client failed: $proc2" -ForegroundColor Red
        $report += [pscustomobject]@{Client=$client; CSR=$csr.FullName; KeyPresent=$true; Signed= $true; PfxCreated=$false}
        continue
    }

    Write-Host "[OK] Created signed cert $signed and PFX $pfxOut" -ForegroundColor Green
    $report += [pscustomobject]@{Client=$client; CSR=$csr.FullName; KeyPresent=$true; Signed= $true; PfxCreated=$true; PfxPath=$pfxOut}
}

$report | Format-Table -AutoSize

# Persist a small report
$reportPath = Join-Path $base 'signing_report.json'
$report | ConvertTo-Json -Depth 3 | Out-File -FilePath $reportPath -Encoding UTF8
Write-Host "Signing report written to: $reportPath"

exit 0