# SMBC Open Banking Certificate Procurement Pack

**Date:** 2026-12-16  
**Prepared for:** KoreNet / Kore Collective Pty Ltd  
**Scope:** real SMBC XS2A/open-banking access certificates — not KoreNet-internal test certificates

---

## Executive position

KoreNet cannot truthfully order SMBC-accepted PSD2 certificates today because the controlling prerequisite is regulatory, not technical:

1. SMBC requires accepted real open-banking/eIDAS certificates even in sandbox.
2. PSD2 certificates must carry PSD2 roles, the National Competent Authority (NCA), and the PSP authorisation/registration identifier.
3. No EU/UK PSD2 authorisation number, NCA registration, Open Banking Directory enrolment, or EU/UK regulated KoreNet legal entity was found in the repository evidence reviewed.
4. The FIC accountable-institution application for Kore Collective Pty Ltd is recorded as `PREPARED_NOT_SUBMITTED`, with no authority reference or registration number. FIC is not a PSD2 NCA in any event.
5. No DigiCert CertCentral, GlobalSign, or other QTSP procurement credentials were found in `koreconfigsa`.

Therefore the next step is not certificate generation. The next step is selecting the regulatory access route.

---

## SMBC target certificate matrix

SMBC's EMEA developer portal separates institutions and endpoints. The correct certificate route depends on the account-holding institution.

| SMBC institution | API framework | Certificate route |
|---|---|---|
| SMBC Bank International plc, London | UK Open Banking / XS2A | UK Open Banking certificates — normally OBWAC transport + OBSeal signing through Open Banking Directory onboarding, subject to SMBC acceptance |
| SMBC Bank EU AG, Frankfurt | Berlin Group NextGenPSD2 XS2A | eIDAS PSD2 QWAC transport + PSD2 QSeal signing |
| SMBC Bank EU AG, Paris Branch | Berlin Group NextGenPSD2 XS2A | eIDAS PSD2 QWAC transport + PSD2 QSeal signing |
| SMBC Düsseldorf Branch | Berlin Group NextGenPSD2 XS2A | eIDAS PSD2 QWAC transport + PSD2 QSeal signing |
| SMBC Brussels Branch | Berlin Group NextGenPSD2 XS2A | eIDAS PSD2 QWAC transport + PSD2 QSeal signing |
| SMBC Tokyo / `SMBCJPJT` | SMBC Connect / corporate H2H / SWIFT channels | Not the EMEA XS2A portal. QWAC/QSeal procurement does not by itself establish this channel. SMBC corporate onboarding is required. |

Important: the repository's SMBC profile is `SMBCJPJT` — Sumitomo Mitsui Banking Corporation, Tokyo. The SMBC EMEA XS2A endpoints are separate legal entities/branches and do not automatically provide access to Tokyo corporate accounts.

---

## Current KoreNet evidence position

| Item | Evidence found | Procurement effect |
|---|---|---|
| Legal entity | `Kore Collective Pty Ltd` / `KORE COLLECTIVE (PTY) LTD` | Usable as a starting legal name, subject to QTSP validation |
| South African registration number | `2020/118214/07` | Useful for organization validation, but not a PSD2 authorisation identifier |
| LEI | Not found | Likely required/useful for financial-sector validation; must be supplied or obtained |
| EU/UK regulated entity | Not found | Blocking for direct PSD2/UK open-banking access unless another entity exists outside the repo |
| PSD2 role evidence | Not found | Blocking for PSD2-profile QWAC/QSeal |
| PSD2 authorisation number / NCA | Not found | Blocking for PSD2-profile QWAC/QSeal |
| FCA/Open Banking Directory enrolment | Not found | Blocking for London OBWAC/OBSeal route |
| FIC registration | `PREPARED_NOT_SUBMITTED`; `authorityReference: null`; `registrationNumber: null` | Does not satisfy EU/UK open-banking regulatory evidence |
| Existing internal SMBC certs | Present in AKS and valid internally | Not accepted as real SMBC/eIDAS/UK open-banking credentials |
| TrueLayer credentials | Present as Key Vault secret names only | Possible regulated-provider route; does not create KoreNet-owned QWAC/QSeal |
| QTSP account credentials | Not found in `koreconfigsa` | No automated DigiCert/GlobalSign order can currently be submitted |

