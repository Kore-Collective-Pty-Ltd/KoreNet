#requires -Version 7
<#
.SYNOPSIS
  Issue the Kore Collective SuperAdmin mTLS client certificate from the dedicated
  KoreNet Omega777 SuperAdmin Root CA and trust that root on the mTLS ingresses.

.DESCRIPTION
  Run the phases in order; each is idempotent and safe to re-run.

    Plan      Read-only (default). Shows CA, client certificate and trust-bundle state.
    CreateCA  Applies deploy/pki/omega777-superadmin/root-ca.yaml and waits until Ready.
    IssueLeaf Creates a NON-EXPORTABLE RSA-3072 key and CSR in Cert:\CurrentUser\My
              (certreq), has the SuperAdmin CA sign it via a cert-manager
              CertificateRequest, then installs the signed certificate onto that key.
              The private key never leaves this machine.
    Trust     Backs up each trust bundle's ca.crt to -BackupDir, then appends ONLY the
              SuperAdmin root CA. Existing trusted CAs are kept, so nothing that works
              today stops working.
    Verify    TLS handshake to the runbook executor /health with the new certificate.
    Rollback  Restores every trust bundle from the backups taken by Trust.

  The root CA public certificate is read from the cert-manager CertificateRequest
  status, never from the CA secret. Trust bundles are read via ca.crt only.
#>
param(
  [ValidateSet('Plan', 'CreateCA', 'IssueLeaf', 'Trust', 'Verify', 'Rollback')]
  [string]$Phase = 'Plan',
  [string]$BackupDir = (Join-Path $env:LOCALAPPDATA 'KoreNet\pki\omega777-superadmin'),
  [ValidateRange(1, 397)]
  [int]$ValidityDays = 365
)

$ErrorActionPreference = 'Stop'
$RepoRoot = Split-Path (Split-Path $PSScriptRoot -Parent) -Parent
$CaManifest = Join-Path $RepoRoot 'deploy\pki\omega777-superadmin\root-ca.yaml'
$CaNamespace = 'cert-manager'
$CaCertificateName = 'korenet-omega777-superadmin-root-ca'
$CaCommonName = 'KoreNet Omega777 SuperAdmin Root CA'
$IssuerName = 'korenet-omega777-superadmin-ca'
$LeafCommonName = 'Kore Collective SuperAdmin'
$LeafSubject = "CN=$LeafCommonName, OU=KoreNet Omega777 Sovereign Stack, O=Kore Collective (Pty) Ltd, C=ZA"
$LeafEmail = 'bryan@korenet.cloud'
$RequestNamespace = 'korenet-copilot'
$TrustBundles = @(
  'default/korenet-client-mtls',
  'korenet-copilot/korenet-client-mtls',
  'korenet/korenet-client-mtls'
)
$ProbeUrl = 'https://mcp-runbook-executor.korenet.cloud/health'

function Invoke-Kubectl([string[]]$KubectlArgs) {
  $output = & kubectl @KubectlArgs 2>&1
  if ($LASTEXITCODE -ne 0) { throw "kubectl $($KubectlArgs -join ' ') failed: $($output | Out-String)" }
  return ($output | Out-String)
}

function ConvertFrom-PemBundle([string]$Pem) {
  [regex]::Matches($Pem, '-----BEGIN CERTIFICATE-----[\s\S]+?-----END CERTIFICATE-----') |
    ForEach-Object { [Security.Cryptography.X509Certificates.X509Certificate2]::CreateFromPem($_.Value) }
}

