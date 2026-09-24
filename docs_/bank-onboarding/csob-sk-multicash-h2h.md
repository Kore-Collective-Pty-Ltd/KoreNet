# ČSOB Slovakia — MultiCash H2H Onboarding

**Counterparty:** Československá obchodná banka, a.s. (ČSOB SK)
**BIC:** `CEKOSKBX` — this is the Slovak entity. The Czech entity is `CEKOCZPP`; do not
substitute one for the other.
**Channels:** MultiCash over **SFTP**, **FTPS** and **EBICS** — three distinct protocols.
**Cluster:** `aks-korenet-banks-westeurope` → namespace `bank-cekoskbx`.

Status: **awaiting credentials.** Everything below is scaffolded and fail-closed. No value
in this document is a credential.

---

## 0. The three rails are not the same protocol

| | SFTP | FTPS | EBICS |
|---|---|---|---|
| Protocol | SSH File Transfer | FTP + explicit TLS (`AUTH TLS`) | XML over HTTPS |
| Port | 22, or 50000 on the current endpoint | 21 + passive data range | 443 |
| Identity | username | username | HostID + PartnerID + UserID |
| Credential | password **or** registered key | password | A006/X002/E002 RSA key pairs in a keystore |
| Counterparty pin | SSH host key SHA-256 | server certificate SHA-256 | HPB bank-key hash |
| Order concept | file in a directory | file in a directory | order type (`BTU`/`BTD`, or `FUL`/`FDL` on EBICS 2.5) |

All three carry the **same** `pain.001.001.09` payload — only the transport differs. The
connector asserts this: `test_all_three_channels_produce_identical_payment_content`.

### Measured facts for `212.89.250.135` (2026-09-19)

| Check | Result |
|---|---|
| RDAP | `SK-RAINSIDE16`, registrant `DATALOCK-MNT`, rDNS `…-soho3.rainside.sk` — a **Slovak hosting provider, not ČSOB** |
| TCP 21 | open — `220 Welcome to Pure-FTPd [privsep] [TLS]` |
| TCP 50000 | open — `SSH-2.0-OpenSSH_9.6p1 Ubuntu-3ubuntu13.12` |
| TCP 22 | closed |
| SSH host key | `ssh-ed25519`, `SHA256:EYKjdqF4TRqItDyKwfAEMiwHa/z37df4J0jzHHjoCMk` |
| SSH auth methods | **`password` only** — no `publickey` |

The supplied `AS8373` and `193.150.166.1` resolve to **Deutsche Bank AG** (`DEUBA-NET`,
`DBANK`, Frankfurt), not ČSOB. Treat `212.89.250.135` as a KoreNet/client-side transfer
host until ČSOB issues its own connection sheet; do not present it as the bank endpoint.

The account itself does check out: IBAN `SK86 7500 0000 0040 3467 1206` passes mod-97 and
carries Slovak bank code `7500` = ČSOB, consistent with `CEKOSKBX`. Account holder per
CIS.pdf is **Trnavská klinika, s.r.o.**

---

## 1. Key Vault secret names

Load these into **`koreconfigsa`**. The names are exact — the SecretProviderClass
(`deploy/k8s/banks-westeurope/csob-sk-edge.yaml`) and the credential loader
(`tools/load_bank_credentials.py`) both bind to them literally.

### SFTP rail — `--bank csob_sk`

