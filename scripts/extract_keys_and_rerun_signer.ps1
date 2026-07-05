# Extract private keys from existing PFXs for a short client list and re-run the CA signer.
param(
    [string]$OpenSslPath = 'C:\Program Files\OpenSSL-Win64\bin\openssl.exe',
    [string[]]$Clients = @('elite','morrisonbank')
)

if (-not (Test-Path $OpenSslPath)) {
    Write-Host "OpenSSL binary not found at: $OpenSslPath" -ForegroundColor Red
    exit 2
}

$base = Join-Path $PSScriptRoot "..\deliverables\welcome_packs" | Resolve-Path -ErrorAction Stop
$base = $base.ProviderPath

foreach ($c in $Clients) {
    $dir = Join-Path $base ($c + '_prod')
    if (-not (Test-Path $dir)) {
        Write-Host ("Directory not found for client " + $c + ": " + $dir) -ForegroundColor Yellow
        continue
    }

    # try several common pfx name variants
    $candidates = @(
        Join-Path $dir ($c + '-client-cert-K0re.pfx'),
        Join-Path $dir ($c + '-client-cert.pfx'),
        Join-Path $dir ($c + 'client-cert-K0re.pfx'),
        Join-Path $dir ($c + 'client-cert.pfx')
    )

    $found = $null
    foreach ($p in $candidates) { if (Test-Path $p) { $found = $p; break } }

    if (-not $found) {
        # fallback: any pfx in the folder containing the client name
        $pf = Get-ChildItem -Path $dir -Filter *.pfx -File -ErrorAction SilentlyContinue | Where-Object { $_.Name -match $c } | Select-Object -First 1
        if ($pf) { $found = $pf.FullName }
    }

    if (-not $found) {
        Write-Host ("No PFX found for " + $c + " in " + $dir) -ForegroundColor Yellow
        continue
    }

    $keyOut = Join-Path $dir ($c + '.key.pem')
    Write-Host "Extracting key for $c from $found -> $keyOut"
    & "${OpenSslPath}" pkcs12 -in "$found" -nocerts -nodes -passin pass:K0re -out "$keyOut" 2>&1 | Write-Host
    if ($LASTEXITCODE -ne 0) {
        Write-Host "Failed to extract key for $c from $found" -ForegroundColor Red
    }
}

Write-Host "Running signer script using OpenSSL: $OpenSslPath"
& pwsh -NoProfile -ExecutionPolicy Bypass -File (Join-Path $PSScriptRoot 'sign_and_create_pfx_with_korenet_ca.ps1') -OpenSslPath $OpenSslPath

exit 0