function Get-RootCa {
  $requests = (Invoke-Kubectl @('-n', $CaNamespace, 'get', 'certificaterequest', '-o', 'json') | ConvertFrom-Json).items |
    Where-Object { $_.metadata.annotations.'cert-manager.io/certificate-name' -eq $CaCertificateName -and $_.status.certificate } |
    Sort-Object { [datetime]$_.metadata.creationTimestamp } -Descending
  if (-not $requests) { throw 'SuperAdmin root CA is not issued yet; run -Phase CreateCA first.' }
  $pem = [Text.Encoding]::ASCII.GetString([Convert]::FromBase64String($requests[0].status.certificate)).Trim()
  $cert = @(ConvertFrom-PemBundle $pem)
  if ($cert.Count -ne 1 -or $cert[0].Subject -notlike "*CN=$CaCommonName*" -or $cert[0].Subject -ne $cert[0].Issuer) {
    throw 'Root CA certificate from cert-manager is not the expected self-signed SuperAdmin root.'
  }
  [pscustomobject]@{ Pem = $pem; Certificate = $cert[0]; Thumbprint = $cert[0].Thumbprint }
}

function Get-BundlePem([string]$Ref) {
  $namespace, $name = $Ref.Split('/')
  $encoded = (Invoke-Kubectl @('-n', $namespace, 'get', 'secret', $name, '-o', 'jsonpath={.data.ca\.crt}')).Trim()
  if (-not $encoded) { throw "$Ref has no ca.crt" }
  $pem = [Text.Encoding]::ASCII.GetString([Convert]::FromBase64String($encoded))
  if ($pem -match 'PRIVATE KEY') { throw "$Ref ca.crt unexpectedly contains a private key; aborting." }
  return $pem
}

function Set-BundlePem([string]$Ref, [string]$Pem) {
  $namespace, $name = $Ref.Split('/')
  $patchFile = Join-Path ([IO.Path]::GetTempPath()) "omega777-trust-$([guid]::NewGuid().ToString('N')).json"
  try {
    @{ data = @{ 'ca.crt' = [Convert]::ToBase64String([Text.Encoding]::ASCII.GetBytes($Pem)) } } |
      ConvertTo-Json -Compress | Set-Content -Encoding ascii $patchFile
    Invoke-Kubectl @('-n', $namespace, 'patch', 'secret', $name, '--type', 'merge', '--patch-file', $patchFile) | Out-Null
  }
  finally { Remove-Item $patchFile -Force -ErrorAction SilentlyContinue }
}

function Get-BackupPath([string]$Ref) { Join-Path $BackupDir (($Ref -replace '/', '__') + '.ca.crt') }

function Find-LeafCertificate {
  Get-ChildItem Cert:\CurrentUser\My |
    Where-Object {
      $_.Subject -like "*CN=$LeafCommonName*" -and $_.Issuer -like "*CN=$CaCommonName*" -and
      $_.HasPrivateKey -and $_.NotAfter -gt (Get-Date)
    } |
    Sort-Object NotAfter -Descending | Select-Object -First 1
}

