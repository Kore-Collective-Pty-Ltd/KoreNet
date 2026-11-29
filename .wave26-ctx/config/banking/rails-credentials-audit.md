# KoreNet Banking Rails — Credential Wiring Audit

Date: 2026-11-26
Scope: `korenet_infrastructure/banking_rails/` connectors, dispatcher credential
resolution, `deploy/cronjob.yaml` SecretProviderClass (Key Vault `koreconfigsa`),
and `BANK_LEDGER_REGISTRY` / built-in `account_registry.py` accounts.

Secret **names only** — no values were read or recorded.

## How credentials flow

1. `SecretProviderClass bank-ledger-puller-credentials` (vault `koreconfigsa`,
   tenant `c44685be-…`, user-assigned identity `71ab2b92-…`) mounts 78 secrets as
   files named by `objectAlias` = env var name.
2. `ledger_puller._hydrate_secret_files()` loads `/mnt/bank-secrets/*` into env
   (placeholders `REPLACE_ME`/`PENDING`/etc. treated as unset → fail-closed).
3. Connectors read env vars directly; `RailDispatcher._resolve_bank_credentials`
   injects per-bank `{PREFIX}_CLIENT_ID / _CLIENT_SECRET / _AUTH_URL /
   _TOKEN_URL / _API_BASE / _API_BASE_URL / _OAUTH_SCOPE / _CERT_PATH /
   _AGENT_NODE_URL` for BICs in `SA_BANK_ENV_PREFIX`, falling back to
   `SA_BANK_REGISTRY` endpoint defaults.
4. `credential_secret` on registry accounts names a Key Vault secret
   (`bank-<name>-api`) holding the bank API credential bundle. These names are
   **not** mounted by this SPC — they are registry metadata resolved elsewhere
   (or pending provisioning).

## SA open-banking rails (prefix-injected credentials)

| Bank | BIC | Env prefix | CLIENT_ID | CLIENT_SECRET | API_KEY | API_BASE/Auth | Other mapped | credential_secret | Status |
|---|---|---|---|---|---|---|---|---|---|
| Standard Bank | SBZAZAJJ | STANDARD_BANK | ✅ | ✅ | ✅ | ✅ API-BASE-URL | H2H set (5), ACCOUNT-NAME/NUMBER, SWIFT-API-KEY | bank-standard_bank-api | **PARTIAL** — SFTP rail vars (HOST, PORT, USERNAME, PRIVATE_KEY, PASSWORD, HOST_KEY_SHA256, dirs) NOT mapped; CF_ACCESS pair NOT mapped |
| Capitec | CABLZAJJ | CAPITEC | ✅ | ✅ | ✅ | ✅ API-BASE | H2H set (6), BUSINESS pair, SANDBOX set (4) | bank-capitec-api, bank-capitec-business-api | **OK** — TOKEN_URL/AUTH_URL not mapped but `SA_BANK_REGISTRY` auth_url default applies |
| FNB | FIRNZAJJ | FNB | ✅ | ✅ | — | registry defaults | — | bank-fnb-api | **PARTIAL** — API_BASE/AUTH_URL/OAUTH_SCOPE not in SPC; registry defaults cover endpoints (oauth_scope="" intentional) |
| Absa | ABSAZAJJ | ABSA | ✅ | ✅ | ✅ | — | — | bank-absa-api | **PARTIAL** — API_BASE/AUTH_URL unmapped; registry default applies |
| Nedbank | NEDSZAJJ | NEDBANK | ✅ | ✅ | ✅ | — | — | bank-nedbank-api | **PARTIAL** — API_BASE/AUTH_URL unmapped; registry default applies |
| Investec | IVESZAJJ | INVESTEC | ✅ | ✅ | ✅ | — | — | bank-investec-api | **PARTIAL** — API_BASE/AUTH_URL unmapped; registry default applies |
| TymeBank | CBZAZAJJ | TYME_BANK | ✅ | ✅ | — | — | — | bank-tyme_bank-api | **PARTIAL** — API_BASE/AUTH_URL unmapped; registry default applies |
| Bank Zero | ZERMZAJJ | BANK_ZERO | ✅ | ✅ | — | — | — | bank-bank_zero-api | **PARTIAL** — API_BASE/AUTH_URL unmapped; registry default applies |
| Stanlib | SANLZAJJ | STANLIB | ❌ | ❌ | — | — | — | — | **GAP** — prefix registered in `SA_BANK_ENV_PREFIX` but zero STANLIB_* secrets in SPC |

## Registry-only SA banks (no dedicated connector; `bank-*-api` KV secret + SPC client pair where present)

| Bank | BIC | SPC client pair | credential_secret | Notes |
|---|---|---|---|---|
| African Bank | AFRCZAJJ | AFRICAN_BANK_CLIENT_ID/SECRET ✅ | bank-african_bank-api | No connector file — pulled via registry/dispatcher only |
| Bidvest | BIDBZAJJ | BIDVEST_CLIENT_ID/SECRET ✅ | bank-bidvest-api | No connector file |
| Ithala | ITHLZAJJ | ITHALA_CLIENT_ID/SECRET ✅ | bank-ithala-api | No connector file; not in SA_BANK_ENV_PREFIX |
| Capitec Business | CABLZAJJ | CAPITEC_BUSINESS_CLIENT_ID/SECRET ✅ | bank-capitec_business-api | Accounts only |

