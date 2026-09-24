<#
Generate production-ready client CSRs and a test self-signed PFX for each client.
- Produces: private key, CSR (to send to CA), self-signed cert (for testing), and a PFX protected with password 'K0re'.
- Prefers OpenSSL if available; falls back to PowerShell's New-SelfSignedCertificate.

Usage:
  pwsh -NoProfile -ExecutionPolicy Bypass -File scripts\generate_client_prod_csrs_and_test_pfx.ps1

Security: the script writes private keys to disk in deliverables; ensure you move them to a secure store after CA signing and do not commit them.
#>
param(
    [string[]]$Clients = @('elite','morrisonbank'),
    [string]$PfxPassword = 'K0re'
)

$ErrorActionPreference = 'Stop'
$repoRoot = Resolve-Path (Join-Path $PSScriptRoot '..')
$deliverRoot = Join-Path $repoRoot 'deliverables\welcome_packs'
if (-not (Test-Path $deliverRoot)) { New-Item -ItemType Directory -Path $deliverRoot | Out-Null }

function Has-OpenSSL {
    return (Get-Command openssl -ErrorAction SilentlyContinue) -ne $null
}

$useOpenSSL = Has-OpenSSL
if ($useOpenSSL) { Write-Host 'OpenSSL found: using OpenSSL to generate keys and CSRs.' } else { Write-Host 'OpenSSL not found: will use PowerShell self-signed fallback (CSR will be created using certreq/inf).' }

foreach ($client in $Clients) {
    $cdir = Join-Path $deliverRoot ("${client}_prod")
    if (-not (Test-Path $cdir)) { New-Item -ItemType Directory -Path $cdir | Out-Null }

    $keyPath = Join-Path $cdir ("${client}.key.pem")
    $csrPath = Join-Path $cdir ("${client}.csr.pem")
    $certPath = Join-Path $cdir ("${client}.cert.pem")
    $pfxPath = Join-Path $cdir ("${client}-client-cert-K0re.pfx")

    if ($useOpenSSL) {
        Write-Host "Generating RSA key for $client..."
        & openssl genpkey -algorithm RSA -pkeyopt rsa_keygen_bits:2048 -out $keyPath

        Write-Host "Generating CSR for $client (CN=$client) ..."
        $subj = "/CN=$client"
        & openssl req -new -key $keyPath -out $csrPath -subj $subj

        Write-Host "Creating test self-signed cert for $client (for immediate testing)..."
        & openssl x509 -req -in $csrPath -signkey $keyPath -days 365 -out $certPath

        Write-Host "Exporting PFX for $client (password provided) ..."
        & openssl pkcs12 -export -inkey $keyPath -in $certPath -out $pfxPath -passout pass:$PfxPassword

    } else {
            # Fallback (Windows): generate a CSR using certreq with an INF so the private key is created in the user store
            Write-Host "OpenSSL not available — creating certreq INF and CSR for $client (private key will be created in CurrentUser\My and marked exportable)."
            $infPath = Join-Path $cdir ("${client}.req.inf")
            $reqDer = Join-Path $cdir ("${client}.req")
            $csrPem = $csrPath

    $inf = @"
[Version]
Signature="`$Windows NT`"

[NewRequest]
Subject = "CN=$client"
KeySpec = 1
KeyLength = 2048
Exportable = TRUE
MachineKeySet = FALSE
ProviderName = "Microsoft RSA SChannel Cryptographic Provider"
ProviderType = 12
RequestType = PKCS10
HashAlgorithm = sha256

[Extensions]
2.5.29.37 = {text}
_continue_ = "1.3.6.1.5.5.7.3.2"
"@

            Set-Content -Path $infPath -Value $inf -Encoding ASCII

            # create CSR (DER)
            & certreq -new $infPath $reqDer | Out-Null
            # encode to PEM for portability
            & certreq -encode $reqDer $csrPem | Out-Null

            Write-Host "CSR created: $csrPem (private key stored in Cert:\CurrentUser\My and marked exportable)"

            # create a temporary self-signed cert for immediate testing and export as PFX
            try {
                $dnsName = "$client.local"
                $testCert = New-SelfSignedCertificate -DnsName $dnsName -CertStoreLocation "Cert:\CurrentUser\My" -TextExtension @('2.5.29.37={text}1.3.6.1.5.5.7.3.2') -KeyExportPolicy Exportable -KeyLength 2048 -NotAfter (Get-Date).AddYears(2)
                $secure = ConvertTo-SecureString -String $PfxPassword -AsPlainText -Force
                Export-PfxCertificate -Cert $testCert -FilePath $pfxPath -Password $secure -Force | Out-Null
                # remove the temporary cert from store
                try { Remove-Item -Path "Cert:\CurrentUser\My\$($testCert.Thumbprint)" -Force -ErrorAction SilentlyContinue } catch {}
                Set-Content -Path $certPath -Value "# Self-signed cert packaged into PFX at $pfxPath" -Encoding UTF8
            } catch {
                Write-Warning ("Failed to create test PFX for {0}: {1}" -f $client, $_)
            }
    }

    Write-Host "Generated artifacts for $client in: $cdir"
    Write-Host " - Private key: $keyPath"
    Write-Host " - CSR: $csrPath"
    Write-Host " - Test cert: $certPath"
    Write-Host " - PFX (password K0re): $pfxPath"

    # Create an instructions file
    $instr = @"
Client: $client

Files in this folder:
- ${client}.key.pem   (private key, keep secret)
- ${client}.csr.pem   (CSR to send to your CA for signing)
- ${client}.cert.pem  (self-signed cert for immediate testing)
- ${client}-client-cert-K0re.pfx  (PKCS#12 for immediate testing; password: K0re)

Next steps to get a production cert:
1. Submit ${client}.csr.pem to your CA (internal or external) and request a client authentication certificate (EKU: clientAuth).
2. When CA returns the signed certificate file (e.g., ${client}.signed.crt), run scripts\create_pfx_from_ca_signed.ps1 -KeyPath "${client}.key.pem" -CertPath "<CA-signed-cert-path>" -OutPfx "${client}-client-cert.pfx" -Password 'K0re'

Security: move private keys into a secure HSM or Key Vault after obtaining the CA-signed certificate. Do NOT commit these files to Git.
"@
    Set-Content -Path (Join-Path $cdir 'INSTRUCTIONS.txt') -Value $instr -Encoding UTF8
}

Write-Host 'All clients processed.' -ForegroundColor Green
