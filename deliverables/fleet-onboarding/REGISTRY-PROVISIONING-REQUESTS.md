# railsync.bank_agent_node — Registry Provisioning Request Pack

**Workstream:** WS7 remediation of
[`deliverables/registry-reconciliation/BANK_AGENT_NODE_DRIFT_REPORT.md`](../registry-reconciliation/BANK_AGENT_NODE_DRIFT_REPORT.md)
**Produced:** fleet-onboarding artifact pack — YAML configs, runbook requests, docs only.
**No cluster, Azure, or SQL writes were performed in producing this pack.**

## Provisioning channel (governed — read first)

- All inserts go through the **`rails-provisioning`** service
  (`Infrastructure/helm/KoreNet-umbrella/charts/rails-provisioning`) under a
  confirmation-phrase + PNR-preflight + RS256 approval-envelope gate.
  **Direct SQL writes are forbidden** — `UniversalSettlementRailProvider.
  FindBankAgentAsync` resolves delivery scope from `railsync.bank_agent_node`
  by BIC; an ungoverned row silently expands the money-delivery surface.
- Row shape per bank (drift report convention):
  `edge.<slug>`, `bankface.<slug>`, `korenet.bank-rail.<slug>` — each suffixed
  `.<environment>.<region>` (e.g. `.production.southafricanorth`), matching
  `Scripts/register_fnb_agent_nodes.py` and migration
  `Fabric.Data/Migrations/20260914000001_AddBankRailAgentNode.sql`.
- **`production_enabled = 0` on every row, no exceptions.** Fleet flag from the
  drift report: all 49 existing rows are `production_enabled=0`; per-bank flips
  happen only after per-bank shadow verification + owner approval (SBZAZAJJ
  canary leg first). Every request below carries `enabled=true,
  production_enabled=false` — `enabled` asserts the node exists and is bound,
  it does not assert reachability (readiness is measured into
  `railsync.bank_node_readiness`).
- `endpoint_host`, `credential_reference`, `certificate_reference` are NULL
  unless bank-issued coordinates exist. Key Vault **names only, never values**.
- Vault bindings (`railsync.bank_vault_binding`) are out of scope here and,
  when bound, must never grant `REQUEST_POSTING` / `REQUEST_SETTLEMENT`
  (least-privilege doctrine from `register_fnb_agent_nodes.py`).

**Evidence notation:** `live pods` = bank-agent workloads observed deployed in
the WS1.4 census (`edge-<slug>-<region>`, `<slug>-agent-node`,
`<slug>-ledger-sync-worker`, `<slug>-bank-agent-node`). `†` = partial footprint
(no agent+edge pair). `*` = slug-variant of a registered BIC. `profile:` =
verified `swiftCode` in `config/banks/<file>.yaml`. `candidate:` = BIC asserted
from public BIC directory data — **owner must confirm before insert**.
`UNKNOWN` = no reliable BIC evidence; do not provision until resolved.

---

## A. Deployed but not registered — provisioning requests (53)

Standard row set per slug: `edge.<slug>` + `bankface.<slug>` +
`korenet.bank-rail.<slug>` in `production`/`southafricanorth`,
`enabled=true`, `production_enabled=false`, capabilities
`OBSERVE_TRANSACTION, RETRIEVE_STATEMENT, RETRIEVE_BALANCE, ACKNOWLEDGE_EVENT,
RECONCILE`, schema `1.0.0`.