| Key Vault secret | Connector env var | Required | What the bank gives you |
|---|---|:--:|---|
| `CSOB-SK-SFTP-HOST` | `CSOB_SK_SFTP_HOST` | yes | MultiCash SFTP hostname |
| `CSOB-SK-SFTP-PORT` | `CSOB_SK_SFTP_PORT` | no | Port; defaults to 22 (this endpoint uses 50000) |
| `CSOB-SK-SFTP-USERNAME` | `CSOB_SK_SFTP_USERNAME` | yes | Service account username |
| `CSOB-SK-SFTP-PASSWORD` | `CSOB_SK_SFTP_PASSWORD` | yes | Account password — this server offers password auth only |
| `CSOB-SK-SFTP-PRIVATE-KEY` | `CSOB_SK_SFTP_PRIVATE_KEY` | no | OpenSSH private key, where the server offers `publickey` |
| `CSOB-SK-SFTP-PRIVATE-KEY-PASSPHRASE` | `CSOB_SK_SFTP_PRIVATE_KEY_PASSPHRASE` | no | Key passphrase, if set |
| `CSOB-SK-SFTP-HOST-KEY-SHA256` | `CSOB_SK_SFTP_HOST_KEY_SHA256` | **yes** | SHA-256 host-key fingerprint |
| `CSOB-SK-SFTP-OUTBOUND-DIR` | `CSOB_SK_SFTP_OUTBOUND_DIR` | yes | Directory payment files are collected from |
| `CSOB-SK-SFTP-INBOUND-DIR` | `CSOB_SK_SFTP_INBOUND_DIR` | yes | Directory statements are written to |
| `CSOB-SK-SFTP-ACK-DIR` | `CSOB_SK_SFTP_ACK_DIR` | no | `pain.002` directory; defaults to inbound |
| `CSOB-SK-ORIGINATOR-IBAN` | `CSOB_SK_ORIGINATOR_IBAN` | yes | Account IBAN (24 chars, `SK…`) |
| `CSOB-SK-ORIGINATOR-NAME` | `CSOB_SK_ORIGINATOR_NAME` | yes | Account holder name exactly as held |

The connector accepts **password or key** — it fails closed only when neither is present.

### FTPS rail — `--bank csob_sk_ftps`

| Key Vault secret | Connector env var | Required |
|---|---|:--:|
| `CSOB-SK-FTPS-HOST` | `CSOB_SK_FTPS_HOST` | yes |
| `CSOB-SK-FTPS-PORT` | `CSOB_SK_FTPS_PORT` | no (21) |
| `CSOB-SK-FTPS-USERNAME` | `CSOB_SK_FTPS_USERNAME` | yes |
| `CSOB-SK-FTPS-PASSWORD` | `CSOB_SK_FTPS_PASSWORD` | yes |
| `CSOB-SK-FTPS-CERT-SHA256` | `CSOB_SK_FTPS_CERT_SHA256` | **yes** |
| `CSOB-SK-FTPS-TLS-MODE` | `CSOB_SK_FTPS_TLS_MODE` | no (`explicit`) |
| `CSOB-SK-FTPS-OUTBOUND-DIR` | `CSOB_SK_FTPS_OUTBOUND_DIR` | yes |
| `CSOB-SK-FTPS-INBOUND-DIR` | `CSOB_SK_FTPS_INBOUND_DIR` | yes |
| `CSOB-SK-FTPS-ACK-DIR` | `CSOB_SK_FTPS_ACK_DIR` | no |

Only `explicit` TLS is accepted. Plaintext FTP and implicit FTPS are refused outright — a
payment file must never cross an unencrypted control or data channel.

Get the certificate pin:

```bash
openssl s_client -connect <host>:21 -starttls ftp </dev/null 2>/dev/null | openssl x509 -noout -fingerprint -sha256
```

### EBICS rail — `--bank csob_sk_ebics`

| Key Vault secret | Connector env var | Required |
|---|---|:--:|
| `CSOB-SK-EBICS-URL` | `CSOB_SK_EBICS_URL` | yes (HTTPS enforced) |
| `CSOB-SK-EBICS-HOST-ID` | `CSOB_SK_EBICS_HOST_ID` | yes |
| `CSOB-SK-EBICS-PARTNER-ID` | `CSOB_SK_EBICS_PARTNER_ID` | yes |
| `CSOB-SK-EBICS-USER-ID` | `CSOB_SK_EBICS_USER_ID` | yes |
| `CSOB-SK-EBICS-VERSION` | `CSOB_SK_EBICS_VERSION` | no (`H005` = EBICS 3.0; `H004` = 2.5) |
| `CSOB-SK-EBICS-KEYSTORE-P12` | `CSOB_SK_EBICS_KEYSTORE_P12` | yes — A006/X002/E002 key pairs |
| `CSOB-SK-EBICS-KEYSTORE-PASSWORD` | `CSOB_SK_EBICS_KEYSTORE_PASSWORD` | yes |
| `CSOB-SK-EBICS-BANK-KEY-HASH` | `CSOB_SK_EBICS_BANK_KEY_HASH` | **yes** — from the ČSOB HPB letter |
| `CSOB-SK-EBICS-UPLOAD-ORDER-TYPE` | `CSOB_SK_EBICS_UPLOAD_ORDER_TYPE` | no (`BTU`/`FUL`) |
| `CSOB-SK-EBICS-DOWNLOAD-ORDER-TYPE` | `CSOB_SK_EBICS_DOWNLOAD_ORDER_TYPE` | no (`BTD`/`FDL`) |

