# Vector Zulu � KoreNet Onboarding Handoff

**Tenant:** `vector-zulu`  
**Portal:** [https://vector.korenet.cloud](https://vector.korenet.cloud)  
**Classification:** SOVEREIGN � INSTITUTIONAL GRADE � LICK-SIGNED � FAIL-CLOSED  
**Prepared:** 24 May 2026

---

## Status (verified live)

| Endpoint | URL | Status |
|---|---|---|
| Vector Zulu Rails | `https://vector.korenet.cloud` | **Live** � portal + `/api/v1/health` ? 200 |
| OAuth / Auth | `https://auth.korenet.cloud` | **Live** � `/health`, `/oauth2/token`, JWKS reachable |
| KoreNet API | `https://api.korenet.cloud` | **Live** � mTLS required (400 without client cert is expected) |
| KoreVault API | `https://vault.korenet.cloud/v1` | Backend scaling � vault ops may return 503 until pods are up |

TLS: all hosts use the fleet wildcard certificate (`*.korenet.cloud`).

---

## What you are receiving

Deliver **`deliverables/vector-zulu/vector.zip`** via your secure channel (not email/Git).

The archive contains:

| Item | Purpose |
|---|---|
| `CREDENTIALS.txt` | Full credential reference (hydrated at build time) |
| `CREDENTIALS.env` | Shell exports � `source CREDENTIALS.env` before running tools |
| `certificates/` | mTLS client cert, key, PFX, CA chain |
| `tools/vz_mtls_client.py` | Production CLI (health, OAuth, vault, LICK signing) |
| `docs/integration-guide.md` | Step-by-step integration (Python, C#, curl) |
| `docs/api-reference.md` | API surface reference |
| `RUNBOOK.md` | Operational procedures |
| `VECTOR_ZULU_CREDENTIALS_AND_INSTRUCTIONS.md` | Master credential + LICK signing guide |
| `config/bank-config.yaml` | Tenant vault portfolio configuration |

**Do not commit** `CREDENTIALS.env`, `CREDENTIALS.txt`, private keys, or PFX to version control.

---

## Quick start (Vector engineering)

```bash
unzip vector.zip && cd vector-zulu   # or extract in place
source CREDENTIALS.env

# 1. Rails health (no auth required on health probe)
curl "$VECTOR_ZULU_RAILS_URL/api/v1/health"

# 2. Full triple-layer check (mTLS + JWT)
python tools/vz_mtls_client.py health

# 3. OAuth token refresh (client_credentials)
python tools/vz_mtls_client.py oauth --scope "rails:read rails:write vault:admin"
```

### Windows / .NET

```powershell
$env:VECTOR_ZULU_PFX = "certificates/vector-zulu-client.pfx"
$env:VECTOR_ZULU_PFX_PASS = "<from CREDENTIALS.env>"
# Import PFX to CurrentUser\My or use curl --cert-type P12
```

---

## Vault portfolio (provisioned)

| Vault | Asset | Balance |
|---|---|---|
| VZ-USD-VAULT | USD fiat | 50,000,000,000.00 |
| VZ-USDT-VAULT | USDT (ERC-20) | 25,000,000,000.00 |
| VZ-BTC-VAULT | BTC | 5,000.00000000 |

Pairing script (ops-side, already run or available on request):

```bash
python scripts/pair_vector_zulu_vault.py
```

---

## Authentication model

Every mutating API call requires **all three** layers:

1. **mTLS** � present `vector-zulu-client` cert (KoreNet Issuing CA G1). The client leaf is valid for **both** `vector.korenet.cloud` and `api.korenet.cloud` (SANs: `vector.korenet.cloud`, `*.vector.korenet.cloud`, `api.korenet.cloud`), so the same cert works against the tenant rails and the KoreNet API.
2. **OAuth 2.0** � `client_credentials` at `https://auth.korenet.cloud/oauth2/token`
3. **JWT Bearer** � pre-minted tenant JWT or fresh token from OAuth

LICK HMAC-SHA256 signing is required on vault and transfer operations.

---

## Network allowlist

Authorised egress IPs (whitelisted 30 Apr 2026):

- `172.58.51.253`
- `63.245.138.38`

Contact KoreNet ops to add additional IPs before go-live from new sites.

---

## Support contacts

| Channel | Address |
|---|---|
| Onboarding | onboarding@korenet.cloud |
| Technical | dev-support@korenet.cloud |
| Security | security@korenet.cloud |
| Emergency | emergency@korenet.cloud |

---

## Internal ops notes (KoreNet � do not forward)

- Rebuild pack: `pwsh -File welcome-packs/vector-zulu/scripts/build_vector_zulu_pack.ps1`
- Refresh auth bridge after auth pod restart: `pwsh -File k8s/Sync-VectorZuluAuthBridge.ps1`
- Manifest: `k8s/vector-zulu-auth-bridge.yaml`
