# Welcome Packs — README

This folder contains per-client "welcome packs" used for onboarding external clients and testers. Each pack bundles the artifacts needed to request, test, and (once signed) install production client certificates.

## Directory layout (what you'll see)

- `welcome_<client>_full.zip` — full archive for the client (includes CSR, private key/test cert/PFX, and INSTRUCTIONS.txt).
- `<client>_prod/` — working folder with generated artifacts for the client:
  - `<client>.key.pem`  — private key (PEM). Keep this secret; move to HSM/Key Vault after CA signing.
  - `<client>.csr.pem`  — CSR file to submit to your CA for signing.
  - `<client>.cert.pem` — test cert marker (created by fallback); placeholder for CA-signed cert once returned.
  - `<client>-client-cert-K0re.pfx` — test PKCS#12 bundle (password: `K0re`) exported for immediate testing.
  - `INSTRUCTIONS.txt` — per-client next steps.

Some existing combined zips may also be present (e.g. `welcome_pack_gustavo_chase_fidelity_full.zip`).

## Purpose

These artifacts were generated to:
1. Produce exportable private keys and CSRs you can send to a trusted CA.
2. Provide a test PFX (password `K0re`) so the client can test TLS mutual authentication locally.
3. Provide clear, repeatable steps to assemble final PKCS#12 bundles once a CA-signed cert is available.

## How to extract and inspect a welcome zip (Windows PowerShell)

Extract the zip:

```powershell
Expand-Archive .\welcome_<client>_full.zip -DestinationPath .\tmp_<client>
```

Check PFX contains a private key and view subject:

```powershell
$cert = New-Object System.Security.Cryptography.X509Certificates.X509Certificate2('path\to\<client>-client-cert-K0re.pfx','K0re',[System.Security.Cryptography.X509Certificates.X509KeyStorageFlags]::Exportable)
$cert.Subject
$cert.HasPrivateKey
```

## Turning CSRs into production PFXs

1. Submit `<client>.csr.pem` to your CA and request a client-auth certificate (EKU: clientAuth).
2. When CA returns `<client>.signed.crt` (or similar), create a PKCS#12 bundle with the private key and the signed cert:

If you have OpenSSL available:

```powershell
openssl pkcs12 -export -inkey <client>.key.pem -in <client>.signed.crt -out <client>-client-cert.pfx -passout pass:K0re
```

Or use the included script (prefers OpenSSL):

```powershell
pwsh -NoProfile -ExecutionPolicy Bypass -File ..\..\scripts\create_pfx_from_ca_signed.ps1 -KeyPath .\<client>.key.pem -CertPath .\<client>.signed.crt -OutPfx .\<client>-client-cert.pfx -Password 'K0re'
```

If you do not have OpenSSL, you can upload the CA-signed certificate here and I'll assemble the final PFX for you (requires explicit consent).

## Security notes (please read)

- The private keys included were created exportable to allow CSR creation and testing. Treat them as secrets.
- Move private keys into an HSM or Key Vault immediately after you obtain the CA-signed cert.
- Do NOT commit private keys or PFX files into source control.
- Current test PFX password: `K0re`. If you produce production PFXs, rotate to a stronger, per-client secret and store in a secure secret store.

## Checksums & QA

If you want, I can generate a `MANIFEST.csv` with SHA-256 checksums for each archive and PFX and include a simple QA report confirming `HasPrivateKey` for each PFX. I can also embed a small README into each zip and re-generate them.

## Next steps (suggested)

- Sign the CSRs with your CA and either:
  - Provide signed certs here so I can assemble final PFXs, or
  - Run the OpenSSL command above in a secure environment and return the final PFXs to be verified.
- If you want, I can also:
  - Produce a `MANIFEST.csv` with checksums and PFX private-key presence verification.
  - Add a short README inside each client folder and re-create the `welcome_<client>_full.zip` files.

If you'd like one of the above, tell me which and I'll do it now.