# Kore Collective QWAC-class Certificate — Issuance Record

**Issued:** 2026-12-19T19:49:19Z  
**Requested by:** Bryan Maiden (owner instruction, same session)  
**Issued by:** KoreNet Sovereign PKI — `KoreNet mTLS CA G3` (cert-manager ClusterIssuer `korenet-mtls-ca-g3`, CA secret in `cert-manager` namespace)

## Certificate

| Field | Value |
|---|---|
| Key Vault object | `korenet-kv` → `kore-collective-qwac` (PFX, exportable posture per vault policy) |
| Thumbprint (SHA-1) | `42683DE582C7D8753910D42304A990AA8B75F964` |
| Subject | `C=ZA, O=Kore Collective (Pty) Ltd, organizationIdentifier=NTRZA-KORE-ENT-058F062B-0E5A, OU=Sovereign Treasury, CN=korecollective.korenet.cloud` |
| Issuer | `C=ZA, O=Kore Collective (Pty) Ltd, OU=Sovereign PKI, CN=KoreNet mTLS CA G3` |
| Serial | issued via CA serial `ca.srl` (openssl CA path) |
| Validity | 2026-12-19 → 2028-01-20 (397 days) |
| Key | RSA-2048, SHA-256 |
| SAN | `DNS:korecollective.korenet.cloud` |
| keyUsage | critical: digitalSignature, keyEncipherment |
| extendedKeyUsage | serverAuth, clientAuth |
| QcStatements (OID 1.3.6.1.4.1.44947.1.1.4) | qc-compliance (0.4.0.1862.1.1) + qc-type=web (0.4.0.1862.1.6.3) |

## Identity basis

- Legal entity: **Kore Collective Pty Ltd** — KoreID `KORE-ENT-058F062B-0E5A` (KYC VERIFIED, AML CLEAR per beneficiary registry).
- `organizationIdentifier` uses ETSI NTR format `NTRZA-` + KoreID, matching the entity's on-file identifier.

## Honesty note — scope of "QWAC"

This is a **QWAC-class** certificate: it carries the eIDAS QcStatements
extension set (qc-compliance + qc-type=web) and qualified-certificate subject
semantics, but it is signed by the **KoreNet sovereign issuing CA**, not by an
EU-accredited QTSP on the EUTL trusted list. It is valid for internal /
consortium / counterparty-accepted use. A legally *qualified* eIDAS QWAC
requires procurement from a QTSP (the SMBC procurement pack
`docs/bank-onboarding/2026-12-16-smbc-open-banking-certificate-procurement-pack.md`
documents that path for external rails).

## Custody

- Private key generated in-memory on ops workstation, signed, packaged to PFX, imported to `korenet-kv`. Local key material **destroyed after import** — vault is the sole system of record.
- Chain of custody: leaf key → CSR → CA signature → PFX → `az keyvault certificate import`.
- Public chain remains at `~/.tmp-qwac/` (ca.crt, leaf.crt, csr/ext configs) for re-verification.

## Verification

```
openssl x509 -in leaf.crt -noout -subject -issuer -dates -ext keyUsage -ext extendedKeyUsage
az keyvault certificate show --vault-name korenet-kv -n kore-collective-qwac
```
