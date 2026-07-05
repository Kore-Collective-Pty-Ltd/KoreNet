# Generate MANIFEST.csv for deliverables/welcome_packs: SHA256 checksums and PFX QA
$repoRoot = Resolve-Path (Join-Path $PSScriptRoot '..')
$base = Join-Path $repoRoot 'deliverables\welcome_packs'
$manifestPath = Join-Path $base 'MANIFEST.csv'
$reportPath = Join-Path $base 'MANIFEST_QA.txt'

$files = Get-ChildItem -Path $base -Recurse -File -ErrorAction SilentlyContinue | Where-Object { $_.Extension -in '.zip','.pfx' }
if (-not $files) { Write-Host "No .zip or .pfx files found in $base"; exit 0 }

$rows = @()
$qaLines = @()

foreach ($f in $files) {
    try {
        $hash = (Get-FileHash -Path $f.FullName -Algorithm SHA256).Hash
    } catch {
        $hash = "ERROR: $($_)"
    }

    $hasPrivateKey = 'NA'
    $subject = ''
    if ($f.Extension -ieq '.pfx') {
        # Try loading with known test password 'K0re' first, then without password
        $loaded = $false
        foreach ($pw in @('K0re','')) {
            try {
                $cert = New-Object System.Security.Cryptography.X509Certificates.X509Certificate2($f.FullName,$pw,[System.Security.Cryptography.X509Certificates.X509KeyStorageFlags]::Exportable)
                $hasPrivateKey = $cert.HasPrivateKey
                $subject = $cert.Subject
                $loaded = $true
                break
            } catch {
                # continue trying
            }
        }
        if (-not $loaded) { $hasPrivateKey = 'LOAD_FAILED' }

        $qaLines += ("PFX: $($f.Name) -> HasPrivateKey: $hasPrivateKey, Subject: $subject")
    }

    $rows += [pscustomobject]@{
        FileName = $f.Name
        RelativePath = $f.FullName.Replace($base + '\\','')
        FullPath = $f.FullName
        Type = $f.Extension.TrimStart('.')
        SHA256 = $hash
        HasPrivateKey = $hasPrivateKey
        Subject = $subject
    }
}

$rows | Sort-Object Type, FileName | Export-Csv -Path $manifestPath -NoTypeInformation -Encoding UTF8
$qaLines | Out-File -FilePath $reportPath -Encoding UTF8

Write-Host "MANIFEST written to: $manifestPath"
Write-Host "QA report written to: $reportPath"

# Print a short summary
Write-Host "Summary:" -ForegroundColor Cyan
Write-Host ("  Files processed: {0}" -f $rows.Count)
$countPfx = ($rows | Where-Object { $_.Type -eq 'pfx' }).Count
Write-Host ("  PFX files: {0}" -f $countPfx)
$bad = ($rows | Where-Object { $_.Type -eq 'pfx' -and ($_.HasPrivateKey -ne 'True') })
if ($bad) {
    Write-Host "  PFXs missing private key or failed to load:" -ForegroundColor Yellow
    $bad | ForEach-Object { Write-Host ("    {0} -> {1}" -f $_.FileName,$_.HasPrivateKey) }
} else {
    Write-Host "  All PFXs loaded and contain private keys." -ForegroundColor Green
}
