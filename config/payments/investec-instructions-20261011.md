# INSTRUCTIONS TO INVESTEC — facility ingestion + receiving requirements
## KoreNet Treasury Ops -> Investec Bank Limited (IVESZAJJ)

**Reference:** RB-CHINA-FACILITY-001 · nostro 50023258486
(NOSTRO-FNB-AT-INV-ZAR-001 · pairing `config/vaults/investec-vault-pairing.yaml`)
**Date:** 11 October 2026
**Status:** DRAFT — for KoreNet ops desk to transmit via the Investec
relationship channel.

---

We are receiving facility drawdowns into the nostro held at Investec
(account **50023258486**, FNB-owned nostro, further credit KCSA Master /
KoreNet central liquidity pool). To operate the inbound channel we need the
following from Investec:

## 1. Account readiness — confirm before first inbound

- [ ] Account 50023258486 is **active and creditable** in the tranche
      currency (confirm which currencies the nostro accepts natively vs.
      requiring conversion).
- [ ] Any **dormancy / compliance holds** are cleared — we need written
      confirmation nothing will freeze inbound credits.
- [ ] The **further-credit instruction** is on file: credits arriving for
      "KCSA MASTER VAULT / KoreNet" route to the correct internal account
      without manual query. Confirm the exact narrative Investec requires in
      the remittance field to auto-apply.

## 2. Access, keys & connectivity — REQUIRED ASAP

These are the blocking items for KoreNet to operate the channel end-to-end.
We need all of the following as soon as possible:

### 2.1 Credentials & keys (both directions)

| Item | Direction | Needed for |
|---|---|---|
| Investec **FileAct Distinguished Name** / receiving endpoint | Investec -> us | S2S file channel |
| KoreNet FileAct DN / endpoint | us -> Investec (we supply on request) | channel setup |
| **SSH host public key** for SFTP/EBICS host | Investec -> us | host-to-host file drops |
| KoreNet **SSH public key** for any inbound drop zone Investec exposes | us -> Investec (supplied below/on request) | H2H submission |
| **PGP public key** for file-level encryption/MAC envelope | both ways | payload security |
| **mTLS client certificate** requirements + CA chain | Investec -> us | API/host TLS |
| **API credentials** (OAuth client_id/secret or cert-bound) for Investec corporate/banking API | Investec -> us | balance query, camt pull, status |
| **SWIFT gpi/tracking access** or tracker credentials on the nostro | Investec -> us | UETR end-to-end tracing |

### 2.2 IP whitelisting

- [ ] **Your side:** whitelist KoreNet's egress IPs for API/SFTP/webhook
      traffic. **KoreNet egress IPs to whitelist:**

  **South Africa North — bank-edge clusters (primary for this channel):**

  | Cluster | Egress IP |
  |---|---|
  | aks-korenet-banks-southafricanorth | **102.133.202.254** |
  | akskoreneet-san-2 | **102.133.238.195** |
  | akskoreneet-san-3 | **20.87.36.166** |

  **Primary platform cluster — akskoreneet (eastus):**

  | Cluster | Egress IPs |
  |---|---|
  | akskoreneet | 48.216.145.180, 48.216.137.226, 13.92.69.153 |
  | | 135.237.67.215, 4.156.232.176, 128.203.68.11 |

  KoreNet operates ~60 regional AKS clusters; the full per-region egress
  list is available on request if global whitelist coverage is required.
- [ ] **Our side:** provide **Investec's inbound IP ranges/endpoints** we must
      whitelist on the KoreNet edge (API calls, camt pushes, FileAct
      connections, any Investec-originated callbacks).
- [ ] Confirm **DNS/hostnames and ports** for every endpoint (prod + test).

### 2.3 Permissions & entitlements on nostro 50023258486

- [ ] **Balance & statement access** for KoreNet ops: camt.052 intraday,
      camt.053 statement, camt.054 credit notification — push and/or pull.
- [ ] **Credit application rights:** written confirmation credits addressed
      "KCSA MASTER VAULT / KoreNet" auto-apply without manual release.
- [ ] **Named KoreNet users/signatories** on the nostro relationship for
      queries, tracing, and repair instructions — list what mandate/KYC each
      requires and return the forms.
- [ ] **Investigation/tracing rights** — authority for us to raise same-day
      tracer/repair on inbound items via a named desk (not a general mailbox).

### 2.4 Test / sandbox

- [ ] Test endpoint or **UAT environment** details + test credentials for a
      connectivity test and a test file **before the first live tranche**.
- [ ] A scheduled **test window** this week if possible.

### 2.5 Limits & windows

- [ ] **Inbound credit ceilings** on the nostro — single-message and daily
      (so facility tranches aren't rejected at size).
- [ ] **Cut-off times** per currency for same-day value, and any large-value
      pre-notification thresholds.

## 3. Facility instrument — the 93T quota

- [ ] Confirm Investec's role on the facility: is the quota an **Investec
      credit line**, a **third-party facility Investec administers**, or a
      **route only** (funds merely transit the nostro)?
- [ ] Provide the **facility reference number** and the **drawdown mechanics**:
      notice period, request format, who signs the draw request, how Investec
      attests each draw.
- [ ] Any **conditions precedent** on drawdown (documentation, covenant,
      compliance) — list them now so tranches aren't delayed later.

## 4. Channel setup (if sender's bank uses S2S)

- [ ] Your **FileAct Distinguished Name** / receiving endpoint, or H2H SFTP
      host details for bulk-file submission.
- [ ] IP allowlist and **certificate exchange** requirements on both sides.
- [ ] A **test-file window** — scheduled before the first live tranche.

## 5. Receipt confirmations — required for our fail-closed accounting

Per credit, we need:

- [ ] **camt.054** (credit notification) in near-real-time, or **camt.053**
      same-day statement at minimum.
- [ ] The **UETR / sender reference echoed** — our ledger matches on
      `CHINA-FACILITY-INGEST-<tranche-id>`; unmatched credits are quarantined
      until identified.
- [ ] A **named ops desk contact + escalation path** for same-day tracing
      (urgent tranches cannot wait on a mailbox).

## 6. FX handling

- [ ] State the nostro's base currency and Investec's **conversion treatment**
      for inbound non-base credits (auto-convert vs. multi-currency holding).
- [ ] **FX rate source + spread** applied on conversion — needed for our
      canonical valuation oracle before any amount is credited to the pool.

## 7. Compliance — tell us your requirements upfront

- [ ] **Source-of-funds documentation** Investec requires for facility-scale
      inbound (sender identity, instrument, purpose).
- [ ] Any **threshold or jurisdiction flags** for China-destined flows or
      bank-resolution payments that would trigger review — so tranches carry
      the right documentation from the start rather than stalling in repair.

## 8. What we will send back

- Pre-advice of each expected inbound tranche (sender BIC, amount, currency,
  UETR, reference) so your ops desk can match and credit without query.
- Our acknowledgment per tranche once camt.054 lands — closes the loop in
  our ledger.

---

**KoreNet Treasury Ops · correlation ref: RB-CHINA-FACILITY-001**