---

## Required certificate types

### Transport certificate

- EU route: **PSD2 QWAC** (`QCP-w-PSD2` profile), used for mTLS transport.
- UK route: **OBWAC** or another certificate accepted under the UK Open Banking framework.
- Must include the correct organisation identity and PSD2/open-banking roles or participant identity as applicable.
- For PSD2, ETSI TS 119 495 requires the organisation identifier / authorisation identifier and PSD2 roles verified against the NCA.

### Signing certificate

- EU route: **PSD2 QSeal** / QSealC for application-layer sealing/signing where required.
- UK route: **OBSeal** or accepted UK framework signing certificate.
- For a fully qualified eIDAS electronic seal, the private key normally must be protected in a Qualified Signature/Seal Creation Device (QSCD). DigiCert's documented provisioning model generates the key on a hardware token and ships it. Do not assume Azure Key Vault can substitute for a QSCD for the qualified seal unless the QTSP explicitly confirms that model.

---

## Regulatory route decision required

Choose one route before procurement:

### Route A — regulated-provider access (fastest credible path)

Use a regulated open-banking provider such as TrueLayer, subject to provider coverage for the target SMBC institution.

Advantages:
- avoids KoreNet needing its own PSD2 authorisation before access;
- leverages provider's regulated status and certificate estate;
- existing TrueLayer credential entries already exist in Key Vault.

Limitations:
- KoreNet does not own the underlying TPP certificates;
- coverage for the specific SMBC entity and product must be confirmed;
- payment execution remains separately gated and authorised.

### Route B — KoreNet becomes directly authorised/registered

Required before direct PSD2 QWAC/QSeal or UK Open Banking procurement:

1. Identify the exact legal entity that will operate as AISP/PISP.
2. Establish or use an EU/UK legal presence as required by the chosen regulator.
3. Obtain AISP/PISP authorisation or registration, or become properly appointed through a permitted agency model.
4. Obtain the NCA/public-register authorisation or registration identifier.
5. Enrol in the Open Banking Directory for the UK route, or select an EU QTSP for the eIDAS route.
6. Only then procure PSD2/OB certificates.

### Route C — SMBC Tokyo corporate channel

If the real target is `SMBCJPJT`, request SMBC Connect / Host-to-Host / SWIFT corporate onboarding instead of relying on the EMEA XS2A portal. Required inputs will come from SMBC corporate onboarding, not from a generic QWAC purchase.

---

## Procurement evidence checklist once Route B is confirmed

Before ordering, collect:

- exact legal entity name as shown in the official registry;
- jurisdiction of incorporation;
- company registration number;
- LEI, if available;
- registered address and operating address;
- authorised representative name and authority evidence;
- domain control evidence for the exact DNS names to be placed in the certificate;
- NCA name and country;
- NCA authorisation/registration number;
- exact PSD2 roles: `PSP_AI`, `PSP_PI`, `PSP_AS`, and/or `PSP_IC`;
- public regulator register URL or extract;
- for UK: Open Banking Directory organisation/participant ID and software statement details;
- target SMBC institution and endpoint environment;
- certificate validity and renewal ownership;
- hardware-token recipient and secure delivery address for QSeal/QSCD.

---

## Key and CSR handling plan

No private key should be generated or stored in the repository.

Once the regulatory route and QTSP profile are confirmed:

1. **QWAC transport key**
   - prefer Azure Key Vault Managed HSM or another QTSP-accepted controlled key store;
   - generate a CSR only after the QTSP confirms the exact subject/organizationIdentifier/role encoding;
   - never export or print the private key;
   - merge the issued certificate back into Key Vault;
   - deploy using workload identity / CSI projection.

