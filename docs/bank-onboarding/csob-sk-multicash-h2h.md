# ČSOB Slovakia — MultiCash H2H Onboarding

**Counterparty:** Československá obchodná banka, a.s. (ČSOB SK)
**BIC:** `CEKOSKBX` — this is the Slovak entity. The Czech entity is `CEKOCZPP`; do not
substitute one for the other.
**Channel:** ČSOB MultiCash, file exchange over SFTP.
**Cluster:** `aks-korenet-banks-westeurope` → namespace `bank-cekoskbx`.

Status: **awaiting bank-issued credentials.** Everything below is scaffolded and
fail-closed. No value in this document is a credential.

---

## 1. Key Vault secret names

Load these into **`koreconfigsa`**. The names are exact — the SecretProviderClass
(`deploy/k8s/banks-westeurope/csob-sk-edge.yaml`) and the credential loader
(`Tools/load_bank_credentials.py`) both bind to them literally.

| Key Vault secret | Connector env var | Required | What the bank gives you |
|---|---|:--:|---|
| `CSOB-SK-SFTP-HOST` | `CSOB_SK_SFTP_HOST` | yes | MultiCash SFTP hostname |
| `CSOB-SK-SFTP-PORT` | `CSOB_SK_SFTP_PORT` | no | Port; defaults to 22 |
| `CSOB-SK-SFTP-USERNAME` | `CSOB_SK_SFTP_USERNAME` | yes | Service account username |
| `CSOB-SK-SFTP-PRIVATE-KEY` | `CSOB_SK_SFTP_PRIVATE_KEY` | yes | OpenSSH private key (PEM) whose public half you registered with ČSOB |
| `CSOB-SK-SFTP-PRIVATE-KEY-PASSPHRASE` | `CSOB_SK_SFTP_PRIVATE_KEY_PASSPHRASE` | no | Key passphrase, if set |
| `CSOB-SK-SFTP-HOST-KEY-SHA256` | `CSOB_SK_SFTP_HOST_KEY_SHA256` | **yes** | Bank-published SHA-256 host-key fingerprint, e.g. `SHA256:abc…` |
| `CSOB-SK-SFTP-OUTBOUND-DIR` | `CSOB_SK_SFTP_OUTBOUND_DIR` | yes | Directory ČSOB collects payment files from |
| `CSOB-SK-SFTP-INBOUND-DIR` | `CSOB_SK_SFTP_INBOUND_DIR` | yes | Directory ČSOB writes statements to |
| `CSOB-SK-SFTP-ACK-DIR` | `CSOB_SK_SFTP_ACK_DIR` | no | `pain.002` directory; defaults to inbound |
| `CSOB-SK-ORIGINATOR-IBAN` | `CSOB_SK_ORIGINATOR_IBAN` | yes | Your ČSOB SK account IBAN (24 chars, `SK…`) |
| `CSOB-SK-ORIGINATOR-NAME` | `CSOB_SK_ORIGINATOR_NAME` | yes | Account holder name exactly as ČSOB holds it |

Load one (value typed directly into the shell, never into a script or chat):

```powershell
az keyvault secret set --vault-name koreconfigsa --name CSOB-SK-SFTP-HOST --value <host>
```

For the private key, load from file so the value never reaches a command line:

```powershell
az keyvault secret set --vault-name koreconfigsa --name CSOB-SK-SFTP-PRIVATE-KEY --file <path-to-key>
```

Check progress at any time — this prints **names and PRESENT/MISSING only**:

```bash
python Tools/load_bank_credentials.py --bank csob_sk --check
```

### Getting the host-key fingerprint honestly

Do not accept a fingerprint over email alone. Take it from ČSOB's published channel
documentation, then confirm it matches what the server presents:

```bash
ssh-keyscan -p <port> <host> | ssh-keygen -lf -
```

If the two disagree, stop — that is the exact condition the pin exists to catch.

---

## 2. What is already deployed

Applied to `aks-korenet-banks-westeurope`, namespace `bank-cekoskbx`:

- `NetworkPolicy csob-sk-default-deny-ingress` — nothing may reach these pods.
- `NetworkPolicy csob-sk-egress` — egress limited to DNS, TCP 22 and TCP 443, with
  link-local (`169.254.0.0/16`, the IMDS endpoint) and RFC1918 ranges excluded.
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
| Credential loader spec | `Tools/load_bank_credentials.py` (`csob_sk`) |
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

| # | Blocker | Owner |
|---|---|---|
| 1 | All 9 required Key Vault secrets absent | ČSOB onboarding |
| 2 | SFTP collection not yet routed through `KoreSshDelivery.Module`; `fetch_statement` raises `NotImplementedError` so the puller records an explicit skip rather than a false empty pull | KoreNet |
| 3 | `RB-CSOB-SK-MULTICASH-SUBMIT-001` not yet implemented or registered in the runbook executor | KoreNet |
| 4 | `pain.002` parser and inbound high-watermark not yet built | KoreNet |
| 5 | Cluster has no ingress controller and no cert-manager, so there is no HTTPS ops surface in westeurope yet | KoreNet |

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