EBICS onboarding is a sequence, not just secrets: generate the subscriber keys, send ČSOB
the **INI** and **HIA** initialisation letters, have them activate the subscriber, then run
**HPB** to fetch the bank's public keys and verify them against the hash on the bank's
letter. Without `CSOB-SK-EBICS-BANK-KEY-HASH` those bank keys are unauthenticated, so the
channel stays closed.

### Loading values

Type values directly into your terminal; never into a script, a manifest or chat:

```powershell
az keyvault secret set --vault-name koreconfigsa --name CSOB-SK-SFTP-HOST --value <host>
```

For keys and keystores, load from file so the value never reaches a command line:

```powershell
az keyvault secret set --vault-name koreconfigsa --name CSOB-SK-EBICS-KEYSTORE-P12 --file <path>
```

Check progress — this prints **names and PRESENT/MISSING only**:

```bash
python tools/load_bank_credentials.py --bank csob_sk --check
python tools/load_bank_credentials.py --bank csob_sk_ftps --check
python tools/load_bank_credentials.py --bank csob_sk_ebics --check
```

### Getting the SSH host-key fingerprint honestly

Do not accept a fingerprint over email alone. Take it from the published channel
documentation, then confirm it matches what the server presents:

```bash
ssh-keyscan -p <port> <host> | ssh-keygen -lf -
```

If the two disagree, stop — that is the exact condition the pin exists to catch.

---

## 2. What is already deployed

Applied to `aks-korenet-banks-westeurope`, namespace `bank-cekoskbx`:

- `NetworkPolicy csob-sk-default-deny-ingress` — nothing may reach these pods.
- `NetworkPolicy csob-sk-egress` — egress limited to DNS and TCP **22, 50000, 21, 443**,
  with link-local (`169.254.0.0/16`, the IMDS endpoint) and RFC1918 ranges excluded, plus
  the FTPS passive range `49152-65535` scoped to the transfer host only.
- `ServiceAccount csob-sk-rail`.
- `ConfigMap csob-sk-network-contract` — channel shape and readiness, no secrets.
- `SecretProviderClass csob-sk-multicash` — Key Vault references, values-free.
- `CronJob csob-sk-statement-collector` (hourly) — **suspended**.
- `CronJob csob-sk-ack-poller` (10-minutely) — **suspended**.

Cluster prerequisites completed as part of this: the Azure Key Vault Secrets Provider
CSI addon was enabled (it had never been), and its identity
(`01809412-3cd1-4ea5-bae2-b939c6e04bf1`) was granted **Key Vault Secrets User** on
`koreconfigsa`.

Secrets materialise in the cluster only while a pod mounts the CSI volume. Until the
CronJobs are unsuspended, nothing is written.

---

## 3. Code

| Component | Path |
|---|---|
| Rail connector | `korenet_infrastructure/banking_rails/csob_sk_connector.py` |
| Guard tests | `tests/test_csob_sk_connector.py` |
| Credential loader spec | `tools/load_bank_credentials.py` (`csob_sk`) |
| Edge manifests | `deploy/k8s/banks-westeurope/csob-sk-edge.yaml` |
| Pipelines | `deploy/k8s/banks-westeurope/csob-sk-pipelines.yaml` |
| Observability agent | `.github/agents/csob-sk-rail.agent.md` |
| SFTP transport | `KoreSshDelivery.Module/Services/SshDeliveryService.cs` |

### The connector does not transmit