2. **QSeal signing key**
   - follow the QTSP's qualified-seal provisioning process;
   - expect QSCD hardware-token issuance for a fully qualified seal;
   - record token custody, PIN/PUK handling, backup, revocation, and destruction procedure.

3. **Certificate inventory**
   - store only public certificates and metadata in operational documentation;
   - secret values remain in Key Vault or QSCD custody;
   - maintain expiry, renewal, revocation, and ownership metadata.

---

## Proposed QTSP procurement order once prerequisites exist

For EU PSD2 access:

1. Create/verify a European DigiCert CertCentral account or another EU Trusted List QTSP account.
2. Complete organization validation for the exact regulated legal entity.
3. Register the authorised representative/verified contact.
4. Submit NCA, authorisation number, and PSD2 role evidence.
5. Order **EU Qualified Website Authentication PSD2 Certificate** for transport.
6. Order **EU Qualified eSeal PSD2 Certificate** for application sealing/signing.
7. Complete domain-control validation.
8. Install/test against the SMBC sandbox endpoint for the exact institution.
9. Only after sandbox acceptance, repeat/enable for production as required.

---

## Immediate owner inputs needed

1. Is the target **SMBC Tokyo `SMBCJPJT`**, or one of the EMEA SMBC entities?
2. Which exact legal entity should appear on the certificate?
3. Does that entity already have EU/UK AISP/PISP authorisation, registration, passporting, or agency status?
4. If yes: provide NCA, authorisation/registration number, regulator-register link, and permitted roles.
5. If no: choose between the TrueLayer/regulated-provider route and formal authorisation before any direct certificate order.

---

## Sources

- SMBC Developer Portal — Security and Access: https://developer.smbcdigital.com/docs/security-and-access
- SMBC Developer Portal — Technical Reference: https://developer.smbcdigital.com/docs/technical-reference
- SMBC Payments Service Description: https://developer.smbcdigital.com/api-catalogue/smbc-xs2a-api-payments-service/payments-service-description
- DigiCert EU eIDAS products: https://docs.digicert.com/en/certcentral/order-and-manage-certificates/request-eu--eidas--products.html
- DigiCert PSD2 QWAC ordering requirements: https://docs.digicert.com/en/certcentral/order-and-manage-certificates/request-eu--eidas--products/order-your-eu-qualified-website-authentication-certificate-psd2.html
- ETSI TS 119 495 PSD2 certificate profile: https://www.etsi.org/deliver/etsi_TS/119400_119499/119495/01.04.01_60/ts_119495v010401p.pdf
- UK Open Banking TPP preconditions: https://docs.openbanking.org.uk/reference/obl-pre-conditions

---

## Owner-input addendum — 2026-12-16

The owner supplied the following target details:

- target: **SMBC Tokyo / `SMBCJPJT`**
- legal entity: **Kore Collective Pty Ltd**
- regulator: **South African Reserve Bank (`SARB`)**
- confirmed registration number: **`2020/118214/07`**
- requested role: **PISP**
- regulator website: **resbank.co.za**

Assessment:

1. This selects **Route C — SMBC Tokyo corporate channel**, not the EMEA XS2A certificate route.
2. SARB is not an EU PSD2 NCA, and the supplied South African company-style registration number is not evidence of PSD2 authorization.
3. The owner subsequently confirmed **`2020/118214/07`** as the correct registration number; the earlier `2020/118213/07` value was a typo.
4. The term `PISP` is not asserted as a regulatory authorization in the Tokyo channel. It is treated only as the requested payment-initiation business capability.
5. Direct eIDAS PSD2 QWAC/QSeal procurement remains unnecessary and insufficient for Tokyo unless SMBC explicitly says it accepts or requires that evidence. The immediate action is the SMBC Connect/corporate onboarding request in `docs/correspondence/2026-12-16-smbc-connect-tokyo-onboarding-request.md`.
