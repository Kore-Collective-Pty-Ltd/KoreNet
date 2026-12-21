# KoreNet Rails — Commercial International Bank (Cib) Kenya Limited Welcome Pack

**Commercial International Bank (Cib) Kenya Limited** · KoreNet Sovereign Rails Tenant
_Issued by Kore Collective (Pty) Ltd · Registration: 2020/118214/07_
Portal: https://korenet.cloud · Issued: May 27, 2026 · Expires: May 27, 2027
Classification: **SOVEREIGN · INSTITUTIONAL GRADE · LICK-SIGNED · FAIL-CLOSED**
Monitored by Sentinel Tier-B · 2-Signatory Quorum

---

## 1. Tenant identity

| Field | Value |
|---|---|
| Tenant ID | `commercial-international-bank-cib-kenya` |
| Display name | Commercial International Bank (Cib) Kenya Limited |
| Type | Commercial Bank |
| Rails subdomain | **commercial-international-bank-cib-kenya.korenet.cloud** |
| Portal | https://korenet.cloud |
| Rails URL | https://commercial-international-bank-cib-kenya.korenet.cloud |
| API URL | https://api.korenet.cloud |
| OAuth URL | https://auth.korenet.cloud |
| SWIFT | MYBKKENA |
| Branch | 000120 |
| Jurisdiction | CBK |
| Regulatory tier | TIER_1_INSTITUTIONAL |
| Weekly limit | 500000000.00 |
| Settlement currency | KES |

## 2. What is in this pack

- `WELCOME_LETTER.pdf` — KoreNation-branded welcome letter, 2-signatory seal.
- `README.md` · `INSTRUCTIONS.md` · `QUICK_START.md` — integration guides.
- `CREDENTIALS.txt` — env-var-friendly summary of every credential.
- `client_config.yaml` — machine-readable tenant config.
- `certificates/` — KoreNet Issuing CA G1 + 4096-bit RSA client cert
  (`commercial-international-bank-cib-kenya-client.crt`, `.key`, `.pem`, `.pfx`, `.fullchain.pem`).
- `openapi_docs/` — Core KoreNet specs + tenant rails spec.

## 3. Sign in

The portal at <https://korenet.cloud> accepts the `client_id` and
`client_secret` from this pack to drop you into the tenant dashboard:

```
client_id     = <from CREDENTIALS.txt>
client_secret = <from CREDENTIALS.txt>
```

If you have an invitation link from your KoreNet operator instead, open
<https://commercial-international-bank-cib-kenya.korenet.cloud/intake> and paste the single-use token. That
URL also lets you upload your tenant-side credentials (mTLS public cert,
HMAC seed, callback IPs, signing-quorum keys) into the LICK-signed,
Fernet-encrypted intake vault.

## 4. Sentinel & quorum

- Sentinel Tier-B continuous monitoring on every rail call.
- 2-signatory quorum required for state-changing operations
  (`vault:write`, `transfers:bulk`, rotations).
- Audit trail is LICK-signed (HMAC-SHA256) and append-only.

## 5. Compliance & escalation

Operational contact: `rails-onboarding@korenet.cloud` · +27 (0)10 590 7717
Compliance contact: `compliance@korenet.cloud`
Sovereign escalation: General Benjii · Admiral Togo · Captain Benton
