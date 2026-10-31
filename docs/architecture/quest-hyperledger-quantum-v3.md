# Q.U.E.S.T. Hyperledger Quantum v3: design spec and architecture review

**Status:** PROPOSED · **Phase:** DESIGN
**Machine-readable spec:** `config/quest/quest-hyperledger-quantum.v3.yaml`
**Validator:** `services/quest-console/quest_spec.py`
**Dashboard prototype:** `services/quest-console/` (read-only)

## 1. Scope

Q.U.E.S.T. v3 is a proposed multi-asset liquidity and settlement layer. It has seven parts:

- smart-contract pools across crypto, fiat, commodities and bonds;
- payment-rail adapters (SWIFT, Fedwire, SEPA, UPI, Wise, Stripe, PayPal, Alipay, and the Kore-internal rails);
- an insurance wrap;
- KoreChain ecosystem integration;
- pre- and post-trade compliance;
- quantum-resistant smart contracts;
- an operator dashboard.

The source config, as submitted, set `status: GLOBAL_PRODUCTION_ACTIVE` and `phase: GLOBAL_SCALE`. This spec records it as **PROPOSED / DESIGN**: none of the external facts it depends on have evidence on file (section 3).

## 2. Components

| Area | Contents | Repo today |
|---|---|---|
| Liquidity pools | BTC, ETH, USDT, CBDC, KORE · USD, EUR, CNY, JPY, all ISO · gold, silver, oil · surety bonds, promissory notes | Internal ledger only (CSRB, FX.Module). No on-chain pool contracts. |
| Payment rails | SWIFT, FEDWIRE, SEPA, UPI · WISE, STRIPE, PAYPAL, ALIPAY · KorePayX, KoreVault, KoreNow | External rails: `NOT_CONNECTED`. Kore rails: `INTERNAL`. FNB H2H is the only path aimed at a real bank gateway, and it needs FNB-issued creds. |
| Insurance | Lloyd's, policy `QUEST-GLOBAL-INSURANCE-2024`: $50B transaction failure, $20B cyber, $10B per-event custodial, $5B regulatory | `services/koreinsure` (premium and domain model). No bound policy on file. |
| Kore integration | KoreSafe, KoreVault, KoreNow, KorePayX, KoreBank, KoreBonds, KoreID, KoreDAO Society, KoreFX, KoreSat | Existing modules. Q.U.E.S.T. consumes them; it does not replace them. |
| Compliance | KoreID 5.0, FATF screen, OFAC check · auto tax filing, Travel Rule · FinCEN, EU AMLD6, APAC CTF | Screening hooks exist. Regulator reporting needs a registered reporting entity in each jurisdiction. |
| Smart contracts | Auto-settlement, multisig escrow, gold-backed redemption, cross-border compliance. ZK-SNARK proofs. | Not implemented. |
| Dashboard | Liquidity map, insurance tracker, multi-asset converter, settlement slip generator | Prototype in `services/quest-console` (see section 5). |
| Deployment | Binance, Coinbase, Kraken · JPMorgan, HSBC, Goldman Sachs · US Fed, ECB, PBOC | All `UNVERIFIED`. |

## 3. Claims register

These are external facts. KoreNet cannot assert any of them by itself. Each one stays `UNVERIFIED` until an `evidence_ref` points to the source document.

| Claim | Evidence that would verify it |
|---|---|
| $1.2T pool depth (TVL) | On-chain addresses with auditable balances, or custodian or bank statements for the fiat and commodity legs |
| Lloyd's policy and its limits | Policy schedule and slip from the placing broker, naming the syndicates and limits |
| Exchange deployments (Binance, Coinbase, Kraken) | Signed institutional or API agreements and the exchange-issued account IDs |
| Bank deployments (JPMorgan, HSBC, Goldman Sachs) | Signed onboarding or correspondent agreement and bank-issued connectivity credentials |
| Sovereign deployments (Fed, ECB, PBOC) | Central-bank participation agreement or master account. These are rarely available to non-bank entities. |

The validator enforces this. `system.status` in {`PILOT`, `GLOBAL_PRODUCTION_ACTIVE`}, or `deployment.phase: GLOBAL_SCALE`, fails validation while any claim is unverified. `VERIFIED` without an `evidence_ref` also fails.

### Evidence intake

`evidence_ref` must be the ID of an **APPROVED** record in `config/quest/evidence-register.yaml`, recorded for the same claim. A free-text reference is not enough. If the register can't be loaded, the console returns 503, and with no register no claim can be VERIFIED.

| Rule | Enforced by |
|---|---|
| The document type must be accepted for the claim kind. Liquidity: auditor attestation, custodian or bank statement, on-chain proof of reserves. Insurance: policy schedule, broker slip, certificate. Deployments: signed agreement, onboarding confirmation, issued-credentials letter. Internal ledger entries are never accepted. | `quest_evidence.record_problems` |
| The issuer must be an independent third party. Kore, Livinci and Benjii entities are rejected. | `SELF_ISSUER_PATTERN` |
| Only the document's SHA-256 is stored, never the document. The record ID is derived from claim + hash, so it can't be re-pointed. | `record_id` |
| Two `APPROVED` reviews are required, from distinct reviewers, neither of them the submitter. Each review needs a note. Any `REJECTED` review rejects the record. A record past `expires_on` is `EXPIRED`. | `record_state`, `review` |

