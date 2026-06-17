$ErrorActionPreference = 'Stop'
$files = @("chase-client-cert.pfx","fidelity-client-cert.pfx")
$pwCandidates = @("B0zzwell", "")
foreach ($file in $files) {
  if (-not (Test-Path $file)) {
    Write-Host "$($file): NOT FOUND"
    continue
  }
  $done = $false
  foreach ($pw in $pwCandidates) {
    try {
      # Use the constructor that accepts a path and password to avoid Import immutability errors
      $resolved = (Resolve-Path $file).Path
      $cert = New-Object System.Security.Cryptography.X509Certificates.X509Certificate2($resolved, $pw, [System.Security.Cryptography.X509Certificates.X509KeyStorageFlags]::Exportable)
      Write-Host "$($file): imported with password '$pw' ; HasPrivateKey=$($cert.HasPrivateKey)"
      $outName = [IO.Path]::GetFileNameWithoutExtension($file) + "-K0re.pfx"
      $bytes = $cert.Export([System.Security.Cryptography.X509Certificates.X509ContentType]::Pfx, "K0re")
      [System.IO.File]::WriteAllBytes($outName, $bytes)
      Write-Host "$($file): exported to $outName (protected with 'K0re')"
      $done = $true
      break
    } catch {
      Write-Host "$($file): failed to import with password '$pw' -> $($_.Exception.Message)"
    }
  }
    if (-not $done) { Write-Host "$($file): could not be opened with tested passwords" }
}
