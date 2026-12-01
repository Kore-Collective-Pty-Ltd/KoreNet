# FNB South Africa — Host-to-Host (H2H) Enablement for a Third-Party Account

**Account holder:** `<THIRD-PARTY LEGAL NAME>` — the FNB account belongs to the
third party, not to KoreNet. KoreNet operates the channel on their behalf;
FNB must issue the channel and credentials against **their** mandate.
**Bank:** First National Bank / FirstRand, South Africa.
**BIC:** `FIRNZAJJ`.
**Channel:** FNB host-to-host — the exact product must come from FNB's
connection sheet (section 0). Do not assume.
**Cluster:** `aks-korenet-banks-southafricanorth` — FNB's SA gateways admit on
source geography; measured from this cluster's egress `102.133.202.254` the
gateway answers HTTP 401 (reachable, auth missing) while the same request from
eastus gets no response at all. H2H work runs from southafricanorth only.
**Vault:** Azure Key Vault `koreconfigsa` (credential custody) + the KoreNet
vault account that funds/reconciles the flow (`config/vaults/` pairing).
**Runbook:** `RB-FNB-<PARTY>-H2H-SUBMIT-001` — to be registered, non-executable
until every blocker clears.

Status: **awaiting FNB-issued everything.** Everything below is scaffolded and
fail-closed. No value in this document is a credential.

---

## 0. Which "host-to-host" — the channel decision FNB must confirm

FNB offers more than one thing it calls host-to-host. The spec for the
connection cannot be written until the third party's FNB enterprise banker
confirms which product is being enabled on the account:

| Option | Transport | Credential | Notes |
|---|---|---|---|
| OBE host-to-host file exchange | SFTP (sometimes HTTPS file drop / Connect:Direct) | Service-account username + password or registered key; SSH host-key pin | The classical H2H: payment files out, statement/ack files in. File format may be `pain.001`/`pain.002`/`camt.053` **or** an FNB proprietary layout — confirm |
| FNB API gateway (`api.p.fnb.co.za/apigateway`) | HTTPS REST, TLS 1.2+ | OAuth2 `client_id`/`client_secret`, optional mTLS transport cert | Already modelled by `fnb-agent-node` (`services/fnb-agent-node/k8s.yaml`) and `fnb_connector.py`; `FNB-CLIENT-ID`/`FNB-CLIENT-SECRET` are absent from the vault |
| eWallet / enterprise API | HTTPS | Product-specific | Narrow scope; unlikely to be what "host2host" means here |

**Spec rule carried over from CSOB/EFG:** whatever FNB issues, the channel is
*pinned* — SSH host-key SHA-256 for SFTP, server/client certificate SHA-256 for
TLS. An unpinned channel is a MITM exposure and the connector must refuse it.

A second bank-side fact that must be in writing before any file moves: **does
submitting a file execute the payment, or does it queue for release inside
OBE by a human signatory?** FNB H2H profiles can be configured either way.
This determines whether the rail is technically execution-on-upload (highest
gate) or upload-then-human-release (defence in depth). It does not change the
KoreNet gate — transmission is Tier-2 either way — but it changes the risk
model and the test plan.

---

## 1. What must happen at FNB (bank-side work)

Owned by the third party's FNB enterprise/commercial banker. KoreNet cannot do
any of this itself — there is no "sovereign override" that makes FNB issue a
channel (see `docs/bank-onboarding/README.md`).