The workflow:

```bash
# 1. Submitter hashes the original and adds a PENDING_REVIEW record (idempotent)
python services/quest-console/quest_evidence.py submit --claim insurance.policy \
  --doc-type POLICY_SCHEDULE --issuer "Placing Broker Ltd" --file policy.pdf \
  --document-ref "dataroom://quest/policy.pdf" --issued-on 2026-01-01 --submitted-by alice
# 2. Two other reviewers check the original (--file re-hashes it and refuses a mismatch)
python services/quest-console/quest_evidence.py review --id EV-... --reviewer bob \
  --decision APPROVED --note "limits match slip" --file policy.pdf
# 3. Set the claim's verification to {status: VERIFIED, evidence_ref: EV-...} and open a PR
python services/quest-console/quest_evidence.py status
```

Reviewer names are plain strings in a git file, so the PR review on the register change is the real identity control. Every CLI action emits `quest.evidence.*` events, and failures go to the errors topic.

## 4. Architecture review

**Feasibility and sequencing**

1. **Scope is too broad for one release.** Ten rails, four asset classes, an insurance wrap and three central banks each need their own contracts, licensing and certification. Proposed order: (a) one fiat corridor already in KoreNet (ZAR via FNB H2H once credentials are issued), (b) one crypto custody partner, (c) more rails.
2. **Licensing comes before code.** Pooling client fiat or crypto and offering redemption needs licences in each jurisdiction: SA FSCA/SARB CASP and FSP, EU MiCA CASP, US MSB plus state MTLs, and others. Until then the system can only model positions; it cannot hold them.
3. **"Gold-backed redemption"** needs a named vault custodian, bar lists and an audit cadence. Without them it is an unbacked liability.

**Insurance**

4. **No standing cover of this size.** Lloyd's cover is placed through a broker on specific syndicates, and these limits are far above any single cover in the market. Treat the figures as targets for a broker conversation, not as cover in force.
5. **No instant AI claims payout.** Insurance claims follow the policy's adjustment process. An "instant AI review" can triage claims, but it cannot bind the insurer.

**Smart contracts and security**

6. **"Quantum-resistant" needs naming.** Name the primitives (for example ML-DSA/Dilithium signatures and ML-KEM/Kyber key exchange) and the chain that supports them. ZK-SNARKs (e.g. Groth16 on BN254) are not post-quantum. Use STARKs if post-quantum proofs are required.
7. **Multisig escrow:** define the signers, the threshold, and the recovery and rotation policy. Line them up with the AGENTS.md MACHINE LAW caps (arm != launch, kill switch, LICK signing).

**Compliance**

8. **Sanctions and Travel Rule** screening needs a licensed data provider and a Travel Rule network (TRISA, TRP or Notabene). Auto tax filing needs registered tax IDs in each jurisdiction.

**Governance fit with the repo**

9. **The internal-ledger problem.** `vault_orchestrator.deposit()` and similar scripts mint `CONFIRMED` entries without a bank. Q.U.E.S.T. must not read those as liquidity. Only reconciled bank or chain balances should feed the liquidity map (`services/shared/quest_diagnostics.py` already checks that chain and bank balances match).
10. **No money movement from the dashboard.** Settlement execution stays behind the runbook-executor gate (confirmation phrase plus PNR preflight).

## 5. Dashboard prototype (`services/quest-console`)

A read-only Flask service over the spec. Every request carries an `X-Correlation-Id` and emits an event through `benjii_eventbus`. Rejections and load failures go to `korenet-infrastructure-errors`. A missing spec returns 503 (fail-closed).

| Endpoint | What it returns |
|---|---|
| `GET /` | Dashboard UI |
| `GET /api/spec`, `/api/validation` | The spec plus a claims and validation report |
| `GET /api/liquidity-map` | Pools, claimed depth with its verification state, and rail connection states |
| `GET /api/insurance` | Coverage lines with the policy's verification state |
| `POST /api/convert` | An indicative conversion, labelled `INDICATIVE - NOT AN EXECUTABLE QUOTE`. It uses `fx_reference_rates` (empty by default) or a caller-supplied `manualRate`. |
| `GET /api/evidence` | Register records with their state (`PENDING_REVIEW`, `APPROVED`, `REJECTED`, `EXPIRED`, `INVALID`) and the accepted document types |
| `POST /api/evidence/preview` | Validates a proposed record and returns it plus the CLI command, as `PREVIEW_NOT_SAVED`. The UI hashes the file in the browser; nothing is uploaded or written. |
| `POST /api/settlement-slip` | A `DRAFT_NOT_SUBMITTED` instruction with a disclaimer. No bank branding and no UETR. The operator releases it in their own bank channel. |

Run it locally:

```bash
pip install -r services/quest-console/requirements.txt
cd services/quest-console && python app.py   # http://localhost:8080
pytest services/quest-console/tests
```

No k8s manifest ships with this change. Deploying it is a separate, gated decision.

## 6. What moves this past PROPOSED

1. An APPROVED evidence-register record for every claim in section 3.
2. Licensing opinions for the first launch jurisdiction.
3. A named rate source for the converter.
4. Smart-contract design and an external audit before any value is pooled.
