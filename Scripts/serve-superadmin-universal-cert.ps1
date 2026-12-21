param(
    [string]$CertRoot = "certificates",
    [string]$OutDir,
    [switch]$InstallCurrentUserRoot,
    [switch]$InstallLocalMachineRoot,
    [switch]$ShowPem,
    [switch]$AsJson,
    [switch]$IncludePrivateMaterial
)

$ErrorActionPreference = "Stop"

$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$certDir = (Resolve-Path (Join-Path $repoRoot $CertRoot)).Path

$files = @{
    CaCrt = Join-Path $certDir "superadmin-universal-ca.crt"
    CaKey = Join-Path $certDir "superadmin-universal-ca.key"
    ClientCrt = Join-Path $certDir "superadmin-universal-client.crt"
    ClientKey = Join-Path $certDir "superadmin-universal-client.key"
    ClientPem = Join-Path $certDir "superadmin-universal-client.pem"
}

foreach ($entry in $files.GetEnumerator()) {
    if (-not (Test-Path $entry.Value)) {
        throw "Missing required file: $($entry.Value)"
    }
}

$caCert = New-Object System.Security.Cryptography.X509Certificates.X509Certificate2($files.CaCrt)
$clientCert = New-Object System.Security.Cryptography.X509Certificates.X509Certificate2($files.ClientCrt)
$caHash = (Get-FileHash -Path $files.CaCrt -Algorithm SHA256).Hash
$clientHash = (Get-FileHash -Path $files.ClientCrt -Algorithm SHA256).Hash

if ($InstallCurrentUserRoot) {
    Import-Certificate -FilePath $files.CaCrt -CertStoreLocation "Cert:\CurrentUser\Root" | Out-Null
}

if ($InstallLocalMachineRoot) {
    Import-Certificate -FilePath $files.CaCrt -CertStoreLocation "Cert:\LocalMachine\Root" | Out-Null
}

if ($OutDir) {
    $resolvedOutDir = (Resolve-Path -Path $OutDir -ErrorAction SilentlyContinue)
    if (-not $resolvedOutDir) {
        New-Item -Path $OutDir -ItemType Directory -Force | Out-Null
        $resolvedOutDir = Resolve-Path -Path $OutDir
    }

    Copy-Item -Path $files.CaCrt -Destination (Join-Path $resolvedOutDir "superadmin-universal-ca.crt") -Force
    Copy-Item -Path $files.ClientCrt -Destination (Join-Path $resolvedOutDir "superadmin-universal-client.crt") -Force
    Copy-Item -Path $files.ClientPem -Destination (Join-Path $resolvedOutDir "superadmin-universal-client.pem") -Force

    if ($IncludePrivateMaterial) {
        Copy-Item -Path $files.CaKey -Destination (Join-Path $resolvedOutDir "superadmin-universal-ca.key") -Force
        Copy-Item -Path $files.ClientKey -Destination (Join-Path $resolvedOutDir "superadmin-universal-client.key") -Force
    }
}

$result = [ordered]@{
    ca_subject = $caCert.Subject
    ca_thumbprint = $caCert.Thumbprint
    ca_not_after_utc = $caCert.NotAfter.ToUniversalTime().ToString("o")
    ca_sha256 = $caHash
    client_subject = $clientCert.Subject
    client_thumbprint = $clientCert.Thumbprint
    client_not_after_utc = $clientCert.NotAfter.ToUniversalTime().ToString("o")
    client_sha256 = $clientHash
    files = [ordered]@{
        ca_crt = $files.CaCrt
        client_crt = $files.ClientCrt
        client_pem = $files.ClientPem
        ca_key = if ($IncludePrivateMaterial) { $files.CaKey } else { "hidden (use -IncludePrivateMaterial)" }
        client_key = if ($IncludePrivateMaterial) { $files.ClientKey } else { "hidden (use -IncludePrivateMaterial)" }
    }
}

if ($AsJson) {
    $result | ConvertTo-Json -Depth 5
} else {
    Write-Host "Superadmin Universal mTLS certificate bundle"
    Write-Host "CA subject:        $($result.ca_subject)"
    Write-Host "CA thumbprint:     $($result.ca_thumbprint)"
    Write-Host "CA SHA256:         $($result.ca_sha256)"
    Write-Host "CA expires (UTC):  $($result.ca_not_after_utc)"
    Write-Host "Client subject:    $($result.client_subject)"
    Write-Host "Client thumbprint: $($result.client_thumbprint)"
    Write-Host "Client SHA256:     $($result.client_sha256)"
    Write-Host "Client expires:    $($result.client_not_after_utc)"
    Write-Host "CA cert path:      $($result.files.ca_crt)"
    Write-Host "Client cert path:  $($result.files.client_crt)"
    Write-Host "Client chain path: $($result.files.client_pem)"
    if ($IncludePrivateMaterial) {
        Write-Host "CA key path:       $($result.files.ca_key)"
        Write-Host "Client key path:   $($result.files.client_key)"
    } else {
        Write-Host "Private key paths hidden. Use -IncludePrivateMaterial to reveal/copy keys."
    }
}

if ($ShowPem) {
    Write-Host "`n----- BEGIN superadmin-universal-client.pem -----"
    Get-Content -Path $files.ClientPem
    Write-Host "----- END superadmin-universal-client.pem -----"
}