switch ($Phase) {
  'Plan' {
    $caReady = (& kubectl -n $CaNamespace get certificate $CaCertificateName -o 'jsonpath={.status.conditions[?(@.type=="Ready")].status}' 2>$null)
    $root = $null
    try { $root = Get-RootCa } catch { }
    $leaf = Find-LeafCertificate
    [pscustomobject]@{
      RootCaReady       = [bool]($caReady -eq 'True')
      RootCaThumbprint  = $root.Thumbprint
      ClientCertificate = if ($leaf) { "$($leaf.Thumbprint) (expires $($leaf.NotAfter.ToString('yyyy-MM-dd')))" } else { 'not issued' }
    } | Format-List
    foreach ($ref in $TrustBundles) {
      $certs = @(ConvertFrom-PemBundle (Get-BundlePem $ref))
      [pscustomobject]@{
        TrustBundle      = $ref
        TrustedCas       = $certs.Count
        SuperAdminRoot   = if ($root) { [bool]($certs.Thumbprint -contains $root.Thumbprint) } else { $false }
        BackupTaken      = Test-Path (Get-BackupPath $ref)
      }
    }
  }

  'CreateCA' {
    Invoke-Kubectl @('apply', '-f', $CaManifest) | Write-Output
    Invoke-Kubectl @('-n', $CaNamespace, 'wait', '--for=condition=Ready', "certificate/$CaCertificateName", '--timeout=180s') | Write-Output
    Invoke-Kubectl @('wait', '--for=condition=Ready', "clusterissuer/$IssuerName", '--timeout=120s') | Write-Output
    $root = Get-RootCa
    "Root CA ready: $($root.Certificate.Subject) thumbprint=$($root.Thumbprint) expires=$($root.Certificate.NotAfter.ToString('yyyy-MM-dd'))"
  }

  'IssueLeaf' {
    $existing = Find-LeafCertificate
    if ($existing) { "Client certificate already installed: $($existing.Thumbprint) (expires $($existing.NotAfter.ToString('yyyy-MM-dd')))"; break }
    $root = Get-RootCa
    $work = Join-Path ([IO.Path]::GetTempPath()) "omega777-superadmin-$([guid]::NewGuid().ToString('N'))"
    New-Item -ItemType Directory -Path $work | Out-Null
    try {
      $inf = Join-Path $work 'request.inf'
      $csr = Join-Path $work 'request.csr'
      @"
[Version]
Signature = "`$Windows NT`$"

[NewRequest]
Subject = "$LeafSubject"
KeyAlgorithm = RSA
KeyLength = 3072
KeySpec = 1
KeyUsage = 0xa0
Exportable = FALSE
MachineKeySet = FALSE
ProviderName = "Microsoft Software Key Storage Provider"
HashAlgorithm = sha256
RequestType = PKCS10

[EnhancedKeyUsageExtension]
OID = 1.3.6.1.5.5.7.3.2

[Extensions]
2.5.29.17 = "{text}"
_continue_ = "email=$LeafEmail"
"@ | Set-Content -Encoding ascii $inf
      & certreq.exe -new -q $inf $csr | Out-Null
      if ($LASTEXITCODE -ne 0) { throw 'certreq -new failed to create the key and CSR.' }

      $csrPem = (Get-Content -Raw $csr) -replace 'NEW CERTIFICATE REQUEST', 'CERTIFICATE REQUEST'
      $requestName = "kore-collective-superadmin-mtls-$(Get-Date -Format 'yyyyMMddHHmmss')"
      $requestFile = Join-Path $work 'certificaterequest.json'
      @{
        apiVersion = 'cert-manager.io/v1'
        kind       = 'CertificateRequest'
        metadata   = @{ name = $requestName; namespace = $RequestNamespace; labels = @{ 'korenet.cloud/pki' = 'omega777-superadmin' } }
        spec       = @{
          request   = [Convert]::ToBase64String([Text.Encoding]::ASCII.GetBytes($csrPem))
          issuerRef = @{ group = 'cert-manager.io'; kind = 'ClusterIssuer'; name = $IssuerName }
          duration  = "$($ValidityDays * 24)h"
          isCA      = $false
          usages    = @('client auth', 'digital signature', 'key encipherment')
        }
      } | ConvertTo-Json -Depth 6 | Set-Content -Encoding ascii $requestFile
      Invoke-Kubectl @('apply', '-f', $requestFile) | Write-Output

      $signedPem = $null
      $deadline = (Get-Date).AddSeconds(180)
      while (-not $signedPem -and (Get-Date) -lt $deadline) {
        Start-Sleep -Seconds 3
        $request = Invoke-Kubectl @('-n', $RequestNamespace, 'get', 'certificaterequest', $requestName, '-o', 'json') | ConvertFrom-Json
        $denied = $request.status.conditions | Where-Object { $_.type -in 'Denied', 'InvalidRequest' -and $_.status -eq 'True' }
        $failed = $request.status.conditions | Where-Object { $_.type -eq 'Ready' -and $_.status -eq 'False' -and $_.reason -eq 'Failed' }
        if ($denied -or $failed) { throw "CertificateRequest $requestName rejected: $(($denied + $failed | ForEach-Object message) -join '; ')" }
        if ($request.status.certificate) {
          $signedPem = [Text.Encoding]::ASCII.GetString([Convert]::FromBase64String($request.status.certificate))
        }
      }
      if (-not $signedPem) { throw "CertificateRequest $requestName was not signed within 180s (check cert-manager approval)." }

      $signed = @(ConvertFrom-PemBundle $signedPem)[0]
      if ($signed.Issuer -ne $root.Certificate.Subject) { throw 'Signed certificate was not issued by the SuperAdmin root CA.' }
      $cer = Join-Path $work 'signed.cer'
      Set-Content -Encoding ascii -Path $cer -Value $signedPem
      # certreq -accept refuses certificates whose root is not trusted locally, so
      # import the certificate and bind it to the pending key with -repairstore.
      if (-not (Test-Path "Cert:\CurrentUser\My\$($signed.Thumbprint)")) {
        Import-Certificate -FilePath $cer -CertStoreLocation Cert:\CurrentUser\My | Out-Null
      }
      & certutil.exe -user -repairstore my $signed.Thumbprint | Out-Null
      if ($LASTEXITCODE -ne 0) { throw 'certutil -repairstore failed to bind the signed certificate to its key.' }
      $installed = Get-Item "Cert:\CurrentUser\My\$($signed.Thumbprint)"
      if (-not $installed.HasPrivateKey) { throw 'Installed certificate is not bound to its private key.' }
      "Client certificate installed: $($installed.Thumbprint) subject=$($installed.Subject) expires=$($installed.NotAfter.ToString('yyyy-MM-dd'))"
    }
    finally { Remove-Item $work -Recurse -Force -ErrorAction SilentlyContinue }
  }

  'Trust' {
    $root = Get-RootCa
    New-Item -ItemType Directory -Force -Path $BackupDir | Out-Null
    foreach ($ref in $TrustBundles) {
      $pem = Get-BundlePem $ref
      $backup = Get-BackupPath $ref
      # Keep the first (pre-change) backup so Rollback always restores the original bundle.
      if (-not (Test-Path $backup)) { Set-Content -Encoding ascii -NoNewline -Path $backup -Value $pem }
      $thumbprints = @(ConvertFrom-PemBundle $pem).Thumbprint
      if ($thumbprints -contains $root.Thumbprint) { "$ref already trusts the SuperAdmin root"; continue }
      Set-BundlePem $ref ($pem.TrimEnd() + "`n" + $root.Pem + "`n")
      $after = @(ConvertFrom-PemBundle (Get-BundlePem $ref)).Thumbprint
      if ($after -notcontains $root.Thumbprint -or $after.Count -ne $thumbprints.Count + 1) {
        throw "$ref did not update as expected; run -Phase Rollback."
      }
      "$ref now trusts $($after.Count) CAs (added SuperAdmin root; backup: $backup)"
    }
  }

  'Verify' {
    $leaf = Find-LeafCertificate
    if (-not $leaf) { throw 'No SuperAdmin client certificate installed; run -Phase IssueLeaf first.' }
    $status = & curl.exe -s -o NUL -w '%{http_code}' --cert "CurrentUser\My\$($leaf.Thumbprint)" $ProbeUrl
    [pscustomobject]@{ Endpoint = $ProbeUrl; Certificate = $leaf.Thumbprint; HttpStatus = $status; Accepted = ($status -ne '400' -and $status -ne '000') }
  }

  'Rollback' {
    foreach ($ref in $TrustBundles) {
      $backup = Get-BackupPath $ref
      if (-not (Test-Path $backup)) { "$ref has no backup; left unchanged"; continue }
      Set-BundlePem $ref (Get-Content -Raw $backup)
      "$ref restored from $backup"
    }
  }
}
