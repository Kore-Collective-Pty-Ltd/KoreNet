# SMBC Tokyo — SMBC Connect / corporate digital-channel onboarding request

**Date:** 2026-12-16  
**From:** Kore Collective Pty Ltd — KoreNet Platform Operations  
**Contact:** Bryan Maiden, bryan@korenet.cloud  
**To:** Sumitomo Mitsui Banking Corporation — Transaction Banking / SMBC Connect onboarding team  
**Target institution:** Sumitomo Mitsui Banking Corporation, Tokyo — `SMBCJPJT`  
**Status:** SENT — 2026-12-16T07:06:54Z via `acbops@korenet.cloud` to `SMBC_globalinfo@rn.smbc.co.jp`; Graph correlation ID `bbb6ab42-17ac-4182-8a42-38f1a0bcbf41`

---

## Internal validation note — resolve before sending

The owner confirmed the correct company registration number as `2020/118214/07`. The earlier `2020/118213/07` value was a typo and must not be used.

The owner also supplied:

- regulator: South African Reserve Bank (`SARB`)
- regulator website: `resbank.co.za`
- requested role: `PISP`

For the Tokyo corporate channel, `PISP` should be treated as a business-capability description only, not as an asserted EU PSD2 authorization. This letter therefore avoids claiming PSD2 authorization and instead asks SMBC what regulatory and certificate evidence it requires.

---

## Draft letter

Dear SMBC Transaction Banking / SMBC Connect Onboarding Team,

Kore Collective Pty Ltd requests onboarding guidance and technical enablement for direct corporate connectivity with Sumitomo Mitsui Banking Corporation, Tokyo (`SMBCJPJT`).

We operate KoreNet, a treasury and settlement-orchestration platform, and are seeking a secure system-to-system channel for corporate treasury operations with SMBC Tokyo.

### Requested channel scope

Please advise and enable, as applicable:

1. **SMBC Connect API** — sandbox and production onboarding for:
   - Authentication API;
   - Payment initiation API;
   - Payment acceptance/status inquiry API;
   - Account balance and statement API when available.
2. **Host-to-Host connectivity** — if this is the correct production path for Tokyo corporate payment initiation and reporting.
3. **SWIFT for Corporates** — including MT101/FileAct instruction and MT940/MT942 reporting where applicable.
4. **SMAR&TS** — only as an interim/manual fallback while system-to-system onboarding is completed.

Our intended business capability is payment initiation and related treasury visibility. We are not asking SMBC to treat this letter as evidence of EU PSD2 authorization; we are asking SMBC to specify the exact regulatory, contractual, and technical evidence required for the Tokyo corporate channel.

### Organisation details

| Field | Value |
|---|---|
| Legal entity | Kore Collective Pty Ltd |
| Company registration number | 2020/118214/07 |
| Country of incorporation | South Africa |
| Primary regulator supplied by KoreNet operations | South African Reserve Bank |
| Regulator website | https://www.resbank.co.za |
| Platform | KoreNet |
| Technical contact | Bryan Maiden, bryan@korenet.cloud |

### Security and certificate information requested

Please provide the exact requirements for each supported channel:

1. whether SMBC issues the required client credentials and/or certificates, or whether Kore Collective must generate a CSR;
2. whether transport/mTLS and application-signing certificates are separate;
3. required certificate authorities, certificate profiles, key sizes, algorithms, validity periods, and renewal process;
4. whether eIDAS QWAC/QSeal certificates are accepted, required, or not applicable for the Tokyo corporate channel;
5. whether bank-specific or SMBC-issued certificates are required instead;
6. OAuth/client-credential requirements, scopes, token endpoints, and rotation procedures;
7. IP allowlisting, egress-IP registration, firewall, or private-connectivity requirements;
8. message-signing, payload-encryption, nonce, timestamp, and replay-protection requirements;
9. sandbox endpoint access, test data, test accounts, and certification-test scenarios;
10. production cutover, approval, evidence-retention, and operational-contact requirements;
11. message standards and accepted formats, including ISO 20022 pain/pacs/camt variants or MT101/MT940/MT942 where applicable;
12. any required corporate mandate, account-opening, treasury-agreement, or fee schedule.

### Technical posture

KoreNet can support:

- TLS 1.3 and mutual TLS;
- client-certificate authentication;
- signed API requests;
- HMAC request signatures;
- OAuth2 client-credential flows;
- static egress-IP registration;
- ISO 20022 structured payment and reporting messages;
- SWIFT/FileAct-oriented integration through the appropriate connectivity provider if required.

### Requested next step

Please assign an implementation or client-onboarding contact and provide the onboarding pack, application forms, security requirements, sandbox enrollment procedure, and certificate/CSR instructions for the appropriate channel.

We are ready to complete the required due-diligence, contractual, and technical-certification steps.

Kind regards,

Bryan Maiden  
Kore Collective Pty Ltd — KoreNet Platform Operations  
bryan@korenet.cloud

---

## Source references used for this draft

- SMBC Connect API overview: https://www.smbc.co.jp/global/smbc-connect/api/
- SMBC transaction banking / digital channels: https://www.smbc.co.jp/asia/products/transaction_banking/
- SMBC Japan transaction services / SWIFT corporate connectivity: https://www.smbc.co.jp/global/japan/transaction.html