| # | Item | Output FNB must produce |
|---|------|-------------------------|
| 1 | H2H product enablement on the third party's account | The channel name and profile ID (which option in section 0) |
| 2 | H2H/file-transfer agreement signed by the **account holder** | Executed agreement; authorised-user schedule naming who/what may submit |
| 3 | Mandate for the operator | Written authorisation that KoreNet (or the named operator) may submit files / call the API on the account's behalf — FNB will not provision a third-party-operated service account without it |
| 4 | Connection sheet | Host, port, protocol, environment (prod vs UAT), outbound/inbound directory layout or API base URL + scopes, file naming convention, supported message types and versions, cut-off times |
| 5 | Service credentials | SFTP username+password or registered-key onboarding (submit our public key); or OAuth2 `client_id`/`client_secret` (+ mTLS client-cert issuance path — who signs the CSR) |
| 6 | Pin material | SSH host-key fingerprint **published in FNB's own onboarding pack** (verified against `ssh-keyscan` after), or TLS server certificate / CA chain for pinning |
| 7 | IP allowlisting | KoreNet SA cluster egress registered at FNB. Current measured egress: `102.133.202.254` (aks-korenet-banks-southafricanorth). Confirm whether the H2H endpoint allowlists source IPs at all |
| 8 | Authorisation model in writing | Whether a submitted file is self-executing or requires in-band/OBE human release; per-file and daily limits; permitted transaction types (domestic EFT / RTC / RTGS-SAMOS / cross-border) |
| 9 | Test/UAT pack | A UAT environment or test-file procedure, and the ack/statement samples (`pain.002` or FNB equivalent) we must correlate against |
| 10 | Statement delivery | Whether statements arrive on the same channel (pull directory) or separately; cadence; format (`camt.053`/MT940/proprietary) |

---

## 2. What the third party must do

| # | Item |
|---|------|
| 1 | Complete FNB's entity/KYC (FICA) refresh for the account if the bank requires it for channel enablement |
| 2 | Sign the H2H agreement and the operator mandate (item 3 above) — the account holder signs, not KoreNet |
| 3 | Supply the account number and the exact legal account-holder name as held by FNB (needed for originator/debtor fields; never invented) |
| 4 | Nominate the funding/vault relationship: which KoreNet vault account backs settlement and reconciliation for this rail (`config/vaults/` pairing entry) |
| 5 | Approve limits with FNB: per-transaction cap, daily aggregate, permitted rails |
| 6 | Authorise a first low-value live payment as the proving transaction (see go-live) |
| 7 | Complete KoreNet-side KYC/sanctions screening for the entity and its signatories — required before any runbook is armed |

---

## 3. Vault / Key Vault secret names (`koreconfigsa`)

Prefix secrets per party so this rail can never borrow another account's
credentials: `FNB-<PARTY>-H2H-*`. Type values directly into a terminal; never
into a script, a manifest, or chat.

### If the channel is SFTP file exchange

| Key Vault secret | Env var | Required | Source |
|---|---|:--:|---|
| `FNB-<PARTY>-H2H-HOST` | `FNB_<PARTY>_H2H_HOST` | yes | FNB connection sheet |
| `FNB-<PARTY>-H2H-PORT` | `FNB_<PARTY>_H2H_PORT` | no | Connection sheet (22 default) |
| `FNB-<PARTY>-H2H-USERNAME` | `FNB_<PARTY>_H2H_USERNAME` | yes | FNB onboarding |
| `FNB-<PARTY>-H2H-PASSWORD` | `FNB_<PARTY>_H2H_PASSWORD` | yes* | FNB onboarding |
| `FNB-<PARTY>-H2H-PRIVATE-KEY` | `FNB_<PARTY>_H2H_PRIVATE_KEY` | yes* | Our keypair, pubkey registered at FNB |
| `FNB-<PARTY>-H2H-PRIVATE-KEY-PASSPHRASE` | `FNB_<PARTY>_H2H_PRIVATE_KEY_PASSPHRASE` | no | If set |
| `FNB-<PARTY>-H2H-HOST-KEY-SHA256` | `FNB_<PARTY>_H2H_HOST_KEY_SHA256` | **yes** | FNB pack, verified vs `ssh-keyscan` |
| `FNB-<PARTY>-H2H-OUTBOUND-DIR` | `FNB_<PARTY>_H2H_OUTBOUND_DIR` | yes | Connection sheet |
| `FNB-<PARTY>-H2H-INBOUND-DIR` | `FNB_<PARTY>_H2H_INBOUND_DIR` | yes | Connection sheet |
| `FNB-<PARTY>-H2H-ACK-DIR` | `FNB_<PARTY>_H2H_ACK_DIR` | no | Defaults to inbound |
| `FNB-<PARTY>-ORIGINATOR-ACCOUNT` | `FNB_<PARTY>_ORIGINATOR_ACCOUNT` | yes | FNB account confirmation |
| `FNB-<PARTY>-ORIGINATOR-NAME` | `FNB_<PARTY>_ORIGINATOR_NAME` | yes | Exactly as held at FNB |