## Host-to-host / rail-specific channels

| Bank | Rail | Connector | Mapped in SPC | Missing |
|---|---|---|---|---|
| ČSOB Slovakia | MultiCash SFTP/EBICS/FTPS | csob_sk_* | SFTP: HOST, PORT, USERNAME, PASSWORD, HOST_KEY_SHA256, IN/OUT/ACK dirs, ACCOUNT_NAME/NUMBER, SWIFT (10) | **CSOB_SK_SFTP_PRIVATE_KEY, _PRIVATE_KEY_PASSPHRASE** and all EBICS_* (11) + FTPS_* (10) vars unmapped — SFTP key-auth path incomplete, EBICS/FTPS channels unprovisioned |
| EFG LU | H2H file channel | efg_lu_connector | **0 of 12** | EFG_LU_H2H_HOST, PORT, USERNAME, PASSWORD, HOST_KEY_SHA256, dirs, BENEFICIARY_IBAN/NAME — no KV mapping at all |
| SGBD BH | SWIFT (pacs.002/MT910) | sgbd_bh_connector | n/a — connector reads only ServiceBus envs | Rail creds not in this SPC; see sgbd-bh-* agent manifests / separate secret path |
| Standard Bank | SFTP collector | standard_bank_collector | 0 | All STANDARD_BANK_SFTP_* + CF_ACCESS_* unmapped |

## International connectors

Most international connectors are stubs reading only `{BANK}_API_BASE`
(+`{BANK}_API_KEY` where live). Dispatch creds fall back to the generic
`KORENET_CLIENT_*` pair.

| Bank | BIC | Connector reads | SPC mapped | Status |
|---|---|---|---|---|
| Citibank | CITIUS33XXX | 21 vars incl. mTLS cert paths, operator-approval secret | CITIBANK_API_BASE_URL, API_KEY, CLIENT_ID, CLIENT_SECRET, CITI_FEDWIRE_* (3), CITI_NY_TREASURY_ACCOUNT, superadmin mTLS pair | **PARTIAL** — AUTH_URL, MTLS paths, OPERATOR_APPROVAL_* unmapped |
| RBC | ROYCCAT2XXX | RBC_API_BASE, AUTH_URL, API_KEY, CLIENT_ID, CLIENT_SECRET, INBOUND_DIR | API_KEY, CLIENT_ID, CLIENT_SECRET, INBOUND_DIR | **PARTIAL** — API_BASE/AUTH_URL unmapped (PAYMENTS_API rail) |
| Morgan Stanley | MSNYUS33XXX | 16 vars (API base/key/auth, client id/secret, mTLS, operator approval) | **0** | **GAP** |
| ABN AMRO | ABNANL2AXXX | 16 vars incl. full EBICS set | **0** | **GAP** |
| Clearstream | DAKVDEFFXXX | 11 vars | **0** | **GAP** |
| Euroclear | MGTCBEBEECL | 15 vars incl. client cert/key | **0** | **GAP** |
| Aceudo (GAB H2H) | — | 7 vars incl. SIGNING_KEY_PEM | **0** | **GAP** |
| BofA, JPM, Wells Fargo, Goldman Sachs, HSBC Canada, BMO, BNY Mellon, Capital One, CIBC, Desjardins, National Bank, PNC, Scotiabank, State Street, TD US, TD Canada, Truist, US Bancorp | various | `{BANK}_API_BASE` (+`_AUTH_URL`/`_API_KEY` stubs) | **0** | **STUB** — endpoint placeholders only; no credentials wired |

## Key gaps (priority order)

1. **Stanlib (SANLZAJJ)** — prefix registered, zero secrets mounted.
2. **EFG LU H2H** — entire channel unprovisioned (12 vars, 0 mapped).
3. **ČSOB SK** — SFTP private key + passphrase missing; EBICS and FTPS
   alternate channels fully unmapped.
4. **Standard Bank SFTP collector + CF Access** — secondary rail creds unmapped.
5. **All non-Citi international banks** — no KV mappings; stubs only.
6. **`bank-*-api` credential_secret bundle** — 13 registry secret names are not
   objects in this SPC; confirm where that bundle is provisioned/resolved.
7. **FNB accounts** — 7 registry entries still `account_pending_fnb_binding`
   (empty `account`), awaiting FNB credential-profile binding.

## Verification notes

- Mapping source: `deploy/cronjob.yaml` lines 70–~400 (78 `objectName`→
  `objectAlias` pairs, vault `koreconfigsa`).
- Env-var extraction: regex over `os.environ.get/os.environ[/os.getenv/_env`
  literals in each connector; dynamic prefixes handled via
  `SA_BANK_ENV_PREFIX`/`SA_BANK_REGISTRY`.
- Registry: `BANK_LEDGER_REGISTRY` ConfigMap JSON + `account_registry.py`
  `BUILTIN_ACCOUNTS`.
- This audit is static. Live presence of each KV secret value (vs
  `REPLACE_ME` placeholder) requires `az keyvault secret show` per name —
  names only, never values.
