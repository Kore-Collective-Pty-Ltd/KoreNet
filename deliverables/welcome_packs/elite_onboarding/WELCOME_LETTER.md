# KoreNet Omega Ultra - Welcome Letter

---

**KORE COLLECTIVE PTY LTD**
Registration No: 2020/118214/07
KoreNet Omega Ultra Sovereign Edition v77777.7.7

---

Date: 2026-02-10

Dear Elite,

**SUBJECT: WELCOME TO KORENET - EXTERNAL DEVELOPMENT & INTEGRATION ACCESS**

On behalf of Kore Collective Pty Ltd (Registration No: 2020/118214/07) and the KoreNet Omega Ultra Sovereign platform, we are pleased to welcome you as an authorised external development and integration partner.

Your account has been provisioned with the following details:

## Account Summary

| Field | Value |
|---|---|
| **Username** | elite@korenet.vip |
| **User Type** | VIP - External Development & Integration |
| **Subdomain** | https://elite.korenet.cloud |
| **API Endpoint** | https://elite.korenet.cloud/api |
| **Vault Custodian** | HSBC UK Bank plc |
| **Vault Name** | Elite |
| **Vault Balance** | USD 100,000,000,000.00 |
| **Vault Status** | ACTIVE / SPENDABLE |
| **SWIFT/BIC** | MIDLGB2L |
| **Jurisdiction** | United Kingdom (FCA/PRA regulated) |

## Security Credentials Enclosed

1. **mTLS Client Certificate** (`elite-mtls-client.pfx`, password provided separately)
   - Used for mutual TLS authentication on all API calls
   - Valid for 5 years
   - Subject: `CN=elite.korenet.cloud`
   - SAN: `elite.korenet.cloud`, `*.elite.korenet.cloud`, `elite@korenet.vip`

2. **JWT Bearer Token** (`elite-jwt-token.txt`)
   - 1-year token for API authentication (expires 2027-02-13)
   - Permissions: read, write, vault_access, transfer, external_dev, rail_integration, card_management, hsbc_uk_vault

3. **API Key** (stored in Azure Key Vault as `ELITE-API-KEY`)
   - Required via `X-API-Key` header for subdomain access

## Payment Rails Available

Your vault is configured with access to the following payment rails:

- **SWIFT** (Priority 1) - International wire transfers
- **CHAPS** (Priority 2) - UK same-day high-value payments
- **BACS** (Priority 3) - UK batch payments (up to GBP 250,000)
- **FPS** (Priority 4) - UK Faster Payments (up to GBP 1,000,000)
- **SEPA** (Priority 5) - European payments

## Compliance

Your account is subject to compliance with:
- FCA (Financial Conduct Authority) regulations
- PRA (Prudential Regulation Authority) standards
- Basel III capital requirements
- FATF anti-money laundering standards
- GDPR data protection regulations
- UK AML (Anti-Money Laundering) legislation

## Support

For technical integration support:
- API Documentation: https://api.korenet.cloud/swagger
- Technical Support: ops@korenet.cloud
- Treasury Operations: treasuryops@korenet.cloud

Please refer to the enclosed **KoreNet Integration Handbook** for detailed instructions on setting up cards, configuring payment rails, and managing your vault.

Yours sincerely,

**BW Maiden**
Governor, Kore Society Sovereign DAO Cooperative

**Kore Collective Pty Ltd**
Registration No: 2020/118214/07

---

*This is a system-generated document. Digital signatures apply.*
*Digitally signed by: BW Maiden, Governor, Kore Society Sovereign DAO Cooperative, General Benjii*
*KoreNet Omega Ultra Sovereign Edition v77777.7.7*
