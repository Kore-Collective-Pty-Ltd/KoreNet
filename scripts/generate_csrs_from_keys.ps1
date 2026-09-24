param(
    [string]$OpenSslPath = 'C:\Program Files\OpenSSL-Win64\bin\openssl.exe',
    [string[]]$Clients = @('elite','morrisonbank')
)

if (-not (Test-Path $OpenSslPath)) {
    Write-Host "OpenSSL not found at: $OpenSslPath" -ForegroundColor Red
    exit 2
}

$base = Join-Path $PSScriptRoot "..\deliverables\welcome_packs" | Resolve-Path -ErrorAction Stop
$base = $base.ProviderPath

foreach ($c in $Clients) {
    $dir = Join-Path $base ($c + '_prod')
    if (-not (Test-Path $dir)) {
        Write-Host "Skipping $c, dir not found: $dir" -ForegroundColor Yellow
        continue
    }

    $key = Join-Path $dir ($c + '.key.pem')
    $csr = Join-Path $dir ($c + '.csr.pem')

    if (-not (Test-Path $key)) {
        Write-Host ("Key not found for " + $c + ": " + $key) -ForegroundColor Yellow
        continue
    }

    Write-Host "Generating CSR for $c from key: $key -> $csr"
    $argList = @('req','-new','-key', $key, '-subj', "/CN=$c", '-out', $csr)
    $proc = Start-Process -FilePath $OpenSslPath -ArgumentList $argList -NoNewWindow -Wait -PassThru -ErrorAction SilentlyContinue
    if ($proc.ExitCode -ne 0) {
        Write-Host "OpenSSL failed for $c, exitcode=$($proc.ExitCode)" -ForegroundColor Red
    } else {
        Write-Host "CSR written: $csr" -ForegroundColor Green
    }
}

exit 0