| # | slug | bic | bic source | evidence |
|---|------|-----|------------|----------|
| 1 | `abn-amro` | ABNANL2A | profile: abn-amro.yaml | live pods |
| 2 | `absa-uganda` | candidate: ABSAUGKX | public BIC dir — confirm | live pods |
| 3 | `african-bank` * | AFRCZAJJ | registry slug `africanbank` (mismatch §B.1) | live pods; covers registered BIC under wrong slug |
| 4 | `anz` | ANZBAU3M | profile: anz.yaml | live pods |
| 5 | `bank-of-america` | BOFAUS3N | profile: bank-of-america.yaml | live pods |
| 6 | `bank-of-china` | BKCHCNBJ | profile: bank-of-china.yaml | live pods |
| 7 | `bank-of-uganda` | candidate: UGBAUGKA | public BIC dir — confirm | live pods |
| 8 | `barclays` | BARCGB22 | profile: barclays.yaml | live pods |
| 9 | `bdo` | candidate: BNORPHMM | BDO Unibank — confirm entity/branch | live pods |
| 10 | `bny-mellon` | candidate: IRVTUS3N | BNY Mellon — confirm | live pods |
| 11 | `canada` † | UNKNOWN | — **ambiguous country slug, §C** | live pods, partial footprint |
| 12 | `cbza` † | UNKNOWN | collides with TymeBank BIC CBZAZAJJ — **§C** | live pods, partial footprint |
| 13 | `citibank-uganda` | candidate: CITIUGKX | public BIC dir — confirm | live pods |
| 14 | `commonwealth-bank` | CTBAAU2S | profile: commonwealth.yaml | live pods |
| 15 | `deutsche-bank` | DEUTDEFF | profile: deutsche-bank.yaml | live pods |
| 16 | `dfcu-uganda` | candidate: DFCUUGKA | public BIC dir — confirm | live pods |
| 17 | `discovery` | candidate: DISCZAJJ | Discovery Bank — confirm | live pods |
| 18 | `emirates-nbd` | EBILAEAD | profile: emirates-nbd.yaml | live pods |
| 19 | `eml-mutual` | UNKNOWN | entity unverified — **§C** | live pods |
| 20 | `equity-uganda` | candidate: EQBLUGKA | public BIC dir — confirm | live pods |
| 21 | `fnb-bank` † | FIRNZAJJ | slug-variant of registered `fnb` — **§B.2** | live pods, partial footprint |
| 22 | `grindrod` | candidate: GRIDZAJJ | Grindrod Bank — confirm | live pods |
| 23 | `hsbc-hong-kong` | candidate: HSBCHKHH | HSBC HK — confirm | live pods |
| 24 | `hsbc-uk` | HBUKGB4B | profile: hsbc-uk.yaml | live pods |
| 25 | `ing` | INGBNL2A | profile: ing.yaml | live pods |
| 26 | `jpm` † | CHASUS33 | slug-variant of `jpmorgan` — **§B.2** | live pods, partial footprint |
| 27 | `jpmorgan` | CHASUS33 | profile: jpmorgan.yaml | live pods |
| 28 | `lloyds` | LOYDGB2L | profile: lloyds.yaml | live pods |
| 29 | `mercantile` | candidate: MCRBZAJJ | Mercantile Bank (ZA) — confirm | live pods |
| 30 | `metrobank` | UNKNOWN | Metro Bank UK (MYMBGB2L) vs Metrobank PH (MBTCPHMM) — **§C** | live pods |
| 31 | `mizuho` | MHCBJPJT | profile: mizuho.yaml | live pods |
| 32 | `mufg` | BOTKJPJT | profile: mufg.yaml | live pods |
| 33 | `postbank` | UNKNOWN | Postbank SA vs Deutsche Postbank (PBNKDEFF) — **§C** | live pods |
| 34 | `rabobank` | RABONL2U | profile: rabobank.yaml | live pods |
| 35 | `rbc` | ROYCCAT2 | profile: rbc.yaml | live pods |
| 36 | `sasfin` | candidate: SASFZAJJ | Sasfin Bank — confirm | live pods |
| 37 | `sbsa` † | SBZAZAJJ | slug-variant of registered `standardbank` — **§B.2** | live pods, partial footprint |
| 38 | `smbc` | candidate: SMBCJPJT | SMBC — confirm | live pods |
| 39 | `stanbic-uganda` | candidate: SBICUGKX | public BIC dir — confirm | live pods |
| 40 | `standardchartered` | SCBLGB2L | profile: standard-chartered.yaml | live pods |
| 41 | `stanlib` | UNKNOWN | asset manager — may not need a rail row — **§C** | live pods |
| 42 | `td-bank` | TDOMCATT | profile: td-bank.yaml | live pods |
| 43 | `truist` | candidate: BRBTUS33 | Truist (BB&T heritage) — confirm | live pods |
| 44 | `uae` † | UNKNOWN | — **ambiguous country slug, §C** | live pods, partial footprint |
| 45 | `ubank` | UNKNOWN | ubank (ex-Teba) BIC unverified — **§C** | live pods |
| 46 | `ubs` | UBSWCHZH | profile: ubs.yaml | live pods |
| 47 | `usa` † | UNKNOWN | — **ambiguous country slug, §C** | live pods, partial footprint |
| 48 | `usintl` † | UNKNOWN | — **ambiguous, §C** | live pods, partial footprint |
| 49 | `wells-fargo` | WFBIUS6S | profile: wells-fargo.yaml | live pods |
| 50 | `westpac` | candidate: WPACAU2S | Westpac — confirm | live pods |
| 51 | `wise` † | TRWIGB22 | profile: wise.yaml | live pods, partial footprint |
| 52 | `zerobank` * | ZERBZAJJ | registry slug `bankzero` (mismatch §B.1); **profile bank-zero.yaml says ZERMZAJJ — reconcile before insert** | live pods (sync-worker only, no edge/agent) |
| 53 | `zkb` † | ZKBKCHZZ | profile: zurich-kantonalbank.yaml | live pods, partial footprint |

---

## B. Slug-convention mismatches — owner decision required

### B.1 Deployed under a different name than the registry row

