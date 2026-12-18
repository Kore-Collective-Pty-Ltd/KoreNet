# 07 — CitiConnect API setup

CitiConnect is the programmatic interface used by the KoreNet connector at
`korenet_infrastructure/banking_rails/citibank_connector.py`. Onboarding it
is a separate Citi workflow from CitiDirect BE.

## Required artefacts (per `Section E` of the parent checklist)

- Confirmation of Citi Developer Hub organization registration
  (https://developer.citi.com/).
- List of API products subscribed:
  - Payment Initiation (PACS.008 / Payment Initiation v3).
  - Account Statements / Balances.
  - Payment Status (PACS.002 / pain.002).
- Production CSR (public-key portion only) for mTLS, generated from an
  HSM-backed key in Azure Key Vault Managed HSM. The private key stays
  in the HSM; only the CSR is submitted to Citi.
- Egress IP allow-list — the NAT-gateway / outbound public IP attached
  to the AKS cluster (`akskoreneet`).
- Webhook / callback URL for asynchronous status (pacs.002), pointing
  to a Kore Collective-controlled, TLS-terminated endpoint.

## Where credentials will live (target state)

Per `Section E` of the parent checklist. Application secrets in
`koreconfigsa`:

| Citi artefact | Key Vault secret | K8s secret | Env var |
| --- | --- | --- | --- |
| OAuth2 client_id | `CITIBANK-CLIENT-ID` | `korenet-secrets` | `CITIBANK_CLIENT_ID` |
| OAuth2 client_secret | `CITIBANK-CLIENT-SECRET` | `korenet-secrets` | `CITIBANK_CLIENT_SECRET` |
| `x-api-key` | `CITIBANK-API-KEY` | `korenet-secrets` | `CITIBANK_API_KEY` |
| Operator approval HMAC | `CITIBANK-OPERATOR-APPROVAL-SECRET` | `korenet-secrets` | `CITIBANK_OPERATOR_APPROVAL_SECRET` |
| API base URL | `CITIBANK-API-BASE-URL` | `korenet-secrets` | `CITIBANK_API_BASE_URL` |
| OAuth token URL | `CITIBANK-AUTH-URL` | `korenet-secrets` | `CITIBANK_AUTH_URL` |
| Account number | `CITIBANK-ACCOUNT-NUMBER` | `korenet-secrets` | `CITIBANK_ACCOUNT_NUMBER` |
| ABA routing | `CITIBANK-ROUTING-NUMBER` | `korenet-secrets` | `CITIBANK_ROUTING_NUMBER` |
| SWIFT BIC | `CITIBANK-SWIFT-CODE` | `korenet-secrets` | `CITIBANK_SWIFT_CODE` |
| CHIPS UID | `CITIBANK-CHIPS-UID` | `korenet-secrets` | `CITIBANK_CHIPS_UID` |

Certificate secrets in `korenet-kv`:

| Citi artefact | Key Vault secret | K8s secret | Use |
| --- | --- | --- | --- |
| mTLS client cert (PEM) | `citibank-mtls-cert` | `korenet-mtls` | mounted as file |
| mTLS client key (PEM, HSM) | `citibank-mtls-key` | `korenet-mtls` | non-exportable |
| XML-DSig signing cert | `citibank-xmldsig-cert` | `korenet-signing` | envelope signing |

UAT uses parallel `CITIBANK-UAT-*` / `citibank-uat-*` names in a
non-production Key Vault. Production and UAT must never share storage.

## Owner

Kore Collective — Engineering (KoreNet platform) + Treasury.

## Do not commit

- Any `client_id` / `client_secret` / `x-api-key` value, even sandbox.
- The mTLS private key.
- The XML-DSig signing private key.
- The PGP private key.
- A `.env` file with any of the above filled in.

## May commit

- The production CSR — public portion only. **Use the `.csr` extension.**
  The `.gitignore` in this subtree blocks `*.pem` on purpose, because PEM
  is just an encoding and a misnamed file can wrap a private key
  (`-----BEGIN PRIVATE KEY-----`). Save CSRs as e.g.
  `Production_CSR.csr`, not `Production_CSR.pem`.
- The egress IP allow-list as a plain text file.
- The webhook URL list as a plain text file.
- A `CitiConnect_Test_Plan.md` describing which sandbox API calls will
  be exercised and the expected pacs.008 → pacs.002 round-trip.