*password **or** key — the connector fails closed only when neither is present.

### If the channel is the FNB API gateway

| Key Vault secret | Env var | Required |
|---|---|:--:|
| `FNB-<PARTY>-CLIENT-ID` | `FNB_<PARTY>_CLIENT_ID` | yes |
| `FNB-<PARTY>-CLIENT-SECRET` | `FNB_<PARTY>_CLIENT_SECRET` | yes |
| `FNB-<PARTY>-API-BASE` | `FNB_<PARTY>_API_BASE` | yes — from connection sheet |
| `FNB-<PARTY>-TRANSPORT-CERT-PFX-BASE64` | `FNB_<PARTY>_TRANSPORT_CERT_PFX_BASE64` | if mTLS required |
| `FNB-<PARTY>-TRANSPORT-CERT-PASSWORD` | `FNB_<PARTY>_TRANSPORT_CERT_PASSWORD` | if mTLS required |
| `FNB-<PARTY>-ORIGINATOR-ACCOUNT` | `FNB_<PARTY>_ORIGINATOR_ACCOUNT` | yes |
| `FNB-<PARTY>-ORIGINATOR-NAME` | `FNB_<PARTY>_ORIGINATOR_NAME` | yes |

```powershell
az keyvault secret set --vault-name koreconfigsa --name FNB-<PARTY>-H2H-HOST --value <host>
# keys/keystores from file so values never touch a command line:
az keyvault secret set --vault-name koreconfigsa --name FNB-<PARTY>-TRANSPORT-CERT-PFX-BASE64 --file <path>
```

These names are the contract a new `fnb_<party>` spec in
`tools/load_bank_credentials.py` must bind to. `--check` prints names and
PRESENT/MISSING only.

---

## 4. What KoreNet builds (and what already exists)

Already deployed on `aks-korenet-banks-southafricanorth`, namespace `korenet`:

| Asset | File | Reuse for this rail |
|---|---|---|
| `fnb-agent-node` | `services/fnb-agent-node/k8s.yaml` | Dormant-then-activate pattern (`FNB_PRODUCTION_ENABLED`); read-only by design — `FNB_VAULT_PERMISSIONS` deliberately lacks `REQUEST_POSTING`/`REQUEST_SETTLEMENT`. Observe/reconcile only |
| `fnb-edge` + `edge-fnb-southafricanorth` | `deploy/k8s/fnb-edge.yaml`, `services/fnb-edge/` | SA egress + `fnb.edge.korenet.cloud` ingress |
| `fnb-bank-node` / `fnb-bank-agent-node` | `services/fnb-bank-node/k8s.yaml` | Bank-side node pattern |
| `fnb-ledger-sync-worker` | `services/fnb-agent-node/k8s-ledger-sync-workers.yaml` | Statement→ledger sync (`rail-events` topic, `fnb-ledger-sync` subscription) |
| `fnb-qa-harness` | `services/fnb-qa-harness/` | UAT harness |
| API connector | `korenet_infrastructure/banking_rails/fnb_connector.py` | OAuth2 path; **sovereign-override is blocked in production** and is not a credential substitute |
| Credential loader | `tools/load_bank_credentials.py` (`fnb` spec) | Extend with `fnb_<party>` spec binding the section-3 names |
| Vault pairing pattern | `config/vaults/*.yaml` | Add the `<PARTY>` vault↔account pairing |

To build (gaps):

