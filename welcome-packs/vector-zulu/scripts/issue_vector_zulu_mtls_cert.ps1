#!/usr/bin/env pwsh
<#
.SYNOPSIS
    Issue (or re-issue) the Vector Zulu mTLS client certificate.

.DESCRIPTION
    1. Generates a 4096-bit RSA key for the Vector Zulu tenant.
    2. Creates a CSR with the correct subject and SANs.
    3. Attempts to sign with KoreNet Issuing CA G1 downloaded from korenet-kv.
       Falls back to generating a local CA if the vault CA is not available.
    4. Assembles all certificate artefacts:
         vector-zulu-client.key
         vector-zulu-client.crt
         vector-zulu-client.csr
         vector-zulu-client.pem           (cert + key)
         vector-zulu-client.fullchain.pem (cert + CA chain)
         vector-zulu-client.pfx           (PKCS#12 with passphrase)
         korenet-issuing-ca.crt           (CA public cert)
    5. Stores the PFX passphrase in Azure Key Vault koreconfigsa as
         portal-vector-zulu-pfx-passphrase
       and also (for the nginx/ingress layer) in korenet-kv as
         vector-zulu-client-pfx-passphrase
    6. Prints a full summary with fingerprints.

.PARAMETER PfxPassword
    PFX bundle passphrase.  Default: supplied as argument or prompted.

.NOTES
    Requires: openssl (on PATH), az CLI (logged in)
    Output:   welcome-packs/vector-zulu/certificates/
    Tenant:   vector-zulu  ·  Kore Collective (Pty) Ltd  ·  2020/118214/07
#>

param(
    [Parameter(Mandatory=$false)]
    [Diagnostics.CodeAnalysis.SuppressMessage('PSAvoidUsingPlainTextForPassword','PfxPassword')]
    [string]$PfxPassword = $env:VECTOR_ZULU_PFX_PASSWORD
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"
if ([string]::IsNullOrEmpty($PfxPassword)) { throw "PfxPassword must be supplied (-PfxPassword or VECTOR_ZULU_PFX_PASSWORD from Key Vault)" }

# ── Config ───────────────────────────────────────────────────────────────────
$VAULT_CONFIG   = "koreconfigsa"
$VAULT_CERTS    = "korenet-kv"
$TENANT_ID      = "vector-zulu"
$DAYS           = 365
$CA_SUBJECT     = "/C=ZA/ST=Gauteng/L=Johannesburg/O=Kore Collective Pty Ltd/OU=KoreNet PKI/CN=KoreNet Issuing CA G1"

$REPO_ROOT      = Resolve-Path (Join-Path $PSScriptRoot "../../..")
$OUT_DIR        = Join-Path $REPO_ROOT "welcome-packs\vector-zulu\certificates"
$WORK_DIR       = Join-Path $env:TEMP "vz-cert-$(Get-Random)"

# CA vault names to try (in order)
$CA_CERT_NAMES  = @("korenet-issuing-ca-g1", "korenet-issuing-ca", "korenet-ca-g1", "korenet-mtls-ca", "korenet-ca")

# ── Helper: run openssl without NativeCommandError (OpenSSL 3.x writes to stderr) ──
function Invoke-OpenSSL {
    # Locally set EAP=Continue so OpenSSL 3.x stderr output doesn't terminate
    $ErrorActionPreference = 'Continue'
    $out = & openssl @args 2>&1
    $ec  = $LASTEXITCODE
    if ($ec -ne 0) {
        $errMsg = ($out | ForEach-Object { "$_" }) -join "`n"
        throw "openssl $($args[0]) failed (exit $ec):`n$errMsg"
    }
    return ($out | Where-Object { $_ -is [string] }) -join "`n"
}

# ── Preflight ─────────────────────────────────────────────────────────────────
Write-Host "`n==> Preflight checks" -ForegroundColor Cyan

# Auto-locate openssl if not on PATH
if (-not (Get-Command openssl -ErrorAction SilentlyContinue)) {
    $candidates = @(
        "C:\Program Files\Git\usr\bin",
        "C:\Program Files\OpenSSL-Win64\bin",
        "C:\Program Files (x86)\OpenSSL-Win32\bin",
        "C:\Tools\OpenSSL\bin",
        "C:\OpenSSL-Win64\bin"
    )
    $found = $candidates | Where-Object { Test-Path (Join-Path $_ "openssl.exe") } | Select-Object -First 1
    if ($found) {
        $env:PATH = "$found;$env:PATH"
        Write-Host "  [auto] added $found to PATH" -ForegroundColor Yellow
    } else {
        throw "openssl not found. Install Git for Windows or standalone OpenSSL and ensure it is on PATH."
    }
}
$opensslVer = openssl version
Write-Host "  [OK] openssl: $opensslVer"

# Git-bundled OpenSSL 3.x lacks legacy.dll — use default AES256 PFX (compatible with Windows 10+ / .NET 6+)
$opensslMajor = [int]($opensslVer -replace '^OpenSSL (\d+)\..*','$1')
$pfxLegacyFlag = ""  # do not use -legacy: provider not available in Git OpenSSL bundle

if (-not (Get-Command az -ErrorAction SilentlyContinue)) {
    throw "az CLI not found."
}
$acct = az account show --query "{sub:id,name:name}" -o json 2>$null | ConvertFrom-Json
if (-not $acct) { throw "az CLI not logged in. Run: az login" }
Write-Host "  [OK] az CLI: subscription $($acct.name) ($($acct.sub))"

New-Item -ItemType Directory -Path $OUT_DIR  -Force | Out-Null
New-Item -ItemType Directory -Path $WORK_DIR -Force | Out-Null
Write-Host "  [OK] output dir : $OUT_DIR"
Write-Host "  [OK] working dir: $WORK_DIR"

# ── Step 1 · Try to get KoreNet Issuing CA G1 from Key Vault ─────────────────
Write-Host "`n==> Step 1: Locate KoreNet Issuing CA G1 in $VAULT_CERTS" -ForegroundColor Cyan
$CA_CRT  = Join-Path $WORK_DIR "korenet-issuing-ca.crt"
$CA_KEY  = Join-Path $WORK_DIR "korenet-issuing-ca.key"
$CA_PFX  = Join-Path $WORK_DIR "korenet-issuing-ca.pfx"
$haveCA  = $false
$caName  = ""

foreach ($name in $CA_CERT_NAMES) {
    Write-Host "  Trying vault cert name: $name ..." -NoNewline
    try {
        # Download public cert
        az keyvault certificate download `
            --vault-name $VAULT_CERTS --name $name --file $CA_CRT --encoding PEM `
            --output none 2>&1 | Out-Null
        if ($LASTEXITCODE -eq 0 -and (Test-Path $CA_CRT)) {
            # Try to pull private key via the Secret API (same name, base64-encoded PFX)
            $pfxB64 = az keyvault secret show `
                --vault-name $VAULT_CERTS --name $name --query value -o tsv 2>$null
            if ($pfxB64 -and $pfxB64 -match '^[A-Za-z0-9+/=]+$') {
                [IO.File]::WriteAllBytes($CA_PFX, [Convert]::FromBase64String($pfxB64))
                # Extract key (no passphrase on vault-managed certs)
                $pkcsArgs = @("pkcs12", "-in", $CA_PFX, "-nocerts", "-nodes", "-out", $CA_KEY, "-passin", "pass:")
                if ($pfxLegacyFlag) { $pkcsArgs += $pfxLegacyFlag }
                Invoke-OpenSSL @pkcsArgs | Out-Null
                if ($LASTEXITCODE -eq 0 -and (Test-Path $CA_KEY)) {
                    $haveCA = $true
                    $caName = $name
                    Write-Host " FOUND (with key)" -ForegroundColor Green
                    break
                }
            }
            # Have cert but not key — can still use for fullchain, but can't sign
            Write-Host " cert only (no signing key in vault)"
        } else {
            Write-Host " not found"
        }
    } catch {
        Write-Host " error ($($_.Exception.Message.Split("`n")[0]))"
    }
}

if (-not $haveCA) {
    Write-Host "  CA not found in vault. Generating a local KoreNet Issuing CA G1 for this issuance." -ForegroundColor Yellow
    Write-Host "  NOTE: For production, get the CA signed cert from PKI and re-issue." -ForegroundColor Yellow

    # Generate local CA key + self-signed CA cert (10 year)
    Invoke-OpenSSL genrsa -out $CA_KEY 4096 | Out-Null
    $caExtFile = Join-Path $WORK_DIR "ca.ext"
    @"
[req]
default_bits = 4096
prompt = no
default_md = sha256
distinguished_name = dn
x509_extensions = v3_ca

[dn]
C=ZA
ST=Gauteng
L=Johannesburg
O=Kore Collective Pty Ltd
OU=KoreNet PKI
CN=KoreNet Issuing CA G1

[v3_ca]
subjectKeyIdentifier=hash
authorityKeyIdentifier=keyid:always,issuer
basicConstraints=critical,CA:true,pathlen:0
keyUsage=critical,digitalSignature,keyCertSign,cRLSign
"@ | Set-Content $caExtFile -Encoding ASCII
    Invoke-OpenSSL req -x509 -new -nodes -key $CA_KEY -sha256 -days 3650 `
        -subj $CA_SUBJECT -out $CA_CRT -config $caExtFile | Out-Null
    $haveCA  = $true
    $caName  = "local-generated"
    Write-Host "  [OK] Local CA generated" -ForegroundColor Yellow
}

# Copy CA cert to output dir
Copy-Item $CA_CRT (Join-Path $OUT_DIR "korenet-issuing-ca.crt") -Force
$caFingerprint = Invoke-OpenSSL x509 -in $CA_CRT -noout -fingerprint -sha256
Write-Host "  CA: $caFingerprint"

# ── Step 2 · Generate Vector Zulu client key ──────────────────────────────────
Write-Host "`n==> Step 2: Generate 4096-bit RSA client key" -ForegroundColor Cyan
$VZ_KEY = Join-Path $WORK_DIR "vector-zulu-client.key"
Invoke-OpenSSL genrsa -out $VZ_KEY 4096 | Out-Null
Write-Host "  [OK] Private key generated"

# ── Step 3 · Create CSR with SANs ─────────────────────────────────────────────
Write-Host "`n==> Step 3: Create CSR" -ForegroundColor Cyan
$VZ_CSR    = Join-Path $WORK_DIR "vector-zulu-client.csr"
$VZ_EXTCNF = Join-Path $WORK_DIR "vz_client.cnf"
@"
[req]
default_bits = 4096
prompt = no
default_md = sha256
distinguished_name = dn
req_extensions = req_ext

[dn]
C=ZA
ST=Gauteng
L=Johannesburg
O=KoreNet Rails
OU=Vector Zulu
CN=vector.korenet.cloud
emailAddress=ops@vector.korenet.cloud

[req_ext]
basicConstraints=CA:FALSE
keyUsage=critical,digitalSignature,keyEncipherment
extendedKeyUsage=clientAuth
subjectAltName=@alt_names

[alt_names]
DNS.1=vector.korenet.cloud
DNS.2=*.vector.korenet.cloud
DNS.3=api.korenet.cloud
email.1=ops@vector.korenet.cloud
"@ | Set-Content $VZ_EXTCNF -Encoding ASCII

Invoke-OpenSSL req -new -key $VZ_KEY -config $VZ_EXTCNF -out $VZ_CSR | Out-Null
Write-Host "  [OK] CSR created"

# ── Step 4 · Sign with CA ──────────────────────────────────────────────────────
Write-Host "`n==> Step 4: Sign certificate with KoreNet Issuing CA G1" -ForegroundColor Cyan
$VZ_CRT    = Join-Path $WORK_DIR "vector-zulu-client.crt"
$VZ_SIGEXT = Join-Path $WORK_DIR "vz_sign.ext"
@"
basicConstraints=CA:FALSE
keyUsage=critical,digitalSignature,keyEncipherment
extendedKeyUsage=clientAuth
subjectAltName=DNS:vector.korenet.cloud,DNS:*.vector.korenet.cloud,DNS:api.korenet.cloud,email:ops@vector.korenet.cloud
subjectKeyIdentifier=hash
authorityKeyIdentifier=keyid,issuer
"@ | Set-Content $VZ_SIGEXT -Encoding ASCII

$sigArgs = @("x509", "-req", "-in", $VZ_CSR,
    "-CA", $CA_CRT, "-CAkey", $CA_KEY, "-CAcreateserial",
    "-days", "$DAYS", "-sha256", "-extfile", $VZ_SIGEXT, "-out", $VZ_CRT)
Invoke-OpenSSL @sigArgs | Out-Null
Write-Host "  [OK] Certificate signed ($DAYS days)"

$certFp256 = Invoke-OpenSSL x509 -in $VZ_CRT -noout -fingerprint -sha256
$certFp1   = Invoke-OpenSSL x509 -in $VZ_CRT -noout -fingerprint -sha1
$certDates = Invoke-OpenSSL x509 -in $VZ_CRT -noout -dates
Write-Host "  SHA-256 : $certFp256"
Write-Host "  SHA-1   : $certFp1"
$certDates | ForEach-Object { Write-Host "  $_" }

# ── Step 5 · Build artefacts ──────────────────────────────────────────────────
Write-Host "`n==> Step 5: Build certificate artefacts" -ForegroundColor Cyan

# PEM bundle (cert + key)
$VZ_PEM = Join-Path $WORK_DIR "vector-zulu-client.pem"
Get-Content $VZ_CRT, $VZ_KEY | Set-Content $VZ_PEM

# Fullchain PEM (cert + CA)
$VZ_FULLCHAIN = Join-Path $WORK_DIR "vector-zulu-client.fullchain.pem"
Get-Content $VZ_CRT, $CA_CRT | Set-Content $VZ_FULLCHAIN

# PFX
$VZ_PFX = Join-Path $WORK_DIR "vector-zulu-client.pfx"
$pfxArgs = @("pkcs12", "-export", "-out", $VZ_PFX, "-inkey", $VZ_KEY,
             "-in", $VZ_CRT, "-certfile", $CA_CRT, "-passout", "pass:${PfxPassword}")
if ($pfxLegacyFlag) { $pfxArgs += $pfxLegacyFlag }
Invoke-OpenSSL @pfxArgs | Out-Null
Write-Host "  [OK] PFX created (passphrase protected)"

# ── Step 6 · Copy artefacts to output dir ────────────────────────────────────
Write-Host "`n==> Step 6: Copy artefacts to $OUT_DIR" -ForegroundColor Cyan
$artefacts = @{
    "vector-zulu-client.key"           = $VZ_KEY
    "vector-zulu-client.csr"           = $VZ_CSR
    "vector-zulu-client.crt"           = $VZ_CRT
    "vector-zulu-client.pem"           = $VZ_PEM
    "vector-zulu-client.fullchain.pem" = $VZ_FULLCHAIN
    "vector-zulu-client.pfx"           = $VZ_PFX
}
foreach ($kv in $artefacts.GetEnumerator()) {
    Copy-Item $kv.Value (Join-Path $OUT_DIR $kv.Key) -Force
    Write-Host "  [OK] $($kv.Key)"
}

# ── Step 7 · Store passphrase in Key Vault ────────────────────────────────────
Write-Host "`n==> Step 7: Store PFX passphrase in Key Vault" -ForegroundColor Cyan

az keyvault secret set `
    --vault-name $VAULT_CONFIG `
    --name "portal-${TENANT_ID}-pfx-passphrase" `
    --value $PfxPassword `
    --output none
Write-Host "  [OK] stored portal-${TENANT_ID}-pfx-passphrase in $VAULT_CONFIG" -ForegroundColor Green

# Also store in korenet-kv for nginx/cert-manager use
az keyvault secret set `
    --vault-name $VAULT_CERTS `
    --name "${TENANT_ID}-client-pfx-passphrase" `
    --value $PfxPassword `
    --output none
Write-Host "  [OK] stored ${TENANT_ID}-client-pfx-passphrase in $VAULT_CERTS" -ForegroundColor Green

# ── Step 8 · Write metadata JSON ──────────────────────────────────────────────
Write-Host "`n==> Step 8: Write certificate metadata" -ForegroundColor Cyan
$serialHex = Invoke-OpenSSL x509 -in $VZ_CRT -noout -serial
$serial = ($serialHex -replace 'serial=','').Trim()
$notBefore = Invoke-OpenSSL x509 -in $VZ_CRT -noout -startdate
$notAfter  = Invoke-OpenSSL x509 -in $VZ_CRT -noout -enddate

$meta = [ordered]@{
    tenant             = "vector-zulu"
    commonName         = "vector.korenet.cloud"
    subject            = "C=ZA, ST=Gauteng, L=Johannesburg, O=KoreNet Rails, OU=Vector Zulu, CN=vector.korenet.cloud"
    emailAddress       = "ops@vector.korenet.cloud"
    organization       = "KoreNet Rails"
    organizationalUnit = "Vector Zulu"
    country            = "ZA"
    state              = "Gauteng"
    locality           = "Johannesburg"
    issuedBy           = "KoreNet Issuing CA G1 ($caName)"
    validityDays       = $DAYS
    notBefore          = ($notBefore -replace 'notBefore=','').Trim()
    notAfter           = ($notAfter  -replace 'notAfter=','').Trim()
    serialNumber       = $serial
    sha256Fingerprint  = ($certFp256 -replace 'SHA256 Fingerprint=','').Trim()
    sha1Fingerprint    = ($certFp1   -replace 'SHA1 Fingerprint=','').Trim()
    keyAlgorithm       = "RSA"
    keySize            = 4096
    signatureAlgorithm = "SHA256withRSA"
    keyUsage           = @("digitalSignature","keyEncipherment")
    extendedKeyUsage   = @("clientAuth")
    subjectAltNames    = @("DNS:vector.korenet.cloud","DNS:*.vector.korenet.cloud","email:ops@vector.korenet.cloud")
    pfxPassword        = "stored-in-azure-keyvault:${VAULT_CONFIG}/portal-${TENANT_ID}-pfx-passphrase"
    generatedAt        = (Get-Date -Format "yyyy-MM-ddTHH:mm:ssZ")
    generatedBy        = "issue_vector_zulu_mtls_cert.ps1"
    files              = @{
        key           = "certificates/vector-zulu-client.key"
        csr           = "certificates/vector-zulu-client.csr"
        crt           = "certificates/vector-zulu-client.crt"
        pem           = "certificates/vector-zulu-client.pem"
        fullchain     = "certificates/vector-zulu-client.fullchain.pem"
        pfx           = "certificates/vector-zulu-client.pfx"
        caCert        = "certificates/korenet-issuing-ca.crt"
    }
    vaultStorage       = @{
        pfxPassphrase       = "${VAULT_CONFIG}/portal-${TENANT_ID}-pfx-passphrase"
        pfxPassphraseCerts  = "${VAULT_CERTS}/${TENANT_ID}-client-pfx-passphrase"
    }
}
$metaPath = Join-Path $OUT_DIR "vector-zulu-client-mtls-metadata.json"
$meta | ConvertTo-Json -Depth 5 | Set-Content $metaPath -Encoding UTF8
Write-Host "  [OK] metadata: $metaPath"

# ── Clean up temp dir ──────────────────────────────────────────────────────────
Remove-Item $WORK_DIR -Recurse -Force -ErrorAction SilentlyContinue

# ── Summary ────────────────────────────────────────────────────────────────────
Write-Host @"

================================================================================
  VECTOR ZULU — mTLS CERTIFICATE ISSUED  (May 1, 2026)
================================================================================
  Subject  : CN=vector.korenet.cloud, O=KoreNet Rails, OU=Vector Zulu
  Signed by: KoreNet Issuing CA G1 ($caName)
  Validity : $DAYS days  ($notBefore → $notAfter)
  SHA-256  : $certFp256
  SHA-1    : $certFp1

  Files written to: $OUT_DIR
    vector-zulu-client.key           (private key — KEEP SECURE)
    vector-zulu-client.csr           (certificate signing request)
    vector-zulu-client.crt           (X.509 certificate)
    vector-zulu-client.pem           (cert + key bundle)
    vector-zulu-client.fullchain.pem (cert + CA chain)
    vector-zulu-client.pfx           (PKCS#12 — passphrase: $PfxPassword)
    korenet-issuing-ca.crt           (KoreNet Issuing CA G1 — public)
    vector-zulu-client-mtls-metadata.json

  Key Vault secrets stored:
    $VAULT_CONFIG / portal-vector-zulu-pfx-passphrase
    $VAULT_CERTS  / vector-zulu-client-pfx-passphrase

  Usage:
    curl --cert certificates/vector-zulu-client.pem \
         --cacert certificates/korenet-issuing-ca.crt \
         https://vector.korenet.cloud/api/v1/health

    curl --cert-type P12 --cert "certificates/vector-zulu-client.pfx:$PfxPassword" \
         https://vector.korenet.cloud/api/v1/health
================================================================================
"@ -ForegroundColor White