`CsobSkConnector.build_payment_file()` produces a deterministic `pain.001.001.09` file
plus its SHA-256. `initiate_payment()` **raises** `CsobSkTransmissionBlocked`.

Transmission is Tier-2 and runs only via `RB-CSOB-SK-MULTICASH-SUBMIT-001` on the runbook
executor, behind a signed approval envelope, the exact confirmation phrase, PNR Armed
state and a clear kill-switch.

### Idempotency

Files are keyed by UETR. Re-preparing the same UETR with identical instructions returns
the identical file and hash. Re-presenting a UETR with a **different** amount, beneficiary
or reference raises `CsobSkUetrReuseError` rather than silently producing a second
distinct instruction.

---

## 4. Remaining blockers

### Blocker 1 — the SFTP account is not a file-exchange account

Verified live on 2026-09-19 with the Key Vault credentials, host key pinned and matched,
password authentication successful:

| Check | Result |
|---|---|
| Home directory | `/home/devil` |
| Contents | shell dotfiles only — `.bashrc`, `.profile`, `.viminfo`, `.cache`, `.config/htop`, `.local/share`, `.ssh/authorized_keys`, and a **54,998-byte `.bash_history`** |
| MultiCash directories | **none exist** — no `/Out`, no `/In`, no payment or statement folders |
| Confinement | **not chrooted** — `/` lists 28 entries; `/etc/passwd` (0644) and `/home` are reachable |
| Auth methods offered | `['password']` only, despite `authorized_keys` being present |

Consequences:

- `CSOB_SK_SFTP_OUTBOUND_DIR` and `CSOB_SK_SFTP_INBOUND_DIR` **cannot be set** — the
  directories do not exist. They must not be invented.
- A 55 KB shell history means this is an interactive human account, not a service identity.
  Pointing a payment rail at it would give the KoreNet workload unconfined filesystem
  access on a shared host, authenticated by a 12-character password, with no separation
  from human use.

Required before this rail can carry anything: a **dedicated, chroot-confined, shell-less
service account** with key authentication and the real MultiCash directory structure — or
the genuine ČSOB MultiCash endpoint, which this host is not.

### Remaining

| # | Blocker | Owner |
|---|---|---|
| 1 | Outbound/inbound MultiCash directories do not exist on the endpoint (above) | Operator / ČSOB |
| 2 | Service account is unconfined, password-only, shared with interactive use | Operator |
| 3 | SFTP collection not yet routed through `KoreSshDelivery.Module`; `fetch_statement` raises `NotImplementedError` so the puller records an explicit skip rather than a false empty pull | KoreNet |
| 4 | `RB-CSOB-SK-MULTICASH-SUBMIT-001` not yet implemented or registered in the runbook executor | KoreNet |
| 5 | `pain.002` parser and inbound high-watermark not yet built | KoreNet |
| 6 | FTPS and EBICS credentials not yet issued | ČSOB onboarding |
| 7 | Cluster has no ingress controller and no cert-manager, so there is no HTTPS ops surface in westeurope yet | KoreNet |

### Do not build on `Modules.Core.Transports.SftpTransportConnector`

On `main` its `DispatchAsync` returns `new DispatchResult(Guid.NewGuid(), true, null)`
without making any connection — it reports a bank instruction file as delivered while
never contacting the bank. `SftpTransportOptions` has no production definition at all.
Use `KoreSshDelivery.Module` (real SSH.NET), which was hardened alongside this work to
require a pinned host key and to refuse anonymous authentication.

---

## 5. Go-live sequence

1. Load all required secrets; `--check` reports READY.
2. Register and test `RB-CSOB-SK-MULTICASH-SUBMIT-001` in dry-run.
3. Route inbound collection through `KoreSshDelivery.Module` with the pin in
   `Metadata["expectedHostKeySha256"]`.
4. Unsuspend `csob-sk-statement-collector`; confirm a real statement is ingested.
5. Run the ČSOB UAT file set; confirm a `pain.002` correlates to the exact file hash.
6. Only then set `CSOB_SK_H2H_ENABLED=true` and execute the submit runbook for a first
   live low-value payment.
