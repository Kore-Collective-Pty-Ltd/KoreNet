# Generates a JSON mapping of CSRs, private keys, certs, and PFXs for welcome_packs
$base = Join-Path $PSScriptRoot "..\deliverables\welcome_packs" | Resolve-Path -ErrorAction Stop
$base = $base.ProviderPath
$dirs = Get-ChildItem -Path $base -Directory -ErrorAction SilentlyContinue | Where-Object { $_.Name -like '*_prod' }
$result = @()
foreach ($d in $dirs) {
    $client = ($d.Name -replace '_prod$','')
    $csr = Join-Path $d.FullName ($client + '.csr.pem')
    $key = Join-Path $d.FullName ($client + '.key.pem')
    $cert = Join-Path $d.FullName ($client + '.cert.pem')
    $pfx1 = Join-Path $d.FullName ($client + '-client-cert-K0re.pfx')
    $pfx2 = Join-Path $d.FullName ($client + '-client-cert.pfx')
    $pfxAlt = Get-ChildItem -Path $d.FullName -Filter *.pfx -File -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($pfxAlt) { $pfxAlt = $pfxAlt.FullName }
    $entry = [PSCustomObject]@{
        Client = $client
        Folder = $d.FullName
        CSR = @{ Path = $csr; Exists = (Test-Path $csr) }
        Key = @{ Path = $key; Exists = (Test-Path $key) }
        Cert = @{ Path = $cert; Exists = (Test-Path $cert) }
        PfxCandidates = @(
            @{ Path = $pfx1; Exists = (Test-Path $pfx1) },
            @{ Path = $pfx2; Exists = (Test-Path $pfx2) },
            @{ Path = $pfxAlt; Exists = ($pfxAlt -ne $null) }
        )
    }
    $result += $entry
}
$out = Join-Path $base 'mapping.json'
$result | ConvertTo-Json -Depth 4 | Out-File -FilePath $out -Encoding UTF8
Write-Host "Mapping written to: $out" -ForegroundColor Green
$result | Format-Table Client, @{Label='CSR';Expression={$_.CSR.Exists}}, @{Label='Key';Expression={$_.Key.Exists}}, @{Label='Cert';Expression={$_.Cert.Exists}}, @{Label='AnyPFX';Expression={$_.PfxCandidates | Where-Object {$_.'Exists'} | Measure-Object | Select-Object -ExpandProperty Count}} -AutoSize