| Registry slug | Deployed slug | BIC | Requested action |
|---|---|---|---|
| `africanbank` | `african-bank` | AFRCZAJJ | **Decide one convention.** Either (a) rename registry `node_id`s to the `african-bank` slug via rails-provisioning, or (b) register an alias mapping `african-bank`→`africanbank` in the delivery-scope lookup. Do **not** insert duplicate rows for both slugs. |
| `bankzero` | `zerobank` | ZERBZAJJ | Same decision. Additional facts: `zerobank` has only a sync-worker (no edge/agent pair), and `config/banks/bank-zero.yaml` records `swiftCode: ZERMZAJJ` — the profile BIC and registry BIC disagree; reconcile before any insert. |

### B.2 Deployed slug-variants of already-registered BICs

| Deployed slug | Registered BIC | Registered slug | Note |
|---|---|---|---|
| `fnb-bank` † | FIRNZAJJ | `fnb` | Partial footprint; likely a second deployment of the same bank. Register an alias or retire — do not duplicate FIRNZAJJ rows. |
| `jpm` † | CHASUS33 | `jpmorgan` | Same; alias or retire. |
| `sbsa` † | SBZAZAJJ | `standardbank` | SBSA = Standard Bank South Africa abbreviation; alias or retire. SBZAZAJJ is also the canary leg for `production_enabled` — keep its row set clean. |

---

## C. Ambiguous / unresolvable slugs — hold pending owner decision

| Slug | Problem | Options for owner |
|---|---|---|
| `goldmansachs` | **Registered (3 rows, GSLTUS33) but zero pods.** Note: `config/banks/goldman-sachs.yaml` records `GOLDUS33` — registry/profile BICs disagree too. | Deploy pods to honour the rows, or retire the rows via rails-provisioning. Reconcile GSLTUS33 vs GOLDUS33. |
| `capitec-biz` | **Registered (sub-entity rows, CABLZAJJ) but no `*-biz` pods.** | Confirm whether `capitec` deployments cover the biz entity; if so retire rows, else deploy `capitec-biz` workloads. |
| `canada` † | Country slug — which institution? (RBC `rbc` already listed separately) | Identify the bank + BIC, or retire the deployment. |
| `uae` † | Country slug — which institution? (`emirates-nbd` already listed) | Identify the bank + BIC, or retire. |
| `usa` † | Country slug — which institution? | Identify the bank + BIC, or retire. |
| `usintl` † | Possibly a US international/correspondent umbrella slug | Identify the bank + BIC, or retire. |
| `cbza` † | BIC CBZAZAJJ belongs to TymeBank per `config/banks/tyme-bank.yaml`; `cbza` could be CBZ Bank (Zimbabwe) or a TymeBank variant | Confirm entity; if TymeBank, treat as slug-variant under §B.2. |
| `metrobank` | Metro Bank UK (MYMBGB2L) vs Metropolitan Bank & Trust PH (MBTCPHMM) | Confirm entity + BIC. |
| `postbank` | Postbank SA (settles via SBZAZAJJ) vs Deutsche Postbank (PBNKDEFF) | Confirm entity + BIC. |
| `eml-mutual` | Entity not verified | Confirm legal name + BIC. |
| `ubank` | ubank (ex-Teba Bank, ZA) BIC unverified | Confirm BIC. |
| `stanlib` | Asset manager, not a payment bank — may legitimately have no BIC | Confirm whether a `bank_agent_node` row is even appropriate. |

---

## D. New-bank requests from this onboarding pack

Not in the deployed-53 census — requested as part of the two new runbooks.
Same row shape and invariants as §A.

| Slug | BIC | Bank | Namespace | Runbook | Evidence |
|---|---|---|---|---|---|
| `sdsbszmb` | SDSBSZMB | Eswatini Development and Savings Bank (Swazi Bank) — beneficiary bank for outstanding SZL legs PAY-20261002-113D8D247FA6 / -797A94675BF9 | `bank-sdsbszmb` (to create) | RB-ONBOARD-SDSBSZMB-001 | `config/banks/sdsbszmb-swazi-bank.yaml`; szl-bank-ack-diagnostic report |
| `sbswszmb` | SBSWSZMB | SBS Bank Eswatini | `bank-sbswszmb` (exists, **empty**) | RB-ACTIVATE-SBSWSZMB-001 | `config/banks/sbs-eswatini.yaml`; drift report remediation item 4 |
| `cbetetaa` | CBETETAA | Commercial Bank of Ethiopia | `bank-cbetetaa` (to create) | onboarding runbook TBD | `config/banks/cbe-ethiopia.yaml`; ISO 9362 BIC dir entry |

## E. Execution order (recommended)

1. **Owner decisions first** — resolve §B and §C before inserting anything;
   ambiguous rows pollute delivery scope.
2. **Profile-verified slugs** (§A rows with `profile:` evidence) — lowest risk.
3. **Candidate-BIC slugs** — after owner confirms each BIC.
4. **SDSBSZMB + SBSWSZMB** — after the namespaces/agents exist (the two
   runbooks), since registry rows asserting nodes that don't exist is exactly
   the drift this pack removes.
5. **Nothing flips `production_enabled`** until per-bank shadow verification —
   SBZAZAJJ canary first, per the drift report fleet flag.