| # | Item | Depends on |
|---|------|-----------|
| 1 | `fnb_<party>` BankSpec in `tools/load_bank_credentials.py` | Channel decision |
| 2 | File-rail connector (SFTP) or API-rail wiring — model on `csob_sk_connector.py`: deterministic file build + SHA-256, UETR-keyed idempotency, `initiate` raises `TransmissionBlocked`; transmission only via runbook | Items 1–6 §1 |
| 3 | Per-party isolation: dedicated `SecretProviderClass`, workload-identity SA, netpols (default-deny ingress; egress limited to DNS + the rail ports, IMDS/link-local and RFC1918 excluded) — model on `deploy/k8s/banks-westeurope/csob-sk-edge.yaml` | Connection sheet |
| 4 | Statement-collector + ack-poller CronJobs, deployed `suspend: true` | Directories from FNB |
| 5 | `RB-FNB-<PARTY>-H2H-SUBMIT-001` runbook — Tier-2 gated: signed approval envelope, exact confirmation phrase, PNR Armed, clear kill-switch | Connector + secrets |
| 6 | `pain.002`/ack parser keyed to the exact submitted file hash; inbound high-watermark | Ack format from FNB |
| 7 | Beneficiary/originator config for the third-party account → `PENDING_VERIFICATION` until a bank-issued account confirmation | §2 item 3 |
| 8 | Read-only fleet agents (`fnb-<party>-{bank,edge,rail}`) reporting to EventBus + Teams — observers only | After 3 |
| 9 | KYC/AML/sanctions screening recorded for the third party and signatories | §2 item 7 |

**Do not** reuse `Modules.Core.Transports.SftpTransportConnector` — its
`DispatchAsync` reports success without connecting. Use
`KoreSshDelivery.Module` (pinned host key, refuses anonymous auth) for any
SSH transport, as with CSOB.

---

## 5. Blockers

| # | Blocker | Owner |
|---|---------|-------|
| 1 | Third-party legal name + FNB account unconfirmed | Third party |
| 2 | Channel product unconfirmed — no connection sheet exists | FNB banker |
| 3 | Operator mandate for KoreNet not yet executed with FNB | Third party / FNB |
| 4 | No credentials issued (nothing in `koreconfigsa` under `FNB-<PARTY>-*`) | FNB onboarding |
| 5 | Pin material not published by FNB — host-key/cert fingerprint unverifiable | FNB onboarding |
| 6 | IP allowlist requirement unknown; egress `102.133.202.254` not yet registered | FNB + KoreNet |
| 7 | Authorisation model (self-executing vs human release) undocumented | FNB |
| 8 | Vault pairing / funding source for the rail undefined | Owner |
| 9 | KoreNet-side KYC/sanctions screening not performed | Compliance |
| 10 | Connector, BankSpec, SPC/netpols, CronJobs, runbook — all unbuilt (§4 gaps) | KoreNet |

---

## 6. Go-live sequence (when — and only when — blockers clear)

1. FNB issues the connection sheet; channel decided; secrets loaded;
   `python tools/load_bank_credentials.py --bank fnb_<party> --check` → READY.
2. Bank-issued account confirmation resolves account number + legal holder;
   originator config → ACTIVE.
3. Vault pairing registered (`config/vaults/`); a collected statement evidences
   funding.
4. SPC + netpols applied; host-key/cert pin verified out-of-band against what
   the endpoint actually presents. Mismatch = stop.
5. File/API rail dry-run end-to-end in shadow mode; runbook handler registered
   and dry-run tested. **Nothing transmits.**
6. Unsuspend statement collector; confirm a real statement ingests and lands in
   the ledger via `fnb-ledger-sync`.
7. FNB UAT file set executed; the ack (`pain.002` or equivalent) correlates to
   the exact submitted file hash.
8. Only then set `FNB_<PARTY>_H2H_ENABLED=true` and run the gated runbook —
   signed approval envelope, exact confirmation phrase, PNR preflight, clear
   kill-switch — for a **first live low-value payment** before any meaningful
   amount.
