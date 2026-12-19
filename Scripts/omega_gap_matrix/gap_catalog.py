#!/usr/bin/env python3

"""OMEGA GAP MATRIX — curated, evidence-linked gap catalogue.

Every entry is traceable to a file that exists in this repository or to a
previously recorded, independently re-verifiable finding. Entries that were
remediated are retained with ``state="CLOSED"`` so the matrix records the
correction rather than quietly dropping it.

Field contract
--------------
id            stable gap identifier
title         one-line statement of the gap
families      family ids from discover.FAMILIES
severity      P0 | P1 | P2 | P3 | P4
state         OPEN | PARTIAL | CLOSED
claim         what is TRUE (never what is assumed)
evidence      repository paths / measured facts supporting the claim
impact        why it matters
tierCap       highest tier the affected families may reach while this is open
mode          brownfield action: REUSE|EXTEND|REFACTOR|REPAIR|INTEGRATE|MIGRATE|DEPRECATE|REPLACE|CREATE
wave          0..7 parallel execution wave
blockedBy     gap ids that must land first
complexity    LOW | MEDIUM | HIGH | VERY_HIGH
risk          risk of performing the remediation itself
validation    how completion is proven
owner         HUMAN | ENGINEERING | OPERATOR | EXTERNAL  (who can actually close it)
"""


from __future__ import annotations

GAPS: list[dict] = [
    # =====================================================================
    # P0 — CRITICAL. Each of these alone prevents OMEGA FINAL.
    # =====================================================================
    {
        "id": "G-P0-001",
        "title": "Class-level [AllowAnonymous] on 79 API controllers, including bank, ledger and credit surfaces",
        "families": ["F02", "F11", "F59", "F70", "F90"],
        "severity": "P0",
        "state": "PARTIAL",
        "claim": "79 of 471 controller files in KoreNet.API/Controllers carry a class-level [AllowAnonymous]; "
        "1,679 [AllowAnonymous] occurrences exist across 397 controller files. Settlement reporting and "
        "Investec payment/auth endpoints were individually fixed; the class of defect was not.",
        "evidence": [
            "KoreNet.API/Controllers/ (471 files; measured 2026-09-05 by Scripts/omega_gap_matrix/verify_p0_claims.py)",
            "KoreNet.API/Controllers/ApiCompatibilityController.cs, ApoController.cs, BankConnectorController.cs, "
            "BankOfAmericaController.cs, BankProxyController.cs, BofaTreasuryJournalStubController.cs, "
            "BondPortalController.cs, CoreLedgerDepositController.cs (class-level, sampled)",
            "KoreNet.API/Controllers/SettlementReportingController.cs — previously anonymous, now [Authorize]",
            "KoreNet.API/Controllers/InvestecOpenBankingController.cs — /auth + /payments previously anonymous",
        ],
        "impact": "An unauthenticated caller reaching a bank-connector or ledger-deposit surface is an "
        "uncontrolled financial execution path. The same shape already produced a chained "
        "anonymous-auth -> anonymous-payment defect on the Investec controller.",
        "tierCap": 2,
        "mode": "REPAIR",
        "wave": 1,
        "blockedBy": [],
        "complexity": "HIGH",
        "risk": "Blanket authorization changes can break out-of-repo consumers. Requires per-controller "
        "posture decision, not a mechanical sweep.",
        "validation": [
            "Automated test asserting zero class-level [AllowAnonymous] outside an explicit reviewed allow-list",
            "Per-controller posture record (public-by-design vs must-authenticate) committed to the repo",
            "Live probe of each formerly anonymous route returning 401 without credentials",
        ],
        "owner": "ENGINEERING",
    },
    {
        "id": "G-P0-002",
        "title": "Production JWT signing secret carried as plaintext env on live workloads",
        "families": ["F11", "F70", "F72"],
        "severity": "P0",
        "state": "OPEN",
        "claim": "A single JWT signing literal is exposed as a plaintext env value on 15 workloads and duplicated "
        "across 36 Secret keys in 10+ namespaces. Reading a pod spec is sufficient to mint valid tokens "
        "for the production API.",
        "evidence": [
            "Recorded finding: CRITICAL-jwt-signing-secret-plaintext-and-duplicate-crons (measured 2026-08-14)",
            "default/korenet-api carries KORENET_JWT_SECRET as plaintext env AND via korenet-secrets refs",
            "korenet_infrastructure/api/app.py — KORENET_JWT_SECRET is the signing var",
        ],
        "impact": "Authentication bypass for the production API. Secret-store indirection provides no protection "
        "while the same value is in the pod spec.",
        "tierCap": 2,
        "mode": "REPAIR",
        "wave": 1,
        "blockedBy": [],
        "complexity": "HIGH",
        "risk": "Rotation invalidates all live sessions across 15 workloads and 36 secret keys; must be a planned, "
        "gated, coordinated operation, not an ad-hoc secret update.",
        "validation": [
            "Zero plaintext signing-secret env values in any workload spec (and in the manifests that produce them)",
            "Single Key Vault-backed source with Workload Identity projection",
            "Old token rejected / new token accepted, verified by an operator",
        ],
        "owner": "OPERATOR",
    },
    {
        "id": "G-P0-003",
        "title": "50 live workloads serve a fabricated HTTP 200 health response on every path",
        "families": ["F76", "F77", "F02"],
        "severity": "P0",
        "state": "PARTIAL",
        "claim": 'Deployments run a base64 socket responder that answers every request with 200 {"status":"ok"} '
        "without reading the path. 50 pure spoofers plus 2 mixed. 18 with genuinely no implementation were "
        "converted to an honest 503; the remainder were not.",
        "evidence": [
            "Recorded finding: CRITICAL-fake-health-responder-52-workloads (proof by port-forward, 2026-07-28)",
            "_scan_health_spoof.py, _health_spoof_report.json, _spoof_blast_radius.py (repo root)",
            "charts/balkc-ledger/Dockerfile, charts/carbon-credits/Dockerfile — `|| true` stub-image factory",
            "Remediated example: korenet-ledgertruth now serves 48 real routes (2026-09-03)",
        ],
        "impact": "Every uptime, SLA and monitoring signal derived from these workloads is meaningless. "
        "Any go-live readiness verdict computed from them is unsound.",
        "tierCap": 3,
        "mode": "REPAIR",
        "wave": 0,
        "blockedBy": [],
        "complexity": "HIGH",
        "risk": "44 of these are on live public hostnames. Blanket removal is a multi-host outage, not a cleanup.",
        "validation": [
            "Zero deployments with a `command:` socket-responder payload",
            "Each host returns a distinguishable response for /health vs an unknown path",
            "Readiness probes present and meaningful on every de-spoofed workload",
        ],
        "owner": "ENGINEERING",
    },
    {
        "id": "G-P0-004",
        "title": "jpm-callback.korenet.cloud exposes no HTTP callback endpoint, and stored callbacks expire after 30 days",
        "families": ["F59", "F60", "F64", "F92"],
        "severity": "P0",
        "state": "OPEN",
        "claim": 'The originally recorded defect — a fake responder returning 200 {"status":"ok"} on every path '
        "while discarding the body — is no longer present. default/kore-jpm-callback-unifier runs the real "
        "ASP.NET Core service (image jwt-failclosed-20260731-1551, 3/3 ready) behind a zero-trust ingress "
        "auth-url, and every unauthenticated path now returns 401 from nginx. Two defects remain. First, the "
        "service defines no HTTP POST route at all: Program.cs calls MapControllers() but the project has no "
        'controllers and no MapPost, so the only HTTP surface is MapGet("/"), /health and Swagger. An '
        "authenticated POST to /api/v1/callback reaches a 404, not a handler; inbound callbacks are accepted "
        "only over gRPC. Second, CallbackUnifierService.SaveCallbackAsync writes to Redis with "
        "TimeSpan.FromDays(30) and to no durable store, so a counterparty bank's record of a payment or "
        "settlement is deleted by design 30 days after receipt.",
        "evidence": [
            "KoreNet.JPM.Totality/kore-jpm-callback-unifier — no Controllers directory; no MapPost or HttpPost anywhere in the project",
            "kore-jpm-callback-unifier/Services/CallbackUnifierService.cs:258-261 — StringSetAsync with a 30-day TTL is the only persistence",
            "Live ns=default: image jwt-failclosed-20260731-1551, ASP.NET Core request logs, ingress auth-url to korenet-api zero-trust validate; GET / and GET /health both return nginx 401",
            "Duplicate ingress on the same public host in ns=korenet declares backend-protocol=HTTP but targets port 50051 (gRPC), which can serve neither protocol correctly",
            "KoreNet.JPM.Totality/helm/kore-jpm-callback-unifier/values.yaml — the chart's own ingress sets backend-protocol GRPC on grpcPort 50051, matching neither live ingress",
        ],
        "impact": "A counterparty bank posting a payment or settlement callback over HTTPS reaches a service with no "
        "route to receive it. Callbacks that do arrive over gRPC are retained for 30 days and then removed, "
        "so the evidence of what the bank told us expires well inside any financial retention obligation.",
        "tierCap": 2,
        # The callback-receiving capability exists over gRPC; the HTTP binding and durable
        # persistence are the incomplete parts, which makes this EXTEND rather than CREATE.
        "mode": "EXTEND",
        "wave": 0,
        "blockedBy": ["G-P0-003"],
        "complexity": "MEDIUM",
        "risk": "Blocked on a fact that is not in the repository: the protocol, path and payload JPMorgan actually "
        "posts. Building an HTTP endpoint without the counterparty integration specification would be "
        "inventing the contract. Confirm whether the bank was ever intended to call gRPC, or whether an HTTP "
        "endpoint was assumed and never written, before any code is added. Changing the ingress or deploying "
        "a callback processor is a change to an external counterparty path.",
        "validation": [
            "Callback payload persisted to a durable store with a retention period set by policy, not a 30-day cache TTL",
            "Callback retrievable by correlation id after the cache would have expired",
            "Malformed payload dead-lettered, never 200-ACKed",
            "Counterparty-visible acknowledgement matches internal persistence",
            "Exactly one ingress claims jpm-callback.korenet.cloud, and its backend-protocol matches the port it targets",
        ],
        "owner": "ENGINEERING",
    },
    {
        "id": "G-P0-005",
        "title": "settlement.payment and settlement.bank_ack have no producer — zero rows ever written",
        "families": ["F64", "F65", "F91"],
        "severity": "P0",
        "state": "PARTIAL",
        "claim": "Both tables exist with DbSets on FabricDbContext and hold 0 rows. The FNB ack store was moved to "
        "the ledger; the Standard Bank twin remains an in-memory ConcurrentDictionary.",
        "evidence": [
            "Recorded finding: settlement-payment-tables-empty-no-producer (verified live 2026-09-04)",
            "FnbIso20022LedgerAckStore (writes settlement.payment + bank_ack)",
            "StandardBankIso20022AckStore — still ConcurrentDictionary",
        ],
        "impact": "Acknowledgements do not survive a pod restart and are invisible outside KoreNet.API. "
        "The reconciler reporting scanned:0 is correct behaviour against an empty table, not a bug.",
        "tierCap": 3,
        "mode": "EXTEND",
        "wave": 2,
        "blockedBy": [],
        "complexity": "MEDIUM",
        "risk": "Ack rows for unknown UETRs must create a payment row in ACK_RECEIVED_UNMATCHED rather than "
        "being discarded; discarding an ack is worse than the current gap.",
        "validation": [
            "Standard Bank ack persisted to settlement.bank_ack with an FK-valid payment row",
            "Ack survives pod restart and is queryable via the reconciler",
            "Unmatched ack produces ACK_RECEIVED_UNMATCHED, never a silent drop",
        ],
        "owner": "ENGINEERING",
    },
    {
        "id": "G-P0-006",
        "title": "nostro_accounts balances are seeded placeholders presented as reconciled",
        "families": ["F66", "F38", "F65", "F91"],
        "severity": "P0",
        "state": "OPEN",
        "claim": "Of 408 nostro rows, 374 carry placeholder account numbers that encode their own balance "
        "(WF-SPV-40B-USD-001): 270 hyphenated labels and 104 that embed a magnitude. Only 34 rows carry "
        "a bank-shaped all-digit account number. is_reconciled=true on ALL 408 rows, including those 34 "
        "- not 396 as previously recorded - while settlement.inward_statement_entries, the table that "
        "would justify the flag, holds zero rows. The 408 rows share only 148 distinct account numbers, "
        "up to 9 copies each, every copy carrying the full balance: summing current_balance returns "
        "5,415,425,507,000 against 1,683,825,507,000 once duplicate account_number+currency pairs are "
        "collapsed, an inflation of 3.22x before considering that the sum spans 12 currencies as though "
        "they were one unit. current_balance is double precision, so the figure is a float regardless.",
        "evidence": [
            "Recorded finding: nostro-balances-are-seeded-placeholders (verified live 2026-09-05, korenet_fabric)",
            "Tools/seed_nostro_and_payments.py — the seeding source",
            "config/accounts/_bank_accounts_*.yaml — 6 files carry `treasury_stub: confirm account with bank ops` "
            "(verified present 2026-09-05)",
            "Live re-measure 2026-09-07: 408 rows, 408 is_reconciled=true, 148 distinct account_number, max 9 "
            "copies of one number, naive/deduped balance ratio 3.22, 12 distinct currencies, "
            "current_balance typed double precision",
        ],
        "impact": "Any dashboard, SITREP or liquidity view summing nostro current_balance reports fiction and "
        "overstates by 3.22x from duplicates alone, before the cross-currency addition and the float "
        "type. A payment sourced from such a row has no funding.",
        "tierCap": 2,
        "mode": "REPAIR",
        "wave": 2,
        "blockedBy": ["G-P0-007"],
        "complexity": "MEDIUM",
        "risk": "Correcting the flag will drop reported liquidity to near zero; that is the correct outcome and "
        "must be communicated before it surprises a downstream consumer. is_reconciled cannot become "
        "derivable until a statement feed exists, so this depends on G-P0-007 rather than standing alone.",
        "validation": [
            "is_reconciled derivable only from a bank-originated statement line",
            "Placeholder-format account numbers rejected at write time",
            "Duplicate account numbers de-duplicated or explicitly modelled so sums cannot double-count",
            "Balances held as exact decimal rather than double precision",
            "No total presented across mixed currencies without conversion at a stated rate",
        ],
        "owner": "ENGINEERING",
    },
    {
        "id": "G-P0-007",
        "title": "The bank-statement store exists and is well modelled, but no bank channel has ever fed it",
        "families": ["F65", "F59", "F91"],
        "severity": "P0",
        "state": "OPEN",
        "claim": "The previously recorded claim - that no statement table exists - searched for BankStatements, "
        "BankTransactions, StatementLines and bank_statements and missed the tables that are there. "
        "settlement.inward_statements and settlement.inward_statement_entries exist across the 41-schema "
        "estate and are properly modelled: statement_reference, sequence_number, opening and closing "
        "balance with dates, raw_payload_hash and evidence_ref for provenance, and per-entry value_date "
        "vs entry_date, credit_debit, is_reversal, account_servicer_reference and uetr. Both hold ZERO "
        "rows. The conclusion therefore stands - every is_reconciled flag in the estate is self-asserted, "
        "including all 408 nostro rows - but the missing work is a bank feed, not a schema.",
        "evidence": [
            "Recorded finding: vault-balances-are-not-bank-funds (verified live 2026-09-04)",
            "korenet_infrastructure/banking_rails/bank_ledger_ingestion.py — ingestion is faithful but has no "
            "live source feeding it",
            "Live re-measure 2026-09-07: information_schema scan across all 41 non-system schemas returns exactly "
            "two statement tables, settlement.inward_statements and settlement.inward_statement_entries, both "
            "count(*) = 0",
        ],
        "impact": "Reconciliation is unattainable in practice while the statement store is empty, so no "
        "reconciliation flag anywhere in the estate is evidence-backed. The blocker is narrower than "
        "recorded: the modelling is done and the remaining work is connecting a real bank channel to it.",
        "tierCap": 2,
        "mode": "REPAIR",
        "wave": 2,
        "blockedBy": [],
        "complexity": "HIGH",
        "risk": "Populating the store from anything other than a bank-originated message would recreate the "
        "problem it exists to solve. raw_payload_hash and evidence_ref are the columns that make that "
        "detectable and must be populated from the received payload, never derived after the fact.",
        "validation": [
            "Statement lines ingested from a real bank channel with provenance (source, channel, message type)",
            "raw_payload_hash computed over the received payload, not over a reconstruction of it",
            "Reconciliation match rate reported against statement lines, not internal rows",
            "Zero reconciliation flags settable without a matching statement line",
        ],
        "owner": "ENGINEERING",
    },
    {
        "id": "G-P0-008",
        "title": "Vault balances (USD 3.77 quadrillion) are internal, stored twice, and the two copies disagree",
        "families": ["F05", "F38", "F39", "F91"],
        "severity": "P0",
        "state": "OPEN",
        "claim": 'Confirmed and understated. public."Vaults" holds USD 3,770,646,076,682,050 across 85 USD '
        "vaults - the 3.77 quadrillion figure is exact - plus EUR 2.03tn, ZAR 1.6tn and a USDT line of "
        "77.3tn that was not previously recorded. The balance is carried twice and the two copies "
        'disagree: "Vaults".Balance is double precision, "VaultBalances".AvailableBalance is numeric, '
        "and across the 85 USD vaults that pair on Id and Currency, 16 hold different values, totalling "
        "60,655,376,282 USD with a largest single divergence of 6,037,437,628. That is not float "
        "representation error at this magnitude, and it is not the one vault absent from "
        '"VaultBalances" - that vault holds zero. A snake_case twin public.vaults (143 rows) exists '
        'alongside public."Vaults" (821 rows). In linked_bank_accounts, of ZAR 1,500,567,000,000 '
        "linked, ZAR 1,500,000,000,000 - 99.96 percent - sits in the two rows whose linked_by is "
        "recorded literally as 'unknown'; every other ZAR row together accounts for 567,000,000. "
        "14 of the 20 rows carry is_reconciled=true while settlement.inward_statement_entries is empty.",
        "evidence": [
            "Recorded finding: vault-balances-are-not-bank-funds (measured 2026-09-04)",
            "deliverables/bank-onboarding/2026-08-26/SAMPLE_BANK_PERMISSION_VAULT_COMMON_ACCOUNT_SUBLEDGER_20260826.md "
            "§3-§9 — the estate's own document states a subledger must not establish an independent "
            "balance and confers no payment authority",
            'Live re-measure 2026-09-07: "Vaults" 821 rows / vaults 143 rows / "VaultBalances" 820 rows; '
            "USD sum 3,770,646,076,682,050 vs 3,770,585,421,305,768 across the two stores; 16 of 85 paired USD "
            "vaults disagree; linked_bank_accounts 20 rows, 14 is_reconciled, ZAR 1,500,000,000,000 of "
            "1,500,567,000,000 attributed to linked_by='unknown'",
        ],
        "impact": "Treating a vault row as spendable converts an internal ledger entry into a real payment "
        "instruction. Attribution is one-directional: bank money may be attributed to a vault; a vault "
        "row can never become bank money. Because the balance is stored twice and the copies disagree, "
        "there is additionally no single answer to what a vault is even asserted to hold.",
        "tierCap": 2,
        "mode": "REPAIR",
        "wave": 2,
        "blockedBy": ["G-P0-007"],
        "complexity": "HIGH",
        "risk": "Any UI or API that currently sums vault balances will change materially. Picking either store "
        "as authoritative silently rewrites 16 USD vault balances, so the divergence needs resolving "
        "per vault rather than by choosing a side.",
        "validation": [
            "Vault balance and bank-confirmed balance are separate, non-summable fields everywhere they surface",
            "No payment path can select a vault-only balance as a funding source",
            "Subledger constraints from the permission document enforced in code",
            "One store of record for a vault balance, held as exact decimal rather than double precision",
            "linked_by carries an accountable identity; 'unknown' rejected at write time",
        ],
        "owner": "ENGINEERING",
    },
    {
        "id": "G-P0-009",
        "title": "Payment/settlement state has no single source of truth (6+ divergent stores)",
        "families": ["F64", "F65", "F91", "F55"],
        "severity": "P0",
        "state": "PARTIAL",
        "claim": "1,184 distinct UETRs span settlement_transactions (1084), public.transactions (851), "
        "ledger_finality.transactions (844), rail_sync_ledger (507), transaction_legs (491) and "
        "payments_sa.transactions (234). Only 145 (12%) appear in all four populated txn stores; "
        "470 (40%) appear in exactly one. A read-only convergence reporter exists; no canonical "
        "store is enforced.",
        "evidence": [
            "Recorded finding: payments-source-of-truth-fragmentation (verified live 2026-07-20)",
            "korenet_infrastructure/reconciliation/payments_convergence.py — reporter only, no write-back",
            "korenet_infrastructure/services/ledger_fabric.py — in-memory dict, float money",
        ],
        "impact": "No store can answer 'what is the state of this payment'. Forty percent of payment records are "
        "orphaned in a single store.",
        "tierCap": 2,
        "mode": "REFACTOR",
        "wave": 2,
        "blockedBy": [],
        "complexity": "VERY_HIGH",
        "risk": "Selecting the money record-of-truth is an owner decision, not an engineering one.",
        "validation": [
            "Named canonical store with every other store projecting into or reconciling against it",
            "Orphan rate reported and trending to zero",
            "Drift published to korenet-settlement-errors with correlationId",
        ],
        "owner": "HUMAN",
    },
    {
        "id": "G-P0-010",
        "title": "Bank rail credentials are placeholders — only Standard Bank H2H is provisioned",
        "families": ["F59", "F60", "F86"],
        "severity": "P0",
        "state": "OPEN",
        "claim": "FNB-CLIENT-ID and FNB-CLIENT-SECRET are byte-identical to each other (10 chars, no digits, "
        "created 3s apart); Capitec's pair matches the same value. Standard Bank production Open Banking "
        "credentials are likewise identical. Only Standard Bank H2H has distinct, digit-bearing "
        "credentials (35 / 64 / 22).",
        "evidence": [
            "QUANTIFIED LIVE 2026-12-13 via the G-P0-012 audit stream (24h, koreconfigsa): 6.9M vault reads, of which only 1.9M (28%) succeed - 3.79M are 403 and 1.2M are 404. WELLSFARGO-ACH-API-KEY does not exist yet is requested 670k times/day (404 hot-loop by korenet-fleet-wi-10); CAPITEC-CLIENT-ID/SECRET/API-KEY/API-BASE-URL/SANDBOX-CLIENT-ID are requested ~166k times/day EACH by regional fleet identities (korenet-fleet-wi-australiaeast-01 891k, wus2-02 797k, wus2-01 693k, wi-13 565k, koreacentral-01 235k) and every one is 403 - the secrets the fleet hydrates either do not exist or the identities lack RBAC, so edge nodes retry-loop hydration continuously. The placeholder-credential finding is therefore not only a provisioning gap but an active cost/throttling noise source on the vault plane",
            "Recorded finding: fnb-rail-credentials-are-placeholders (verified 2026-09-04, hash comparison only)",
            "Recorded finding: standard-bank-rails-credential-state",
            "services/fnb-edge — returns 503 transportConfigured:false, which is correct fail-closed behaviour",
            "korenet_infrastructure/banking_rails/ — connectors fail-gate rather than fabricate",
        ],
        "impact": "No FNB or Capitec rail can authenticate. Presence of a secret name in Key Vault is not evidence "
        "of a usable rail. Wiring the placeholders in would turn an honest 503 into a false green.",
        "tierCap": 3,
        # REUSE, not REPAIR: the connectors are correct and already fail closed. The blocker is a
        # third-party credential issuance, carried by owner=EXTERNAL and EXT-001/EXT-002.
        "mode": "REUSE",
        "wave": 3,
        "blockedBy": [],
        "complexity": "LOW",
        "risk": "Generating a transport certificate without bank-side registration produces a false green: "
        "readiness passes while the TLS handshake still fails at the bank.",
        "validation": [
            "Credential-shape assertion in code: client id must not equal client secret",
            "Live authenticated call to the bank returning a bank-issued reference",
            "Rail marked live only after a bank-originated acknowledgement",
        ],
        "owner": "EXTERNAL",
    },
    {
        "id": "G-P0-011",
        "title": "No reachable issuing CA — the SuperAdmin Universal CA private key is not in the estate",
        "families": ["F72", "F70", "F75", "F73"],
        "severity": "P0",
        "state": "PARTIAL",
        "claim": "The CA private key for CN=KoreNet SuperAdmin Universal CA is absent from Key Vault, Kubernetes, "
        "cert-manager (no issuer has spec.ca), the working tree and git history. A replacement G3 CA was "
        "created and is Ready, but no ingress trusts it: G3 is not in the korenet-client-mtls bundle.",
        "evidence": [
            "Recorded finding: korenet-pki-no-reachable-issuing-ca (measured 2026-08-02)",
            "Infrastructure/k8s/pki/ — G3 bootstrap + CA clusterissuer, applied and Ready",
            "39 ingresses enforce auth-tls-verify-client:on against korenet-client-mtls",
        ],
        "impact": "No KoreNet mTLS certificate can be issued or revoked today. Revocation being impossible is the "
        "more serious half of this.",
        "tierCap": 3,
        "mode": "EXTEND",
        "wave": 1,
        "blockedBy": [],
        "complexity": "HIGH",
        "risk": "Appending G3 to the trust bundle grants any G3-issued certificate access to all 39 mTLS ingresses "
        "simultaneously — an authority grant, not a technical step.",
        "validation": [
            "Two-tier root/intermediate with the root non-exportable in KV Premium or a Managed HSM",
            "Documented, exercised revocation path",
            "Trust bundle carries the root so re-parenting the intermediate needs no bundle swap",
        ],
        "owner": "HUMAN",
    },
    {
        "id": "G-P0-012",
        "title": "Key Vault audit logging absent on all vaults",
        "families": ["F70", "F72", "F95", "F13"],
        "severity": "P0",
<<<<<<< origin/main
        "state": "CLOSED",
        "claim": "Closed 2026-12-12. All 28 Key Vaults (including the six per-bank edge vaults, koreconfigsa and "
        "both managed HSMs) carry the single canonical AuditEvent diagnostic setting "
        "'korenet-tenant-audit' streaming into the korenet-kv Log Analytics workspace, whose retention "
        "was raised from 30 to 365 days. Duplicate legacy streams (korenet-keyvault-audit on 27 vaults, "
        "KeyVaultLogging on 2) are retired. Ingestion is validated end-to-end: test secret reads appear "
        "in the workspace within minutes and the live stream carries ~67k SecretGet events per 15 minutes. "
        "The remediation surfaced two corrections to the original finding: a pre-existing audit pipeline "
        "into korenet-kv was live and near-real-time all along (the zero-coverage measurement was wrong "
        "because data-plane reads DO reach that workspace), and the purpose-built law-korenet-tenant-audit "
        "workspace in southafricanorth silently never ingested a single Key Vault event in six hours in "
        "either destination mode, so the canonical stream uses the proven workspace instead. Per owner "
        "instruction the AppServiceCertificateLock CanNotDelete locks on koreconfigsa and korenet-kv "
        "were removed to permit the fix; their configuration is preserved in the evidence file.",
=======
        "state": "OPEN",
        "claim": "az monitor diagnostic-settings list returns [] for all 21 Key Vaults in the subscription, "
        "including koreconfigsa (746 secrets, bank credentials) and the six per-bank edge vaults. "
        "55 Log Analytics workspaces exist; nothing was ever wired to them.",
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
        "evidence": [
            "docs/omega-gap-matrix/evidence/G-P0-012-keyvault-audit-final-20261212.json",
            "Infrastructure/keyvault-audit/enable-keyvault-audit.sh — idempotent apply + --verify mode",
        ],
<<<<<<< origin/main
        "impact": "The question 'which principal read this bank credential, and when' is now answerable with "
        "365-day retention. The audit data immediately showed five distinct principals reading "
        "koreconfigsa secrets 85k-230k times each per 3-hour window.",
=======
        "impact": "The question 'which principal read this bank credential, and when' cannot be answered. "
        "Data-plane secret reads are not in the Activity Log. This blocks any evidence-based decision "
        "to narrow a vault role assignment and contradicts the estate's own auditability doctrine.",
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
        "tierCap": 4,
        "mode": "CREATE",
        "wave": 1,
        "blockedBy": [],
        "complexity": "LOW",
        "risk": "Ingestion volume is high (~7M events/day); cost accrues in the korenet-kv workspace and should "
        "be reviewed by the owner. The two vault locks remain removed per the owner instruction.",
        "validation": [
            "AuditEvent diagnostic setting present on every vault, declared as IaC in-repo",
            "A test secret read appears in the workspace",
        ],
        "owner": "OPERATOR",
    },
    {
        "id": "G-P0-013",
        "title": "Leaked ops token still live under three unrotated key names",
        "families": ["F70", "F72", "F100"],
        "severity": "P0",
        "state": "OPEN",
        "claim": "The 64-char ops token that SENTINEL_BEARER was rotated away from was reused verbatim for "
        "JWT_BEARER (korenet-copilot), PnrEmergencyPayroll__ApiBearer (x3) and CRM_API_KEY (x2). "
        "SENTINEL_BEARER itself was rotated; the siblings were not.",
        "evidence": [
            "Recorded finding: pnr-ops-auth-leaked-token-shared-keys (verified by hash comparison 2026-08-02)",
            "_run_sovereign_stack.py — source literal scrubbed; value remains in git history",
        ],
        "impact": "The compromised token remains valid on the PNR/Sentinel ops auth path. Rotating one key name "
        "did not scrub the value.",
        "tierCap": 3,
        "mode": "REPAIR",
        "wave": 1,
        "blockedBy": [],
        "complexity": "LOW",
        "risk": "korenet-copilot/pnr-ops-auth[JWT_BEARER] must become a valid PNR JWT, not another opaque token, "
        "or the executor bootstrap rollout stays 401.",
        "validation": [
            "No two logical secrets share a value (hash comparison, values never printed)",
            "Old token rejected on the PNR endpoint",
        ],
        "owner": "OPERATOR",
    },
    {
        "id": "G-P0-014",
        "title": "Tenant welcome packs with credentials were downloadable without authentication",
        "families": ["F94", "F70", "F88"],
        "severity": "P0",
        "state": "PARTIAL",
        "claim": "GET /packs/{tenant_id}/download had no auth check and served a ZIP containing client_id, "
        "client_secret, an HS256 JWT secret, a minted bearer and a PFX passphrase. Log Analytics shows "
        "74 successful downloads from 73 distinct external IPs in a 7-day window across 10 tenants "
        "including a live partner and a central bank. A session-scoped fix exists locally; it is not deployed.",
        "evidence": [
            "Recorded finding: portal-packs-unauth-credential-exposure (2026-08-11)",
            "korenet_portal/app/main.py",
            "The referenced exposure evidence directory is NOT present in this working tree — `evidence/` "
            "exists but contains no pack-download-exposure folder. The Log Analytics query is the "
            "reproducible source; the exported evidence must be re-located or re-exported before it can "
            "be relied on for the counterparty notification.",
        ],
        "impact": "A leaked pack grants a full portal session as that tenant, reaching vault pairing, NCD issuance, "
        "settlements and secret rotation. An attacker could rotate the tenant's own secrets.",
        "tierCap": 2,
        "mode": "REPAIR",
        "wave": 0,
        "blockedBy": [],
        "complexity": "MEDIUM",
        "risk": "require_tenant is insufficient: current_tenant() falls back to the Host header, so a visitor to a "
        "tenant subdomain resolves as that tenant. Credential endpoints must check the session directly.",
        "validation": [
            "Anonymous download returns 404 (not 403, to prevent enumeration)",
            "All 151 pack credential sets rotated, not only the 10 confirmed downloaded",
            "Affected counterparties notified through the legal/compliance path",
        ],
        "owner": "HUMAN",
    },
    {
        "id": "G-P0-015",
        "title": "Committed private keys and credential material remain compromised in pushed history",
        "families": ["F70", "F72"],
        "severity": "P0",
        "state": "PARTIAL",
        "claim": "35 private keys (.key/.pfx/.p12) plus 9 .pem keys were committed and pushed. They have been "
        "untracked and .gitignore corrected, but untracking is not history removal and rotation has not "
        "been performed. A .b64 wrapper (shaun.pfx.b64) bypasses every key-material ignore pattern.",
        "evidence": [
            "Recorded finding: private-keys-committed-rotation-required",
            "korenet_portal/packs_meta/*/CREDENTIALS.txt — client_secret + HS256 JWT secret committed",
            "Detector: git ls-files '*.b64'",
            "PAN/CVV material (2026-12-13): 86 Luhn-valid PANs truncated to first6+last4 and 36 stored "
            "CVVs stripped across 50 files (PRs #9162-#9164); Scripts/audit_pan_card_data.py + "
            ".github/workflows/card-data-guard.yml now fail CI on any new card-context PAN; "
            "config/audit/pan-redaction-manifest.json records REMEDIATED status - git history "
            "and card rotation remain owner action",
            "Bank account numbers (2026-12-13): 54 truncated in 43 dead artifacts (#9165); 29 live "
            "config surfaces (config/accounts, config/vaults, deploy yaml, institutions.json, "
            "emea registry, one test) still carry load-bearing account numbers pending Key Vault "
            "reference migration - flagged for owner, not masked",
        ],
        "impact": "Every committed key is compromised regardless of the untracking. Mitigating factor: the five "
        "leaked superadmin certs are self-signed and chain to nothing in the live trust bundle, so they "
        "grant no mTLS access today.",
        "tierCap": 3,
        "mode": "REPAIR",
        "wave": 1,
        "blockedBy": ["G-P0-011"],
        "complexity": "HIGH",
        "risk": "History purge rewrites a shared branch and breaks every clone; force-push is human-coordinated only.",
        "validation": [
            "Every key rotated and reissued as a Key Vault secret surfaced via Workload Identity",
            "*.b64 added to .gitignore; git ls-files '*.b64' returns nothing sensitive",
            "BTC mainnet WIF assessed for funds, swept if funded, then rotated",
        ],
        "owner": "HUMAN",
    },
    {
        "id": "G-P0-016",
        "title": "Fabricated write endpoints assert financial outcomes while performing no work",
        "families": ["F94", "F10", "F58"],
        "severity": "P0",
        "state": "PARTIAL",
        "claim": "Earlier audits found fabricated financial success responses. Verification-portal persona, "
        "transaction orchestration and validation routes now refuse unsupported actions rather than "
        "assert compliance, signatures or finality. Local regression tests pass; estate-wide audit "
        "coverage and deployed behavior reconciliation remain unverified.",
        "evidence": [
            "Scripts/audit_fabricated_write_endpoints.py (read-only, AST-based; verified present 2026-09-05)",
            "services/superadmin-dashboard/app.py — /api/v1/payments/initiate, /api/v1/cards/issue, /api/v1/crypto/trade",
            "services/verification-portal/app.py — unsupported orchestration and verification actions refuse success",
            "tests/test_no_fabricated_write_endpoints.py — isolated handler regression tests",
        ],
        "impact": "A verification portal fabricating transaction hashes is the most direct contradiction of the "
        "estate's purpose.",
        "tierCap": 2,
        "mode": "REPAIR",
        "wave": 0,
        "blockedBy": [],
        "complexity": "MEDIUM",
        "risk": "The LIVE superadmin-dashboard image returns an honest 403 GATED for these three routes while the "
        "REPO source returns fabricated success. Deploying repo to live would be a regression. The running "
        "console is unsourced — it exists in no repository clone.",
        "validation": [
            "Every flagged handler either performs the real call or returns a fail-closed error",
            "Audit script wired into CI with a baseline that only shrinks",
            "Live and repo behaviour reconciled, with the running image's source recovered or replaced",
        ],
        "owner": "ENGINEERING",
    },
    {
        "id": "G-P0-017",
        "title": "Fabricated financial proof artifacts (~433) remain in the repository",
        "families": ["F95", "F13", "F96", "F64"],
        "severity": "P0",
        "state": "PARTIAL",
        "claim": "12 bank-issued proof-of-payment files, 421 blackscreen proof-of-reserves/funds files and 3 balance "
        "screenshots name real individuals, banks and account numbers with amounts into the trillions. "
        "The generator black_screen_capture_service.py computed balances as amount*10/9/2/3 with hardcoded "
        "VERIFIED/CLEARED; it is now fail-closed. A fail-closed custody guard covers 56 of 61 generators.",
        "evidence": [
            "black_screen_capture_service.py — now raises FabricationProhibitedError (verified present 2026-09-05)",
            "services/shared/custody_registration_guard.py, services/shared/bank_acknowledgement_guard.py",
            "tests/test_no_fabricated_bank_acknowledgements.py — repo-wide regression, baseline only shrinks",
        ],
        "impact": "The artifacts are evidence of a control failure and must be preserved as such, never distributed. "
        "Six unremediated acknowledgement scripts remain (all currently uncompilable).",
        "tierCap": 3,
        "mode": "REPAIR",
        "wave": 0,
        "blockedBy": [],
        "complexity": "MEDIUM",
        "risk": "Deleting artifacts destroys audit evidence. Quarantine, do not purge.",
        "validation": [
            "Zero ungated proof emitters (custody + acknowledgement guards)",
            "Artifacts quarantined under legal review, distribution blocked",
            "Six remaining unremediated scripts resolved by owner decision",
        ],
        "owner": "HUMAN",
    },
    {
        "id": "G-P0-018",
        "title": "Self-generated authority artifacts assert third-party issuance",
        "families": ["F97", "F99", "F96", "F87"],
        "severity": "P0",
        "state": "OPEN",
        "claim": "issue_card_issuing_licenses.py fabricates Visa/Mastercard/Amex/UnionPay/Discover licences: "
        "authority is a hardcoded dict string, identifiers are secrets.token_hex(), and the signature is "
        "a keyless sha256 of the document itself. issue_ap_numbers_and_swift_bic.py mints ASN 400001 and "
        "SWIFT BIC KOREZAMIXXX with uuid4 registry references. RDAP shows the claimed IP range "
        "196.43.128.0/17 belongs to RENU/Makerere University, Uganda.",
        "evidence": [
            "issue_card_issuing_licenses.py, issue_ap_numbers_and_swift_bic.py (repo root)",
            "_full_ncd_registry.json — sovereign_certified:true x960, a self-asserted boolean",
            "apollo_ndiritu_bank_officer_appointment_*.json — sanctions_screening CLEARED with no provider called",
        ],
        "impact": "Broadcasting these impersonates the named authority. Asserting a cleared sanctions screening "
        "that never ran is an AML matter, not a documentation gap. A keyless self-hash is not a signature.",
        "tierCap": 2,
        "mode": "DEPRECATE",
        "wave": 0,
        "blockedBy": [],
        "complexity": "LOW",
        "risk": "These artifacts may already have been shared externally; scope assessment is a legal question.",
        "validation": [
            "Generators removed or hard-gated behind verified issuer-side references",
            "Every authority claim traceable to an issuer-verifiable register entry",
            "Legal assessment of prior distribution",
        ],
        "owner": "HUMAN",
    },
    {
        "id": "G-P0-019",
        "title": "Fabricated ABOR BIC family contaminated authoritative bank-profile tables",
        "families": ["F59", "F62", "F91"],
        "severity": "P0",
        "state": "CLOSED",
        "claim": "~70 BIC tokens containing 'ABOR' were fabricated; 94 live database rows across 6 columns were "
        "corrected against verified genuine BICs, with each update bound to both the bad BIC and the "
        "expected bank name. A post-scan of all 61 BIC/SWIFT columns returned no residual.",
        "evidence": [
            "Recorded finding: fabricated-abor-bic-family (2026-09-05)",
            "Common.Fabric/SettlementTruth/GlobalUetrSyncService.cs — source of truth for AE bank BICs",
            "Tools/seed_nostro_and_payments.py — root cause of the seeded rows",
        ],
        "impact": "Closed. Retained because it also fixed a silent last-wins dictionary-key collision that made "
        "Barclays Africa, Barclays UK, Standard Chartered HK and ABSA unreachable in routing.",
        "tierCap": 14,
        "mode": "REUSE",
        "wave": 0,
        "blockedBy": [],
        "complexity": "LOW",
        "risk": "None outstanding. Historical payment artifacts deliberately left unmodified — rewriting them "
        "would falsify evidence.",
        "validation": ["Substring test for 'ABOR' across all BIC columns returns zero"],
        "owner": "ENGINEERING",
    },
    {
        "id": "G-P0-020",
        "title": "KRPT trigger registry is empty in production — the repository config is correct, the live deployment drifted",
        "families": ["F21", "F20", "F98"],
        "severity": "P0",
        "state": "CLOSED",
        "claim": "The live status endpoint reports tiersConfigured:0, triggersConfigured:0, and krpt_triggers holds "
        "0 rows with no sync path from any YAML registry. The recorded cause — that the mount path and "
        "SENTINEL_CONFIG_PATH disagree — is NOT true of this repository and was re-verified as false on "
        "2026-09-13. Every repo-side path is consistent: the Helm chart mounts korenet-krpt-yaml at "
        "/config/krpt and korenet-sentinel-yaml at /config/sentinel, sets SENTINEL_CONFIG_PATH=/config/"
        "sentinel, and the loader derives Path.Combine(GetDirectoryName('/config/sentinel'), 'krpt', "
        "'triggers.yaml') = /config/krpt/triggers.yaml, which is exactly where the volume is mounted. The "
        "raw manifest in services/sentinel-krpt-api/k8s.yaml agrees. Deploying this repository as-is would "
        "load the triggers. The defect is therefore live-cluster drift from the repository, not a "
        "repository defect — so the remediation is a governed redeploy, not a code change.",
        "evidence": [
            "Recorded finding: krpt-triggers-inventory-and-activation-defect (live symptom, 2026-09-05)",
            "config/krpt/triggers.yaml — 8 escalation triggers, flat format",
            "Infrastructure/helm/korenet-umbrella/charts/sentinel-krpt-api/templates/deployment.yaml — volumeMounts "
            "/config/krpt + /config/sentinel; volumes bind korenet-krpt-yaml and korenet-sentinel-yaml",
            "Infrastructure/helm/korenet-umbrella/charts/sentinel-krpt-api/values.yaml — SENTINEL_CONFIG_PATH=/config/sentinel",
            "services/sentinel-krpt-api/k8s.yaml — same env value and the same two mounts",
            "services/sentinel-krpt-api/src/Sentinel.Krpt.Api/Config/SentinelConfigLoader.cs — the KRPT path is "
            "derived from the sentinel config path's parent, so /config/sentinel resolves to /config/krpt",
            "config/banks/*.yaml — 13 distinct krptTriggers across 39 files with no runtime consumer",
            "VERIFIED REMEDIATED 2026-12-13: live GET /sentinel/config/v1/status on sentinel-krpt-api (kubectl port-forward, prod) returns mode=LIVE, tiersConfigured=6, triggersConfigured=8, all five invariants true; pod startup logs confirm config loaded with 6 tiers and 8 triggers. The governed redeploy the gap prescribed has happened. Residual: /api/krpt/recent is empty because no trigger has fired yet (expected, not a defect); config/banks krptTriggers consumer wiring remains a separate item",
        ],
        "impact": "The risk and escalation control plane is declaratively configured but has never fired. "
        "Per-bank AML/velocity/sanctions triggers are documentation, not controls. The corrected "
        "diagnosis changes the remediation entirely: there is no one-line fix to make, and an engineer "
        "sent to 'fix the config path' would find nothing wrong and could conclude the symptom was "
        "imaginary. The live workload must be reconciled with the repository instead.",
        "tierCap": 3,
        "mode": "REPAIR",
        "wave": 1,
        "blockedBy": [],
        "complexity": "LOW",
        "risk": "Two traps. The live deployment must be diffed against the repository manifest before anything is "
        "changed — the drift may be a hand-patched spec, a stale image, or a stray Helm release of the "
        "kind catalogued in G-P1-003, and each has a different fix. Separately, registering Omega-family "
        "triggers would match and then fail in the state machine, which accepts only ENTER_TIER, "
        "CLOSE_CASE, PREP_TIER5_REGULATORY_PACK and MARK_READY_FOR_SUBMISSION.",
        "validation": [
            "Live pod spec diffed against the repository manifest, with the drift identified and recorded",
            "triggersConfigured > 0 on the live status endpoint",
            "A synthetic event traverses trigger -> state machine -> audited outcome",
            "Per-bank krptTriggers either wired to a consumer or explicitly marked declarative",
        ],
        "owner": "ENGINEERING",
    },
    {
        "id": "G-P0-021",
        "title": "Agents assert governance and verification they cannot support",
        "families": ["F79", "F12", "F100"],
        "severity": "P0",
        "state": "PARTIAL",
        "claim": "Agents state compliance and fact in the same confident register whether the claim is verified, "
        "remembered, inferred or invented. Documented instances include asserting PNR was not armed when "
        "it was, and implying the cluster was ungoverned when enforcement was deployed and working. "
        "Repository corpus verification now rejects incomplete inputs and malformed claim scope, "
        "and portal profiles no longer promote configuration into certification. Gateway-wide "
        "enforcement and externally authenticated evidence remain unverified.",
        "evidence": [
            "Recorded finding: TOP-nonconformance-agents-asserting-false-governance (2026-08-01)",
            "docs/runbooks/tools/golive_readiness_check.py — the independent-verifier model to replicate",
            "docs/governance/agent-authority-tiers.md (verified present 2026-09-05)",
            "Scripts/assertion_provenance/verify.py; Scripts/governance_corpus_hash.py",
            "tests/scripts/test_assertion_provenance.py; tests/test_portal_sovereign_profile.py",
        ],
        "impact": "Humans hold all authority, so corrupting the human's decision input defeats the control model. "
        "In audit terms this is a false attestation. It is self-concealing and scales with the fleet.",
        "tierCap": 3,
        "mode": "CREATE",
        "wave": 5,
        "blockedBy": [],
        "complexity": "HIGH",
        "risk": "Adding prompt text that says 'do not overstate' is the same class of non-control that just failed. "
        "Only structural fixes count.",
        "validation": [
            "verified | asserted | unverifiable is a protocol field, not prose",
            "Gateway strips or blocks compliance claims lacking machine provenance",
            "Agent reports a loaded-corpus hash the gateway can check",
        ],
        "owner": "ENGINEERING",
    },
    {
        "id": "G-P0-022",
        "title": "Governance records that agents are instructed to read are untracked in git",
        "families": ["F100", "F12", "F95"],
        "severity": "P0",
        "state": "PARTIAL",
        "claim": "17 of 25 files in docs/runbooks/registration/ are untracked, including the canonical boundary "
        "packet AGENTS.md instructs every agent to read, plus QUORUM_REQUEST_*, "
        "ATTESTATION_SIGN_REQUEST_* and WITNESS_DECISION_LOG_*.",
        "evidence": [
            "Recorded finding: active-governance-model, section 2026-08-01",
            "AGENTS.md — references docs/runbooks/registration/korenet_agent_staff_file_location_and_boundary_packet.json",
            "VERIFIED TRACKED 2026-12-13: docs/runbooks/registration/ now holds 46 tracked files on main including the canonical boundary packet (7,480 bytes) plus QUORUM_REQUEST_*, ATTESTATION_SIGN_REQUEST_* and registration records - the untracked claim is stale. Remaining validation: runtime fail-closed behavior when governance cannot be resolved (design property, not yet independently verified)",
        ],
        "impact": "The evidence chain for authority decisions exists on one workstation. A fresh clone cannot see it, "
        "so an agent that cannot resolve its governance is operating ungoverned.",
        "tierCap": 4,
        "mode": "REPAIR",
        "wave": 5,
        "blockedBy": [],
        "complexity": "LOW",
        "risk": "Registration is human-gated; agents must not mass-commit governance records unilaterally.",
        "validation": [
            "Every referenced governance record resolvable from a clean clone",
            "Agent fails closed and reports when governance cannot be resolved",
        ],
        "owner": "HUMAN",
    },
    # =====================================================================
    # P1 — HIGH. Blocks PRODUCTION / SOVEREIGN tiers.
    # =====================================================================
    {
        "id": "G-P1-001",
        "title": "Vault reservation is not wired into the direct ISO 20022 bank controllers",
        "families": ["F05", "F60", "F64"],
        "severity": "P1",
        "state": "PARTIAL",
        "claim": "TreasuryReservationService is a correct two-phase service (SELECT FOR UPDATE, idempotent on "
        "(IdempotencyKey, RequestHash), TTL expiry). It is called by TreasuryReservationsController, "
        "TreasuryWebhookController and SettlementRelayService (Prepare+Commit, verified 2026-09-05). "
        "It is not called from the FNB / Standard Bank / ABN AMRO dispatch paths.",
        "evidence": [
            "KoreNet.API/Services/TreasuryReservationService.cs",
            "KoreNet.API/Services/SettlementRelayService.cs:193-194 — PrepareReservationAsync + CommitReservationAsync",
            "Measured 2026-09-05 by Scripts/omega_gap_matrix/verify_p0_claims.py",
        ],
        "impact": "A dispatched instruction on the direct bank paths reserves nothing, so funds can be committed "
        "twice against the same balance.",
        "tierCap": 4,
        "mode": "INTEGRATE",
        "wave": 2,
        "blockedBy": ["G-P0-009"],
        "complexity": "MEDIUM",
        "risk": "DefaultTtl is 15 minutes; a bank ack can take days. Using the default on a payment reservation "
        "would release funds while the payment is in flight. Pass an explicit long TTL.",
        "validation": [
            "Dispatch path fails closed on InsufficientFunds / ReservationConflict",
            "Commit on pacs.002 ACCC, Release on RJCT",
            "Reserved balance non-zero for in-flight payments",
        ],
        "owner": "ENGINEERING",
    },
    {
        "id": "G-P1-002",
        "title": "27 CronJobs duplicated across default/korenet/korenetprod, defeating an operator disable",
        "families": ["F77", "F65", "F100"],
        "severity": "P1",
        "state": "PARTIAL",
        "claim": "pay-recon-reconciliation is suspend=true in default but suspend=false in korenetprod and has been "
        "succeeding every 15 minutes for about a month, POSTing a mutating reconcile call. Its command ends "
        "in `|| true`, so the Job reports success regardless of the result. 27 CronJobs are duplicated, "
        "all unsuspended, firing at identical timestamps — including credit settlement, credit reconciler "
        "and ledger monitor.",
        "evidence": [
            "2026-12-07 live re-audit (akskoreneet, 78 CronJobs, 25 duplicate groups): pay-recon-reconciliation now "
            "exists once (default, suspend=true). All 20 cqo-* pairs are single-active (default copy suspended). "
            "credit-settlement/credit-reconciler duplicates are curl GET /health probes only - no mutation. "
            "ledger-monitor: korenet copy is a no-op echo; only default/korenet-ledger-monitor executes.",
            "2026-12-07 actual financial double-writer found: lick-autofix x3 (default/korenet-lick-autofix, "
            "korenet/korenet-akskoreneet-lick-autofix, korenet/lick-autofix) every 15 min ran run_all.sh: live "
            "Deployment patch, UPDATE settlements SET status='requeued' on KoreNetProd and DLQ replay with no "
            "gate. Two copies lack sqlcmd/psql yet log 'requeue completed successfully' (fabricated success); "
            "korenet/lick-autofix has a working SQL path (login timed out at 11:30Z, still reported success). "
            "RB-CRONJOB-SUSPEND-UNGATED-WRITER-001 (#8988) was registered but never executed, so all 3 were live.",
            "2026-12-07 owner-directed suspend (chat answer 'Suspend all 3'): all 3 patched suspend=true after "
            "YAML backup; verified held through ArgoCD reconcile (umbrella copy Synced at suspend=true via chart "
            "default from #8988). Last run 13:30Z, 13:45Z slot skipped. Evidence: "
            "docs/omega-gap-matrix/evidence/G-P1-002-cronjob-*-backup-20261207.yaml",
            "Residual: standalone helm release korenet/lick (rev 3) stores suspend unset - an upgrade with the "
            "current chart is not run because it would also rewrite the live lick Deployment DB env and the "
            "autofix script; default/korenet-lick-autofix is helm-orphaned (nothing re-creates it). Owner: "
            "rewrite run_all.sh so no settlement mutation runs outside the runbook gate and failures fail.",
            "Recorded finding: CRITICAL-jwt-signing-secret-plaintext-and-duplicate-crons (2026-08-14)",
        ],
        "impact": "A deliberate operator control was silently defeated by a duplicate namespace, and the success "
        "signal is meaningless. Financial jobs are double-firing.",
        "tierCap": 4,
        "mode": "REPAIR",
        "wave": 4,
        "blockedBy": [],
        "complexity": "MEDIUM",
        "risk": "A registered runbook exists but is not executable: the executor keeps a hardcoded registry and "
        "requires an image rebuild + rollout before any new runbook can run.",
        "validation": [
            "One owner namespace per scheduled financial job",
            "No `|| true` on any job that reports success",
            "Suspend state consistent across namespaces",
        ],
        "owner": "OPERATOR",
    },
    {
        "id": "G-P1-003",
        "title": "Deployment topology is split-brain: ~103 stray Helm releases shadow the ArgoCD umbrella",
        "families": ["F100", "F02", "F89"],
        "severity": "P1",
        "state": "PARTIAL",
        "claim": "Namespace korenet holds 216 deployed Helm releases: one real umbrella plus 215 standalone. "
        "103 verified strays run stub images while a healthy korenet-akskoreneet sibling exists. "
        "102 of the 103 stray Services are live nginx ingress backends, so uninstalling them takes "
        "roughly 100 routes to 503. Push-triggered catalogue workflows that re-sprayed them have been "
        "gated to manual dispatch.",
        "evidence": [
            "Recorded finding: stub-image-7.7.7-crashloopers, STRAY UNINSTALL ANALYSIS 2026-07-16",
            ".github/workflows/ — 171 workflow files (measured 2026-09-05)",
            "_stray_cleanup_owner_approval.ps1 (repo root scratch)",
        ],
        "impact": "Two conflicting deploy paths manage the same services. Chart fixes merged to main do not take "
        "effect because the ArgoCD targetRevision is a pinned commit, not a branch.",
        "tierCap": 4,
        "mode": "MIGRATE",
        "wave": 4,
        "blockedBy": ["G-P0-003"],
        "complexity": "VERY_HIGH",
        "risk": "Blind bulk uninstall is a ~100-route outage. Repointing to siblings is also unsafe: sibling "
        "Services frequently have zero endpoints due to selector/readiness mismatches.",
        "validation": [
            "One owner per hostname; zero duplicate ingress claims",
            "Every Service has endpoints matching a Ready Deployment",
            "ArgoCD targetRevision advances by a reviewed, owner-gated release process",
        ],
        "owner": "HUMAN",
    },
    {
        "id": "G-P1-004",
        "title": "Runbook registration does not imply an executable handler",
        "families": ["F93", "F100"],
        "severity": "P1",
        "state": "PARTIAL",
        "claim": "A runbook id present in runbooks_listRegistered proves nothing about whether a handler exists. "
        "RB-STANDARDBANK-CREDENTIAL-IDENTITY-PROVISION-001 was registered executable:true with "
        "implementationStatus READY while its script, spec and tests were absent from both the repo and "
        "the live image; it was later demoted to inert. The executor keeps a hardcoded registry array, so "
        "dropping a YAML into config/runbooks/ is not sufficient.",
        "evidence": [
            "Tools/runbook-executor/src/index.ts (verified present 2026-09-05)",
            "Recorded finding: standard-bank-rails-credential-state, 'ONLY THE REGISTRATION LANDED'",
        ],
        "impact": "An operator can burn a full signed-envelope plus PNR plus confirmation-phrase cycle on a runbook "
        "that cannot run. It fails closed, but the control surface is misleading.",
        "tierCap": 5,
        "mode": "REFACTOR",
        "wave": 5,
        "blockedBy": [],
        "complexity": "MEDIUM",
        "risk": "Executor changes are financial-gating changes and are never auto-merged.",
        "validation": [
            "CI asserts every executable:true runbook has a handler present in the repo AND in the built image",
            "Registry derived from the spec directory rather than hand-maintained",
        ],
        "owner": "ENGINEERING",
    },
    {
        "id": "G-P1-005",
        "title": "Shadow-mode rehearsal evidence is not measured — arming can proceed on a config override",
        "families": ["F100", "F12", "F20"],
        "severity": "P1",
<<<<<<< origin/main
        "state": "CLOSED",
        "claim": "PnrShadowAttestationValidator previously read static configuration only; it did not measure a real "
                 "rehearsal, and arming could proceed via ConfirmShadowAttestation=true. REMEDIATED 2025-12-03 "
                 "(commit f65f0b4271): validator rewritten to require signed measured evidence; override path "
                 "quorum-gated; fail-closed without genuine SHADOW_RUN_EVIDENCE. CLOSED 2026-12-12: the "
                 "authoritative standalone PNR control plane now runs the measured-evidence validator and reports "
                 "shadowAttestationValid=true from the signed rehearsal artifact.",
=======
        "state": "OPEN",
        "claim": "PnrShadowAttestationValidator reads static configuration only; it does not measure a real "
        "rehearsal. Arming can proceed via ConfirmShadowAttestation=true, and history shows the override "
        "used every time. No SHADOW_RUN_EVIDENCE artifact exists for RB-MASTER-SOVEREIGN-ARMED-V1.",
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
        "evidence": [
            "Recorded finding: master-sovereign-armed-gate-boundary",
            "KoreOps.PNR.Module (verified present 2026-09-05)",
            "docs/runbooks/tools/sentinel_arm_readiness.py — the read-only shadow-rehearsal model that does work",
            "f65f0b4271: tests/run_rb_master_sovereign_armed_shadow.py harness (shadow-mode corridor "
            "payments, writes suppressed, LICK-signed SHADOW_RUN_EVIDENCE with measured metrics + "
            "evidenceHash); PnrShadowAttestationValidator verifies signature/freshness/schema/metrics; "
            "ConfirmShadowAttestation override removed; BypassForDrillOnly requires Ed25519 QUORUM_REQUEST "
            "artifact (>= quorumSize distinct signers). 15 xunit + 5 pytest green.",
            "First genuine SHADOW_RUN_EVIDENCE minted 2026-12-03 — "
            "docs/runbooks/evidence/SHADOW_RUN_EVIDENCE_RB-MASTER-SOVEREIGN-ARMED-V1_20261203T112633Z.{json,md} "
            "(all steps PASS/SHADOW, LICK-signed, measured metrics 100/100/0/0/0). "
            "Residual hardening follow-up outside this closure: master_sovereign_arm_readiness.py / "
            "rb_master_sovereign_armable_001.py gate_shadow_evidence() still check existence only for "
            "FULL-STACK-V1, not signatures.",
            "2026-12-12 live closure evidence: KoreOps.PNR.StandaloneHost rebuilt as "
            "korenetsacr.azurecr.io/koreops-pnr:20261212-956c0218f2@sha256:2798ae37d37186797c6d0fafe896c7195abcf3c235439d047350b36f2e63ff10 "
            "from commit 956c0218f26 and rolled out to deployment korenet/koreops-pnr (1/1 ready). The signed artifact "
            "docs/runbooks/evidence/SHADOW_RUN_EVIDENCE_RB-MASTER-SOVEREIGN-ARMED-V1_20261203T112633Z.json was independently "
            "verified offline against the production LICK key (evidenceHashValid=true, lickSignatureValid=true), provisioned "
            "to the persistent PNR volume at /app/state/pnr/evidence, and PNR_SHADOW_EVIDENCE_DIR is configured on the deployment. "
            "Credentialed GET https://pnr.korenet.cloud/api/v1/pnr/go-live/status returned HTTP 200 with state=Armed, "
            "killSwitchArmed=false, crmAnchored=true, crmAnchoredStatus=ARMED, oracleProofAttached=true, "
            "shadowAttestationValid=true and shadowAttestationFailures=[]. "
            "The static Completed posture was removed from deploy/k8s/koreops-pnr/deployment.yaml.",
        ],
        "impact": "The key unmet safety gate before live-fire is unmeasured. Arming is revocable; the irreversible "
        "risk is downstream real payments once corridors open.",
        "tierCap": 5,
        "mode": "CREATE",
        "wave": 5,
        "blockedBy": [],
        "complexity": "HIGH",
        "risk": "Hand-writing a SHADOW_COMPLETE artifact is a forbidden fabricated proof. The artifact must come "
        "from a real side-effect-free rehearsal harness.",
        "validation": [
            "Rehearsal harness executes the corridor with writes suppressed and emits signed evidence",
            "Validator reads measured evidence, not configuration",
            "Override path removed or itself quorum-gated",
        ],
        "owner": "HUMAN",
    },
    {
        "id": "G-P1-006",
        "title": "Ingress hostname ownership is contested — oldest claimant wins, silently",
        "families": ["F02", "F76", "F89"],
        "severity": "P1",
        "state": "CLOSED",
        "claim": "Multiple ingresses claim the same host; nginx awards it to the oldest. ledger-truth.korenet.cloud "
        "resolves to a stub while the ArgoCD-managed ingress reports Synced and is inert. Separately, a "
        "wildcard *.korenet.cloud ingress answers undefined hosts with korenet-api's health document, so "
        "any undefined hostname looks healthy.",
        "evidence": [
            "Recorded finding: ledger-truth-topology-and-traps (verified in the nginx controller config, 2026-09-03)",
            "Recorded finding: ingress-winner-audit-and-stranded-namespace-2026-09-05",
            "2026-12-05 cluster remediation: Scripts/audit_ingress_host_ownership.py (path-level, "
            "nginx.conf-verified) found 202 host+path collisions / 183 contested backends across 829 "
            "ingresses. Deleted 128 fully-shadowed ingresses (zero nginx.conf locations owned — "
            "verified identical routing config before/after) and surgically removed 8 shadowed rules "
            "from 2 multi-host ingresses (korenet-akskoreneet-controlcenter, "
            "korenet-akskoreneet-accounts-orchestrator). Backups: "
            "docs/omega-gap-matrix/evidence/G-P1-006-ingress-deleted-backup-20261205.yaml + "
            "G-P1-006-ingress-modified-backup-20261205.yaml; audits: G-P1-006-ingress-ownership-*.json/md.",
            "2026-12-05 GitOps reversion finding: ~20 deleted ingresses were recreated by ArgoCD apps "
            "korenet-akskoreneet and kip-platform (OutOfSync/Degraded, auto-heal). Live kubectl "
            "deletions are NOT durable — desired state in GitOps sources still carries the duplicate "
            "claims. Non-GitOps deletions (104 ingresses incl. korenet-cloud-wildcard) stayed deleted; "
            "wildcard *.korenet.cloud false-health surface is gone. Steady-state contested count after "
            "recreation: 65 path collisions. See "
            "docs/omega-gap-matrix/evidence/G-P1-006-gitops-reversion-20261205.md for the contested "
            "cluster breakdown (api.korenet.cloud three-way route-split vs umbrella monolith; "
            "umbrella-vs-standalone duplicates on ~13 hosts; intra-umbrella accounts/quest).",
            "2026-12-05 chart audit: Infrastructure/helm/korenet-umbrella is internally clean — 0 "
            "duplicate hosts across 388 subchart values.yaml + templates. All remaining contested "
            "claims are umbrella-vs-external-source conflicts; durable fix requires canonical-owner "
            "decision per cluster then manifest/chart edits on the ArgoCD-tracked branch (main).",
            "2026-12-05 CI gate: audit_ingress_host_ownership.py --fail-on-contested wired into "
            "cluster-drift-check.yml (scheduled + dispatch) — uniqueness regressions now fail CI.",
            "2026-12-06 durable remediation COMPLETE: contested claims fixed at GitOps source and "
            "deployed via ArgoCD app korenet-akskoreneet (ApplicationSet "
            "korenet-umbrella-multicluster targetRevision -> main 86fbb6a8341). Merged: #8996 "
            "api.korenet.cloud consolidated into charts/korenet-api edgeFanout (156 paths, one "
            "default-ns ingress preserving every live-winning backend; 18 route-split ingresses + "
            "korenet-ns standalone copies deleted live); #8962 chart-level dedupe of 9 subcharts; "
            "#9003 values-adopt globalmesh ingress re-enable fix; #9008 final 4 host dedupe "
            "(korecard/korecard-grpc/cardportal/eternal-gateway — standalone winners kept); #9009 "
            "toggle-management committed conflict-marker fix that was wedging all syncs. Live audit "
            "post-sync: hosts=810 ingresses=698 pathCollisions=0 contested=0 — --fail-on-contested "
            "now exits 0. Readiness tooling done-when landed same day: golive_readiness_check.py "
            "--verify-ingress refuses UNOWNED_HOST/INGRESS_UNVERIFIED scores (PR #9020); all 26 "
            "registry hosts verified ingress-owned live. G-P1-006 CLOSED.",
        ],
        "impact": "Chart-level ingress changes silently do nothing, and health probes against undefined hosts "
        "return false greens.",
        "tierCap": 4,
        "mode": "REPAIR",
        "wave": 4,
        "blockedBy": ["G-P1-003"],
        "complexity": "HIGH",
        "risk": "Deleting the older claimant can yield 503 when the sibling Service has no endpoints.",
        "validation": [
            "Host ownership uniqueness enforced by an admission check or CI validation",
            "Readiness tooling refuses to score a host that has no defining ingress",
        ],
        "owner": "ENGINEERING",
    },
    {
        "id": "G-P1-007",
        "title": "Go-live readiness registry drifts from reality and produces false REDs and false GREENs",
        "families": ["F100", "F76"],
        "severity": "P1",
        "state": "PARTIAL",
        "claim": "The readiness registry carried hostnames with no ingress (bitcoin-service, ncd-portal) and "
        "endpoints that never existed (governance). Two control planes still fail for genuine reasons "
        "(gbcc-authority router never included in router_bootstrap; copilot-agents returns 500).",
        "evidence": [
            "docs/runbooks/tools/golive_readiness_check.py (verified present 2026-09-05)",
            "KoreNet.API/Fleet/fleet-sovereign-control-planes.json (verified present 2026-09-05)",
            "Recorded finding: golive-readiness-registry-drift-and-pnr-splitbrain",
        ],
        "impact": "The readiness verdict is the primary human decision input for go-live. Drift in either "
        "direction corrupts that input.",
        "tierCap": 5,
        "mode": "REPAIR",
        "wave": 4,
        "blockedBy": ["G-P1-006"],
        "complexity": "MEDIUM",
        "risk": "Fixing a registry entry to make a probe green is only legitimate when the host genuinely serves "
        "the contract; never weaken mTLS or accept a wildcard answer to pass a probe.",
        "validation": [
            "Registry entries validated against live ingress definitions in CI",
            "Probe distinguishes 'reachable and correct' from 'reachable via wildcard'",
        ],
        "owner": "ENGINEERING",
    },
    {
        "id": "G-P1-008",
        "title": "Genesis chain cannot run end to end and has produced zero runs",
        "families": ["F52", "F01", "F55"],
        "severity": "P1",
        "state": "PARTIAL",
        "claim": "genesis_core.genesis_runs holds 0 rows because the service was a stub image with no genesis "
        "routes. The ledgertruth workload has since been rebuilt and serves 48 real routes. The fabricated "
        "literals in S13/S14/S15 have been remediated: IGenesisLedgerEvidence is injected and the "
        "executors now emit honest markers such as not_applicable_one_directional_mirror and "
        "not_verified_no_peer_node (verified 2026-09-05).",
        "evidence": [
            "src/modules/KoreNet.GenesisFinalization/.../Executors/S13,S14,S15 (verified 2026-09-05)",
            "GenesisBlock07.Module/Services/GenesisBlock07Service.cs — anchor acknowledgement now required",
            "readiness_core.readiness_runs = 230,996 by contrast",
        ],
        "impact": "The finalisation chain is materially repaired but unexercised. 70 of 71 orchestrators still "
        "count GodMode bypasses as completed phases.",
        "tierCap": 5,
        "mode": "EXTEND",
        "wave": 3,
        "blockedBy": ["G-P0-007"],
        "complexity": "HIGH",
        "risk": "The GodMode bypass counting is not mechanically uniform across the 70 files; do not bulk-transform.",
        "validation": [
            "A full genesis run persists section results and fails closed where evidence is unreachable",
            "Bypassed phases counted separately from completed phases in all 71 orchestrators",
        ],
        "owner": "ENGINEERING",
    },
    {
        "id": "G-P1-009",
        "title": "Microsoft Fabric substrate exists but carries no pipelines, warehouses or dataflows",
        "families": ["F91", "F95"],
        "severity": "P1",
        "state": "PARTIAL",
        "claim": "Capacity korenetfabric01 (F2, South Africa North), workspace KoreNet and lakehouse "
        "KoreNetLakehouse were provisioned under human authorization on 2026-08-06, with 6/6 OneLake "
        "domains. warehouses, pipelines, dataflows and dashboards remain zero.",
        "evidence": [
            "Recorded finding: active-governance-model, section 2026-08-06 REPAIRED"
        ],
        "impact": "Substrate is no longer the blocker; data onboarding is. Every Fabric-dependent reporting claim "
        "remains unsupported until pipelines exist.",
        "tierCap": 6,
        "mode": "EXTEND",
        "wave": 4,
        "blockedBy": ["G-P0-009"],
        "complexity": "MEDIUM",
        "risk": "Capacity bills hourly and is pausable; leaving it running between uses is avoidable cost.",
        "validation": [
            "At least one pipeline landing canonical settlement data with lineage",
            "Reports sourced from the lakehouse, not from hand-built JSON",
        ],
        "owner": "ENGINEERING",
    },
    {
        "id": "G-P1-010",
        "title": "HSM signing path is provisioned as IaC but never applied or wired",
        "families": ["F73", "F72"],
        "severity": "P1",
        "state": "OPEN",
        "claim": "Infrastructure/bicep/hsm-signing/ provisions an HSM-backed key with least-privilege RBAC and has "
        "been merged, but nothing applies bicep in CI. No live application bootstrap calls "
        "wire_azure_kv_signing. The ITT signing-gateway chart is a skeleton that cannot render: it is "
        "missing _helpers.tpl, service, ingress, secret and serviceaccount templates, and has no image in ACR.",
        "evidence": [
            "korenet_infrastructure/sovereign_crypto_core/hsm_backend.py — the legitimate digest-in/sig-out path",
            "Recorded finding: hsm-signing-gateway-not-deployable (2026-07-16)",
        ],
        "impact": "LICK verification remains HMAC-SHA256 with a shared symmetric key. Asymmetric signing exists as "
        "an unexercised primitive.",
        "tierCap": 5,
        "mode": "EXTEND",
        "wave": 3,
        "blockedBy": ["G-P0-011"],
        "complexity": "HIGH",
        "risk": "The signing principal is a shared app registration named 'KoreNet Email Service'; it must be "
        "segregated to a dedicated identity before it is granted crypto rights.",
        "validation": [
            "Signing key non-exportable and used via digest-in/sig-out only",
            "Dedicated signing identity, not a shared app registration",
            "Dual-verify rollout completed before any sign-side flip",
        ],
        "owner": "OPERATOR",
    },
    {
        "id": "G-P1-011",
        "title": "Only 205 of 730 components carry tests; 425 are referenced in CI",
        "families": ["F89", "F02"],
        "severity": "P1",
        "state": "OPEN",
        "claim": "Measured across 730 discovered components: 205 have any test evidence, 588 are deployable, "
        "425 are referenced in a CI workflow and 94 carry a README.",
        "evidence": [
            "Scripts/omega_gap_matrix/discovery.json (generated 2026-09-05)",
            "171 workflow files under .github/workflows",
        ],
        "impact": "Roughly 72 percent of components have no test evidence, and 163 deployable components are not "
        "referenced by any CI workflow, so they can drift from their built artifact undetected.",
        "tierCap": 4,
        "mode": "EXTEND",
        "wave": 4,
        "blockedBy": [],
        "complexity": "VERY_HIGH",
        "risk": "Coverage targets applied uniformly waste effort; prioritise money-path and authorization components.",
        "validation": [
            "Every component on a money or authorization path has tests and a CI reference",
            "Coverage gate enforced for that subset, not globally",
        ],
        "owner": "ENGINEERING",
    },
    {
        "id": "G-P1-012",
        "title": "Duplicate component identities across the tree (name-collision groups)",
        "families": ["F02", "F89"],
        "severity": "P1",
<<<<<<< origin/main
        "state": "PARTIAL",
        "claim": "The original 8-group claim was partially inverted on inspection. Root KoreNet.Data was dead as a "
        "build input: no .csproj or .sln consumer referenced it, KoreNet.Data.Migrator.Tests references "
        "src\\KoreNet.Data (the live shared data-access library), and neither live korenet-data Deployment "
        "(default: fabric-data:vaultfix-11.0.2, korenet ns: korenet-api image) runs an image built from the "
        "root copy's Dockerfile. The root copy has been deleted along with the unused root Dockerfile.korenet, "
        "its solution entry and the CI matrix leg that built it. KoreNet.Config is a different case: the root "
        "copy is actively referenced by multiple projects and Dockerfiles, and the pair is materially "
        "different, so it was not deleted. src/KoreNet.Persistence.Postgres was already removed in the "
        "Postgres purge. src/infrastructure, src/core and src/services contain source and are not measurably "
        "dead; the TypeScript collision pairs hold distinct implementations rather than copies.",
=======
        "state": "OPEN",
        "claim": "Discovery found 8 groups where the same canonical component name resolves to more than one "
        "directory carrying source, affecting 16 components. The original count of 20 included 12 "
        "source-less directories holding only a Dockerfile, named after the module they package; those "
        "are packaging, not a rival implementation, and no longer register as a competing identity. "
        "In six of the eight the shadow copy is measurably dead: src/infrastructure, src/core, "
        "src/KoreNet.Data, src/KoreNet.Config, src/KoreNet.Persistence.Postgres and src/services each "
        "carry zero .csproj references and have not changed since 2026-07-17, while their live "
        "counterparts carry up to 109 references and are still being modified. src/KoreNet.Config and "
        "src/KoreNet.Persistence.Postgres are in KoreNet.Solution.sln yet referenced by nothing, so "
        "they build and can silently diverge from the copy actually in use.",
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
        "evidence": [
            "Scripts/omega_gap_matrix/discovery.json — duplicateNameGroups (regenerated after the fix)",
            "Scripts/omega_gap_matrix/discover.py — only source-bearing directories compete for an identity",
            "live cluster 2026-12-12: default/korenet-data runs fabric-data:vaultfix-11.0.2-73d497c; "
            "korenet/korenet-data runs korenet-api:20261210-oraclefix2 (itself a mislabeled deployment, tracked "
            "under topology drift); neither uses the deleted root source",
        ],
        "impact": "Ambiguous ownership. A fix applied to one copy silently leaves the other in place, which is the "
        "same mechanism that produced the split-brain deployment topology.",
        "tierCap": 5,
        "mode": "MIGRATE",
        "wave": 4,
        "blockedBy": [],
        "complexity": "MEDIUM",
        "risk": "Never duplicate KoreID, Sentinel, KoreChain, KoreVault or KoreRouter to work around an incomplete "
        "implementation; extend the existing one. Removing a shadow copy deletes tracked content, so "
        "confirm the reference counts per pair before acting rather than trusting the direction here.",
        "validation": [
            "Each canonical component name resolves to exactly one owning directory"
        ],
        "owner": "ENGINEERING",
        "remaining": [
            "KoreNet.Config root/src pair: both live, materially different; needs a consolidation decision, not deletion",
            "TypeScript collision pairs with distinct implementations: rename or consolidate per owning team",
            "korenet/korenet-data Deployment runs the korenet-api image: mislabeled workload, separate topology item",
        ],
    },
    {
        "id": "G-P1-013",
        "title": "Three services have zero implementation behind live public hostnames",
        "families": ["F37", "F55", "F83"],
        "severity": "P1",
        "state": "CLOSED",
        "claim": "acquisition-bond, balkc-ledger and carbon-credits have zero source files. Only Helm charts, "
        "bicep and stub Dockerfiles exist. Three further placeholders "
        "(network-token-service, celestial-quantum-orchestrator, bank-onboarding) DO have real "
        "implementations already served inside korenet-api and Common.Fabric.",
        "evidence": [
            "charts/balkc-ledger/Dockerfile (verified present 2026-09-05)",
            "Common.Fabric/Services/CelestialQuantumOrchestrator.cs (verified present 2026-09-05)",
            "Recorded finding: six-placeholder-services-CORRECTED",
<<<<<<< origin/main
            "2025-12-03 live re-verification (akskoreneet): all three hostnames serve HTTP 200 with the "
            "identical ~9,808-path 'KoreNet API' swagger — the dedicated images are repackaged "
            "KoreNet.API.dll monolith builds (ps confirms dotnet KoreNet.API.dll; no BalkcLedger/"
            "CarbonCredits/AcquisitionBond dll exists). acquisition-bond.korenet.cloud additionally "
            "hangs on POST /api/v1/AcquisitionBond/create — stale backend. Duplicate ingresses and "
            "korenet-akskoreneet-* split-brain deployments confirmed in korenet ns (same topology "
            "as G-P1-012). acquisition-bond capability IS real inside the monolith "
            "(AcquisitionBondController.cs, ~20 endpoints) — the umbrella chart already targets the "
            "korenet-api image; only the default-ns 77.7.66 deployment is stale.",
            "CI hazard: ci.yml matrix-builds balkc-ledger/carbon-credits (and sibling stub charts) "
            "from source-less charts/ contexts whose fail-closed Dockerfiles cannot succeed.",
            "2026-12-07 remediation: phantom public hostnames decommissioned at every layer. "
            "Live: deleted default/acquisition-bond{,-grpc} ingresses (standalone helm release "
            "acquisition-bond, rev 2) and korenet/korenet-akskoreneet-{balkc-ledger,carbon-credits,"
            "bullion-backed-carbon} ingresses (ArgoCD umbrella). Helm: all 7 standalone releases "
            "(default+korenet ns) upgraded --reuse-values with ingress.enabled=false so stored "
            "values cannot re-arm them. GitOps: values-adopt.yaml sets ingress.enabled=false for "
            "carbon-credits and bullion-backed-carbon; branch values.yaml already carries "
            "balkc-ledger.enabled=false and acquisition-bond ingress+grpcIngress disabled. "
            "bullion-backed-carbon added — same zero-implementation facade pattern (umbrella "
            "subchart ran korenet-api image under a product hostname). Post-fix probe: "
            "acquisition-bond.korenet.cloud -> 404; umbrella-host probes pending ArgoCD sync of "
            "the merged values. Internal workloads left running (ClusterIP only, no public "
            "surface). Evidence: docs/omega-gap-matrix/evidence/G-P1-013-ingress-*-backup-20261207.yaml",
=======
            "2026-12-07 remediation: phantom public hostnames decommissioned at every layer. "
            "Live: deleted default/acquisition-bond{,-grpc} and korenet/korenet-akskoreneet-"
            "{balkc-ledger,carbon-credits,bullion-backed-carbon} ingresses. Helm: all 7 standalone "
            "releases (default+korenet ns) upgraded --reuse-values with ingress.enabled=false so "
            "stored values cannot re-arm them. GitOps: umbrella values.yaml sets ingress.enabled=false "
            "for balkc-ledger, carbon-credits, bullion-backed-carbon (acquisition-bond ingress + "
            "grpcIngress already disabled). bullion-backed-carbon added: same facade pattern "
            "(korenet-api image under a product hostname). Workloads keep running ClusterIP-only. "
            "Evidence: docs/omega-gap-matrix/evidence/G-P1-013-ingress-*-backup-20261207.yaml",
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
        ],
        "impact": "Three need a decommission-or-route decision, not a build. Three need requirements that do not "
        "exist. acquisition-bond specifies a USD 450m automated payout — never agent-implementable "
        "without policy terms and legal sign-off.",
        "tierCap": 5,
        "mode": "DEPRECATE",
        "wave": 3,
        "blockedBy": ["G-P0-003"],
        "complexity": "MEDIUM",
        "risk": "Building standalone duplicates of logic already live in korenet-api would recreate split-brain.",
        "validation": [
            "Each hostname either decommissioned, routed to the owning service, or backed by a real implementation",
            "No new duplicate of an existing core service",
        ],
        "owner": "HUMAN",
    },
    {
        "id": "G-P1-014",
        "title": "Disaster recovery is undeclared and untested for critical financial systems",
        "families": ["F78", "F91", "F64"],
        "severity": "P1",
        "state": "PARTIAL",
        "claim": "An offline restore-drill evaluator now rejects unratified objectives and invalid elapsed "
        "measurements. Local tests validate that behavior; owner-approved recovery objectives, "
        "production-store restore evidence and regional failover evidence remain unverified.",
        "evidence": [
            "Scripts/omega_gap_matrix/discovery.json — F78 has no owning component directory",
            "Capability probe: disaster-recovery keywords appear in source but no owning component exists",
            "Scripts/dr/restore_drill.py; tests/test_dr_restore_drill.py",
        ],
        "impact": "OMEGA FINAL explicitly requires verified restore and verified failover. Neither can be asserted.",
        "tierCap": 4,
        "mode": "CREATE",
        "wave": 4,
        "blockedBy": [],
        "complexity": "HIGH",
        "risk": "A restore drill against production data must be performed into an isolated environment.",
        "validation": [
            "Declared RPO/RTO per critical store",
            "Restore drill executed and evidenced",
            "Region-loss failover exercised",
        ],
        "owner": "ENGINEERING",
    },
    {
        "id": "G-P1-015",
        "title": "Event replay and idempotency are not demonstrated on the settlement event path",
        "families": ["F92", "F64", "F65"],
        "severity": "P1",
        "state": "PARTIAL",
        "claim": "A deterministic offline replay harness now binds duplicate identity to both request hash "
        "and lifecycle operation, refusing conflicting reuse without a second effect. Synthetic "
        "regressions pass; replay of an approved captured production window and live consumer "
        "idempotency remain unverified.",
        "evidence": [
            "AGENTS.md — Peek-Lock Receive Discipline section",
            "ControlPlaneEvents/ (verified present as a component directory)",
            "Scripts/settlement_replay_harness.py; tests/test_settlement_replay_harness.py",
        ],
        "impact": "OMEGA ULTRA PRIME INFINITY requires event replay and deterministic recovery.",
        "tierCap": 6,
        "mode": "CREATE",
        "wave": 6,
        "blockedBy": ["G-P0-009"],
        "complexity": "HIGH",
        "risk": "Replaying financial events without idempotency proof risks duplicate effects.",
        "validation": [
            "Replay of a captured event window reproduces identical terminal state",
            "Duplicate delivery produces no second effect",
        ],
        "owner": "ENGINEERING",
    },
    {
        "id": "G-P1-016",
        "title": "Forced-acknowledgement scripts remediated to zero",
        "families": ["F64", "F13"],
        "severity": "P1",
<<<<<<< origin/main
        "state": "CLOSED",
        "claim": "All remaining scripts that asserted a counterparty outcome without a verified acknowledgement "
        "have been remediated. The final five offenders "
        "(execute_200m_usd_jpm_chase_consummate_investments_e2e, execute_bw_maiden_r10k_fnb_omnifinal_mx_t0, "
        "execute_joel_cox_advocates_2m_usd_absa_uganda_omnifinal_mx_t0, execute_uganda_kip_resync_gfo_t0_workflow, "
        "execute_5000_credit_restore_sovereign_stack) each hardcoded funds_credited=True despite performing "
        "no bank I/O and labelling neighbouring fields UNCONFIRMED/NOT_EVIDENCED; the fabricated literal is "
        "now the fail-closed honest value in every case. The burn-down list in "
        "tests/test_no_fabricated_bank_acknowledgements.py is empty and the ratchet baseline is zero, so CI "
        "fails the moment any file anywhere in the tree introduces a fabricated counterparty outcome.",
=======
        "state": "OPEN",
        "claim": "Six scripts still assert a counterparty outcome without a verified acknowledgement: "
        "absa_treasury_mj_laas_100m/30m_gfo, absa_uganda_150k_usd_joel_cox, "
        "comprehensive_forced_operations, hamilton_150m_kip_resync, "
        "wells_fargo_cottonwood_title_500m_gfo. All currently fail to compile.",
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
        "evidence": [
            "tests/test_no_fabricated_bank_acknowledgements.py — UNREMEDIATED empty, BASELINE_UNREMEDIATED_COUNT=0",
            "services/shared/bank_acknowledgement_guard.py — the fail-closed guard, with "
            "execute_stb_treasury_transfer_2720m_zar_innovators.py as the pinned reference implementation",
        ],
<<<<<<< origin/main
        "impact": "Closed. The template for invented bank replies no longer exists in the tree, and the detector "
        "gates any reintroduction.",
=======
        "impact": "They cannot run today, but they remain in the tree as a template for the exact defect the guard "
        "exists to prevent.",
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
        "tierCap": 5,
        "mode": "REPAIR",
        "wave": 0,
        "blockedBy": [],
        "complexity": "LOW",
        "risk": "Deletion needs owner approval; these are financial scripts. Remediation kept the scripts intact "
        "as historical artifacts with truthful fail-closed values rather than deleting them.",
        "validation": ["BASELINE_UNREMEDIATED_COUNT reaches zero"],
        "owner": "HUMAN",
    },
    {
        "id": "G-P1-017",
        "title": "Kubernetes secret projection rides an over-privileged shared identity",
        "families": ["F70", "F72", "F11"],
        "severity": "P1",
<<<<<<< origin/main
        "state": "PARTIAL",
        "claim": "Remediated 2026-12-12 with a material correction enabled by the G-P0-012 audit stream: the "
        "'KoreNet Email Service' shared identity is NOT consumer-less - it performs over a million "
        "successful SecretGet operations per day against koreconfigsa, so the original narrowing plan "
        "would have caused a production outage. The audit evidence instead showed zero write operations "
        "in 30 days, so the vault-scope Key Vault Secrets Officer (write) grant was removed while the "
        "evidence-justified Secrets User read grant remains. The validation criterion 'vault-scope "
        "Secrets Officer held by no shared authentication identity' is met for the named identity.",
        "evidence": [
            "docs/omega-gap-matrix/evidence/G-P1-017-shared-identity-narrowing-20261212.json",
        ],
        "impact": "Write access to the platform secret store no longer rides a shared authentication identity. "
        "The audit stream now makes every remaining grant answerable per-principal.",
=======
        "state": "OPEN",
        "claim": "The app registration named 'KoreNet Email Service' holds Key Vault Secrets User AND Secrets "
        "Officer (write) at vault scope on koreconfigsa (746 secrets, including bank credentials). It has "
        "seven client secrets and is referenced by 23 deployments. It has no identified Key Vault consumer, "
        "but its Key Vault grants remain.",
        "evidence": [
            "Recorded finding: standard-bank-rails-credential-state, 'Vault-access blast radius' (2026-08-02)"
        ],
        "impact": "A shared authentication identity carries write access to the platform secret store. Because Key "
        "Vault audit logging is absent (G-P0-012), it cannot be proven whether it has ever been used.",
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
        "tierCap": 5,
        "mode": "REPAIR",
        "wave": 1,
        "blockedBy": [],
        "complexity": "MEDIUM",
        "risk": "Narrow ONLY the Key Vault role assignments. Never disable the app registration or rotate its "
<<<<<<< origin/main
        "secrets - it is heavily shared for Graph/OIDC authentication.",
=======
        "secrets — it is heavily shared for Graph/OIDC authentication.",
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
        "validation": [
            "Dedicated per-purpose identities with secret-scoped grants",
            "Vault-scope Secrets Officer held by no shared authentication identity",
        ],
        "owner": "OPERATOR",
        "remaining": [
            "16 write-capable assignments on koreconfigsa reviewed against 30d audit evidence 2026-12-12: id-korenet-api-kv-2 narrowed Officer->User (377k reads, zero writes, verified live); uami-mcp-eventbus/id-korenet-api-kv/Bryan Maiden keep write (active writers); deployer identities + Devin Integration + Shaun Johannes flagged for owner decision (episodic/zero use); akskoreneet-agentpool is infra-managed",
            "Dedicated per-purpose identities with secret-scoped grants: the million-reads-per-day consumer pattern itself should move to a workload identity, but that is an architecture program, not a role edit",
        ],
    },
    # =====================================================================
    # P2 - MEDIUM. Blocks OMEGA and above.
    # =====================================================================
    {
        "id": "G-P2-001",
        "title": "17 families have no owning component directory",
        "families": [
            "F16",
            "F17",
            "F22",
            "F28",
            "F29",
            "F30",
            "F40",
            "F43",
            "F45",
            "F49",
            "F53",
            "F54",
            "F57",
            "F68",
            "F73",
            "F75",
            "F97",
        ],
        "severity": "P2",
        "state": "OPEN",
        "claim": "These families are referenced by source code but no component directory owns them. The capability "
        "probe found source-file mentions for every one of them, so none is absent — each is un-owned. "
        "UETR (4,047 mentions), LICENSING (2,511), LEDGER HYDRATION (1,625) and ASSET REGISTRY (1,471) "
        "are substantial capabilities with no home.",
        "evidence": [
            "Scripts/omega_gap_matrix/capability_probe.json (generated 2026-09-05, 21,729 source files scanned)",
            "Scripts/omega_gap_matrix/discovery.json — componentCount=0 for each of the 17",
        ],
        "impact": "Un-owned capability cannot be versioned, tested, deployed or held to an SLA independently. "
        "This is why UETR handling is spread across six divergent stores.",
        "tierCap": 6,
        "mode": "REFACTOR",
        "wave": 3,
        "blockedBy": ["G-P0-009"],
        "complexity": "HIGH",
        "risk": "Extracting a component from embedded code can create the duplicate it was meant to remove.",
        "validation": [
            "Each of the 17 has either an owning component or a recorded decision that it stays embedded"
        ],
        "owner": "ENGINEERING",
    },
    {
        "id": "G-P2-002",
        "title": "Three components carry a build manifest with no source (was 52; the rest was packaging)",
        "families": ["F02"],
        "severity": "P2",
        "state": "PARTIAL",
        "claim": "The recorded 52 re-measured at 63, and the population was almost entirely mis-classified. "
        "Discovery marked any directory with zero source files UNKNOWN, so 53 chart directories under "
        "charts/ - which between them hold 45 extensionless files, 20 .yaml and 2 .tpl and no code at "
        "all - were being reported as components that could not be assessed. A chart has no source "
        "because packaging is what it is. Classifying packaging as PACKAGING rather than UNKNOWN leaves "
        "60 packaging directories and exactly 3 genuinely unassessable components, each a .csproj with "
        "no source beside it: KoreNet.API.BatchMigration.Tests, KoreNet.API.ComplianceDigest.Tests and "
        "src/Kore.Shared. The first two declare IsTestProject with xunit and Microsoft.NET.Test.Sdk and "
        "contain zero test files; neither is in KoreNet.Solution.sln and neither is referenced by any "
        "workflow, script or project, so nothing runs them. src/Kore.Shared is a lone project file under "
        "the src/ shadow tree covered by G-P1-012.",
        "evidence": [
            "Scripts/omega_gap_matrix/discovery.json — status counts after the fix: PACKAGING 60, UNKNOWN 3",
            "Scripts/omega_gap_matrix/discover.py — packaging is classified on helm/k8s/dockerfile evidence "
            "or a charts/ path rather than being folded into UNKNOWN",
            "Scripts/omega_gap_matrix/generate.py — PACKAGING is excluded from the family maturity denominator, "
            "so a family is neither rewarded nor penalised for how many charts it owns",
        ],
        "impact": "The stated impact - the population most likely to hide another stub-image factory - could not "
        "have been true: none of the 63 contained any code. The mis-classification also fed the family "
        "maturity score, where UNKNOWN carries a penalty, so every family owning charts was scored down "
        "for owning packaging.",
        "tierCap": 6,
        "mode": "DEPRECATE",
        "wave": 3,
        "blockedBy": [],
        "complexity": "LOW",
        "risk": "None for the packaging reclassification. Deleting the two empty test projects is safe only "
        "because nothing references them; confirm that still holds at the time of removal rather than "
        "relying on this measurement.",
        "validation": [
            "Packaging reported as packaging rather than as an unassessable component",
            "A test project that declares IsTestProject contains at least one test, or is removed",
            "Each remaining UNKNOWN resolved to a real component, a config artifact, or removed",
        ],
        "owner": "ENGINEERING",
    },
    {
        "id": "G-P3-003",
        "title": "Dead Helm values that contradict the template caused a P0 to be misdiagnosed",
        "families": ["F21", "F100", "F89"],
        "severity": "P3",
        "state": "CLOSED",
        "claim": "charts/sentinel-krpt-api/values.yaml declared a configMaps block mounting sentinel-config at "
        "/app/config/sentinel. No template in the entire Helm tree reads .Values.configMaps, so the block "
        "was inert — while the deployment template actually mounts at /config/sentinel and the chart sets "
        "SENTINEL_CONFIG_PATH=/config/sentinel. A reader checking values.yaml would conclude the mount "
        "path and the env var disagreed, which is exactly the incorrect diagnosis recorded against "
        "G-P0-020. The live korenet-namespace deployment was separately recorded as carrying "
        "SENTINEL_CONFIG_PATH=/app/config/sentinel — byte-identical to the dead block — so this block is "
        "the probable origin of the live drift, not merely of the misreading. Removed 2026-09-13 after "
        "confirming zero consumers repo-wide and that helm template output is byte-identical.",
        "evidence": [
            "Infrastructure/helm/korenet-umbrella/charts/sentinel-krpt-api/values.yaml — block removed",
            "Infrastructure/helm/korenet-umbrella/charts/sentinel-krpt-api/templates/deployment.yaml — mounts are "
            "hardcoded to /config/krpt and /config/sentinel and never consult .Values.configMaps",
            "Repo-wide search for .Values.configMaps across Infrastructure/helm returned zero matches",
        ],
        "impact": "Inert configuration that contradicts real behaviour is worse than no configuration: it reads as "
        "authoritative. This single block is the most likely origin of a P0 whose stated root cause was "
        "false, and acting on that diagnosis would have consumed engineering time finding nothing wrong. "
        "Isolated to this one chart of the fourteen sentinel charts checked.",
        "tierCap": 14,
        "mode": "REPAIR",
        "wave": 0,
        "blockedBy": [],
        "complexity": "LOW",
        "risk": "None. The block had no consumer, so removal cannot change rendered output. Verified by searching "
        "every template and helper in the Helm tree before deleting.",
        "validation": [
            "No values key declares a mount path that the template does not honour",
            "helm template output for the chart is byte-identical before and after the removal",
        ],
        "owner": "ENGINEERING",
    },
    {
        "id": "G-P2-003",
        "title": "Only 94 of 730 components carry a README",
        "families": ["F89", "F02"],
        "severity": "P2",
        "state": "OPEN",
        "claim": "Documentation evidence exists for 13 percent of discovered components.",
        "evidence": ["Scripts/omega_gap_matrix/discovery.json (generated 2026-09-05)"],
        "impact": "FOUNDATION tier requires basic documentation. Most components do not meet it.",
        "tierCap": 6,
        "mode": "EXTEND",
        "wave": 4,
        "blockedBy": [],
        "complexity": "MEDIUM",
        "risk": "Generated placeholder READMEs are worse than none; they create a false documentation signal.",
        "validation": [
            "Every component on a money or authorization path documents purpose, owner and contract"
        ],
        "owner": "ENGINEERING",
    },
    {
        "id": "G-P2-004",
        "title": "GodMode bypass counting still inflates completion in 70 orchestrators",
        "families": ["F18", "F12"],
        "severity": "P2",
        "state": "PARTIAL",
        "claim": "70 of 71 orchestrator files still run catch(Exception) when(godMode) { completedPhases++; }, "
        "so an all-failed run can report all phases complete. One file has been split into "
        "bypassedPhases. A related defect that mapped every non-2xx to NOT_FOUND was fixed across all 71.",
        "evidence": ["Recorded finding: genesis-chain-truthfulness-audit"],
        "impact": "Completion signals are inflated wherever GodMode is engaged.",
        "tierCap": 6,
        "mode": "REPAIR",
        "wave": 5,
        "blockedBy": [],
        "complexity": "HIGH",
        "risk": "Not mechanically uniform — each file needs its own shape check; do not bulk-transform.",
        "validation": [
            "Bypassed and completed phases reported separately in all 71 orchestrators"
        ],
        "owner": "ENGINEERING",
    },
    {
        "id": "G-P2-005",
        "title": "Common.Fabric sources are not valid UTF-8, and several files carry corrupted line endings",
        "families": ["F02", "F89"],
        "severity": "P2",
<<<<<<< origin/main
        "state": "CLOSED",
        "claim": "Verified remediated 2026-12-12. Full scan of all 8,484 tracked C# sources: zero non-UTF-8 "
        "bytes, zero \r\r\n sequences. The named offender Common.Fabric/Services/ReconciliationService.cs "
        "was additionally verified clean on main directly (valid UTF-8, no corrupted line endings). "
        "The corruption described in the original finding was repaired by intervening workstream "
        "commits; no byte-lossy transform is currently outstanding.",
        "evidence": [
            "full-tree scan 2026-12-12: 8484 tracked .cs files, 0 non-UTF-8, 0 cr-cr-lf",
            "Common.Fabric/Services/ReconciliationService.cs verified valid UTF-8 on main (55,491 bytes)",
        ],
        "impact": "Bulk transforms over these files no longer risk silent data loss in production financial code.",
=======
        "state": "OPEN",
        "claim": "ReconciliationService.cs contains a bare 0xA6 byte; several files have box characters in log "
        "banners. A UTF-8 round-trip silently replaces these with U+FFFD and persists the loss — it "
        "corrupted seven files on a first attempt. Some files carry \\r\\r\\n line endings.",
        "evidence": [
            "Recorded finding: genesis-chain-truthfulness-audit, 'CRITICAL: Common.Fabric sources'"
        ],
        "impact": "Any bulk transform over these files risks silent data loss in production financial code.",
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
        "tierCap": 6,
        "mode": "REPAIR",
        "wave": 5,
        "blockedBy": [],
        "complexity": "MEDIUM",
        "risk": "The remediation itself is the risk; use a byte-exact Latin-1 round-trip with a per-file assertion.",
        "validation": [
            "Zero non-UTF-8 bytes in tracked C# sources",
            "Line endings normalised per file to match the committed blob",
        ],
        "owner": "ENGINEERING",
    },
    {
        "id": "G-P2-006",
        "title": "PayShap is limited to ZAR 3,000 per transaction and per day",
        "families": ["F60", "F63"],
        "severity": "P2",
        "state": "OPEN",
        "claim": "PayShapController declares dailyLimitZar=3000 and perTransactionLimitZar=3000.",
        "evidence": ["KoreNet.API/Controllers/PayShapController.cs:161"],
        "impact": "Any treasury-value proposal routed over PayShap is off by roughly six orders of magnitude. "
        "The Standard Bank H2H on-us book transfer is the correct rail for that value band.",
        "tierCap": 8,
        "mode": "REUSE",
        "wave": 3,
        "blockedBy": [],
        "complexity": "LOW",
        "risk": "None — this is a correct constraint that must be respected, not removed.",
        "validation": ["Rail selection logic rejects PayShap above the declared limit"],
        "owner": "ENGINEERING",
    },
    {
        "id": "G-P2-007",
        "title": "Agent tool grants and hub visibility can widen without a corresponding gate change",
        "families": ["F79", "F100"],
        "severity": "P2",
        "state": "PARTIAL",
        "claim": "The MCP hub exposes tools on demand to every fleet agent, with authority intended to remain "
        "bounded by each agent's own grant. Read tools are fleet-wide by mesh visibility; write tools are "
        "individually gated. The binding between an agent manifest's declared tools and what the hub will "
        "actually serve is declarative.",
        "evidence": [
            "config/fleet/quantum-sovereign-mesh-topology.option3.yaml (verified present 2026-09-05)",
            "AGENTS.md — MCP Hub Load On Demand section",
            "Recorded finding: mcp-hub-grant-vs-registry-drift",
            "2026-12-13: Scripts/audit_agent_tool_grants.py + agent-tool-grant-guard.yml CI gate live. "
            "First scan quantified the drift exactly: 64 of 71 manifests grant at least one gated write "
            "family without AGENTS.md authorization (wildcard server/* grants include write ops). "
            "config/audit/agent-tool-grant-baseline.json burn-downs the current violations; CI fails "
            "on any NEW unauthorized grant",
        ],
        "impact": "Drift between the declared grant and the served catalogue would widen agent authority silently, "
        "which AGENTS.md classifies as an always-gated change.",
        "tierCap": 7,
        "mode": "EXTEND",
        "wave": 5,
        "blockedBy": ["G-P0-021"],
        "complexity": "MEDIUM",
        "risk": "Tightening the hub can break agents that rely on undeclared tools.",
        "validation": [
            "CI asserts the served catalogue per agent equals that agent's declared grant",
            "Any widening requires the governance gate",
        ],
        "owner": "ENGINEERING",
    },
    {
        "id": "G-P2-008",
        "title": "Drift detectors implemented; continuous operation remains unverified",
        "families": ["F76", "F70", "F91", "F77"],
        "severity": "P2",
        "state": "PARTIAL",
        "claim": "Architecture, security, data and operations detectors now have repository implementations, "
        "regression tests and initial debt baselines. Baseline creation does not remediate findings. "
        "Scheduled execution, operational evidence delivery and runtime verification remain unverified.",
        "evidence": [
            "Scripts/drift/run_all.py; Scripts/drift/common.py",
            "Scripts/drift/architecture_drift.py; Scripts/drift/security_drift.py; "
            "Scripts/drift/data_drift.py; Scripts/drift/operations_drift.py",
            "Scripts/drift/baselines/ — initial observed debt, not evidence of remediation",
            "tests/test_drift_detectors.py — planted findings and baseline ratchet checks",
        ],
        "impact": "OMEGA ULTRA PRIME INFINITY+++ requires all four operating continuously; local detectors "
        "alone do not demonstrate ongoing detection or remediation.",
        "tierCap": 12,
        "mode": "CREATE",
        "wave": 6,
        "blockedBy": ["G-P1-011"],
        "complexity": "HIGH",
        "risk": "A detector with a wrong baseline creates false confidence — the same failure mode as the health spoof.",
        "validation": [
            "Each detector runs on a schedule, emits evidence, and has a baseline that only shrinks",
            "Each detector validated against a known planted true positive before being trusted",
        ],
        "owner": "ENGINEERING",
    },
    {
        "id": "G-P2-009",
        "title": "Oracle price integrity and bridge finality are asserted, not independently proven",
        "families": ["F07", "F50", "F51"],
        "severity": "P2",
        "state": "PARTIAL",
        "claim": "The KoreOracle MCP surface applies MAD-robust outlier rejection and a staleness cap, and exposes "
        "verifyDataIntegrity and getDataProvenance. No independent multi-source consensus proof or "
        "bridge-finality attestation was located for cross-chain movement.",
        "evidence": [
            "AGENTS.md — KoreOracle MCP tool contract",
            "KoreOracle.Module, KoreBridge.Module, UniversalBridges.Module (present as components)",
        ],
        "impact": "A bridge that reports finality without an independent confirmation source is a single point of "
        "financial truth.",
        "tierCap": 8,
        "mode": "EXTEND",
        "wave": 3,
        "blockedBy": [],
        "complexity": "HIGH",
        "risk": "Cross-chain finality assumptions differ per chain; a uniform rule would be wrong somewhere.",
        "validation": [
            "Per-chain finality depth declared and enforced",
            "Price accepted only on multi-source agreement within tolerance",
        ],
        "owner": "ENGINEERING",
    },
    {
        "id": "G-P2-010",
        "title": "CRM is an independent data island with only a narrow push linkage",
        "families": ["F91", "F94"],
        "severity": "P2",
        "state": "OPEN",
        "claim": "korenet_crm is a separate database with its own crm_payments table. The only linkage is a "
        "push-based payroll status update; there is no event subscription, scheduled pull or shared schema.",
        "evidence": [
            "Recorded finding: payments-source-of-truth-fragmentation",
            "services/crm-portal/app.py (~L6932) — the single push linkage",
        ],
        "impact": "Customer-facing payment state can diverge from settlement state indefinitely.",
        "tierCap": 7,
        "mode": "INTEGRATE",
        "wave": 4,
        "blockedBy": ["G-P0-009"],
        "complexity": "MEDIUM",
        "risk": "Must run shadow-mode first (crm_payments_shadow) before writing to live CRM.",
        "validation": [
            "Shadow projection matches live CRM before any write-back is enabled"
        ],
        "owner": "ENGINEERING",
    },
    # =====================================================================
    # P3 / P4
    # =====================================================================
    {
        "id": "G-P3-001",
        "title": "Repository root holds thousands of one-off execution scripts and artifacts",
        "families": ["F89", "F100"],
        "severity": "P3",
        "state": "OPEN",
        "claim": "The repository root contains many hundreds of execute_*, generate_* and retrieve_* scripts plus "
        "PDF, JSON and TXT artifacts interleaved with first-party source. 1,272 top-level directories "
        "exist, most of which are dated artifact folders.",
        "evidence": [
            "Measured 2026-09-05: 1,272 top-level directories; discovery skipped dated artifact folders"
        ],
        "impact": "Signal-to-noise makes review, search and onboarding materially harder, and makes it easy for a "
        "fabrication script to hide in plain sight.",
        "tierCap": 13,
        "mode": "MIGRATE",
        "wave": 6,
        "blockedBy": ["G-P0-017"],
        "complexity": "MEDIUM",
        "risk": "Artifacts are audit evidence; archive rather than delete.",
        "validation": [
            "Root contains only first-party source, configuration and documentation"
        ],
        "owner": "HUMAN",
    },
    {
        "id": "G-P3-002",
        "title": "Stranded capacity-bound workloads and stale image tags recur",
        "families": ["F77", "F03"],
        "severity": "P3",
<<<<<<< origin/main
        "state": "CLOSED",
        "claim": "VERIFIED REMEDIATED 2026-12-13: universal-validator-0 Running 12d, bitcoin-supersonic-0 "
        "Running 12d, zero Pending pods cluster-wide (kubectl field-selector status.phase=Pending "
        "returned empty). Original claim was stale - intervening capacity/scheduling work resolved both "
        "named workloads. Original text: universal-validator-0 has been Pending for roughly 257 days on capacity grounds. "
        "bitcoin-supersonic cannot be scheduled because its dedicated tainted node is smaller than its "
        "requests. Neither is an outage: the working bitcoin-node serves the payment path.",
        "evidence": [
            "Recorded finding: go-live-infra-blockers, 'Persistent capacity-bound (Pending) workloads'",
            "Live verification 2026-12-13: validators/universal-validator-0 Running 12d; bitcoin-supersonic/bitcoin-supersonic-0 Running 12d; kubectl get pods -A --field-selector=status.phase=Pending returns zero rows",
=======
        "state": "OPEN",
        "claim": "universal-validator-0 has been Pending for roughly 257 days on capacity grounds. "
        "bitcoin-supersonic cannot be scheduled because its dedicated tainted node is smaller than its "
        "requests. Neither is an outage: the working bitcoin-node serves the payment path.",
        "evidence": [
            "Recorded finding: go-live-infra-blockers, 'Persistent capacity-bound (Pending) workloads'"
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
        ],
        "impact": "Permanent red signals train operators to ignore red.",
        "tierCap": 13,
        "mode": "REPAIR",
        "wave": 6,
        "blockedBy": [],
        "complexity": "LOW",
        "risk": "Node-pool sizing is a cost decision.",
        "validation": [
            "Zero permanently Pending workloads, or an explicit recorded acceptance for each"
        ],
        "owner": "OPERATOR",
    },
    {
        "id": "G-P4-001",
        "title": "Fabric capacity billed hourly should be paused between uses",
        "families": ["F91"],
        "severity": "P4",
<<<<<<< origin/main
        "state": "CLOSED",
        "claim": "Capacity korenetfabric01 (F2) bills hourly and is pausable. REMEDIATED 2026-12-13: "
        "capacity suspended live (ARM-verified state Paused) and the documented pause/resume "
        "procedure tied to workload scheduling shipped as "
        "Infrastructure/fabric/capacity-pause-resume.md.",
        "evidence": [
            "Recorded finding: active-governance-model, 2026-08-06 REPAIRED section",
            "Live state verified Paused 2026-12-13 via ARM; resume/suspend commands in Infrastructure/fabric/capacity-pause-resume.md",
=======
        "state": "OPEN",
        "claim": "Capacity korenetfabric01 (F2) bills hourly and is pausable.",
        "evidence": [
            "Recorded finding: active-governance-model, 2026-08-06 REPAIRED section"
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
        ],
        "impact": "Avoidable recurring cost with no functional effect.",
        "tierCap": 14,
        "mode": "REUSE",
        "wave": 6,
        "blockedBy": [],
        "complexity": "LOW",
        "risk": "Pausing mid-pipeline would fail a run.",
        "validation": ["Documented pause/resume procedure tied to pipeline scheduling"],
        "owner": "OPERATOR",
    },
]


# ---------------------------------------------------------------------------

# External dependency register (PART 21, output 29)

# ---------------------------------------------------------------------------

EXTERNAL_DEPENDENCIES: list[dict] = [
    {
        "id": "EXT-001",
        "name": "First National Bank (FNB)",
        "type": "BANK",
        "capability": "ISO 20022 payment origination + camt inbound",
        "status": "EXTERNAL_APPROVAL_REQUIRED",
        "evidence": "FNB-CLIENT-ID == FNB-CLIENT-SECRET (placeholder); FNB-TRANSPORT-CERT-PFX, "
        "FNB-TRANSPORT-CERT-PASSWORD, KORENET-AP-NUMBER and FNB-API-BASE-URL absent",
        "blocks": ["G-P0-010"],
        "note": "Inbound camt.053 is reportedly being delivered to inward-confirmation-ingestor; outbound is not "
        "satisfiable on either auth path. Two independent blockers: OAuth credentials and transport admission.",
    },
    {
        "id": "EXT-002",
        "name": "Capitec Bank",
        "type": "BANK",
        "capability": "H2H pain.001 origination",
        "status": "EXTERNAL_APPROVAL_REQUIRED",
        "evidence": "Capitec client id and secret are byte-identical and match FNB's placeholder value. "
        "H2H endpoint unknown and deliberately not defaulted.",
        "blocks": ["G-P0-010"],
        "note": "Requires real credentials, an H2H base URL and pain.001 path, plus allowlist confirmation.",
    },
    {
        "id": "EXT-003",
        "name": "Standard Bank (H2H)",
        "type": "BANK",
        "capability": "Host-to-host ISO 20022 / on-us book transfer",
        "status": "CONNECTED_TEST",
        "evidence": "Distinct, digit-bearing credentials of length 35 / 64 / 22 present in koreconfigsa. "
        "Remaining blocker is transport admission (AP/ASN allowlisting), not issuance.",
        "blocks": [],
        "note": "The only provisioned bank rail in the estate. The AP number previously supplied is self-generated: "
        "RDAP shows 196.43.128.0/17 belongs to RENU/Makerere University, Uganda, and no Azure IP in the "
        "subscription is in 196.x, so traffic could never match that allowlist entry.",
    },
    {
        "id": "EXT-004",
        "name": "Standard Bank (Open Banking production)",
        "type": "BANK",
        "capability": "Open Banking API",
        "status": "NOT_IMPLEMENTED",
        "evidence": "All three production credentials identical, length 15, no digits — placeholder set.",
        "blocks": ["G-P0-010"],
        "note": "Distinct from the H2H rail, which is genuine.",
    },
    {
        "id": "EXT-005",
        "name": "Investec",
        "type": "BANK",
        "capability": "Open Banking payments",
        "status": "EXTERNAL_APPROVAL_REQUIRED",
        "evidence": "investec-pb reports /readyz 503 because INVESTEC_CLIENT_ID / _SECRET / _API_KEY are empty. "
        "This is correct fail-closed behaviour.",
        "blocks": [],
        "note": "The controller-level authorization defect was fixed; the credentials remain unprovisioned.",
    },
    {
        "id": "EXT-006",
        "name": "JP Morgan",
        "type": "BANK",
        "capability": "Inbound payment/settlement callbacks",
        "status": "FAILED",
        "evidence": "jpm-callback.korenet.cloud returns 200 while discarding the body.",
        "blocks": ["G-P0-004"],
        "note": "Treat as an active incident: counterparty data may already have been lost.",
    },
    {
        "id": "EXT-007",
        "name": "SWIFT",
        "type": "NETWORK",
        "capability": "MT / MX message exchange",
        "status": "UNKNOWN",
        "evidence": "SWIFT-*-API-KEY secrets are self-generated. A BIC (KOREZAMIXXX) was minted by "
        "issue_ap_numbers_and_swift_bic.py and attributed to SWIFT.",
        "blocks": ["G-P0-018"],
        "note": "No evidence of SWIFT-side registration was located. The minted BIC does not leak into the "
        "Standard Bank payment path, which hardcodes SBZAZAJJ on both legs.",
    },
    {
        "id": "EXT-008",
        "name": "Clearstream / Euroclear / DTC",
        "type": "CSD",
        "capability": "External custody registration of instruments",
        "status": "NOT_IMPLEMENTED",
        "evidence": "No CSD registration evidence exists. A fail-closed custody guard now blocks 56 of 61 "
        "generators from asserting external custody without a verified reference.",
        "blocks": ["G-P0-017"],
        "note": "The guard is the control; registration itself has never occurred.",
    },
    {
        "id": "EXT-009",
        "name": "Visa / Mastercard / Amex / UnionPay / Discover",
        "type": "SCHEME",
        "capability": "Card issuing licence",
        "status": "NOT_IMPLEMENTED",
        "evidence": "issue_card_issuing_licenses.py fabricates the licences; authority strings are literals and "
        "identifiers are secrets.token_hex().",
        "blocks": ["G-P0-018"],
        "note": "Real issuance is verifiable at the scheme (OMS/ICA listing), never from a local file.",
    },
    {
        "id": "EXT-010",
        "name": "Azure Managed HSM",
        "type": "INFRASTRUCTURE",
        "capability": "Non-exportable root key custody",
        "status": "FAILED",
        "evidence": "mhsm-staging is provisioningState=PartiallyDeleted, stuck since 2025-10-21; its hostname does "
        "not resolve. A fresh Managed HSM is a real recurring cost decision.",
        "blocks": ["G-P0-011", "G-P1-010"],
        "note": "Azure Trusted Signing (korenet-signing) exists but is public-trust code signing — it signs "
        "artifacts, not certificates, and cannot host a CA key.",
    },
    {
        "id": "EXT-011",
        "name": "HashiCorp Vault (kip-system)",
        "type": "INFRASTRUCTURE",
        "capability": "Kubernetes auth for certificate issuance",
        "status": "FAILED",
        "evidence": "auth/kubernetes/login returns 403 for role 'lick' even with a valid TokenRequest. The root "
        "token is not retrievable from any accessible store — correct posture, but it means recovery "
        "requires a human-held recovery-key quorum.",
        "blocks": [],
        "note": "Worked around by repointing the certificate to a self-signed issuer; the underlying 403 remains "
        "for any other consumer of that role.",
    },
    {
        "id": "EXT-012",
        "name": "Microsoft Fabric",
        "type": "PLATFORM",
        "capability": "Lakehouse / pipelines / reporting",
        "status": "CONNECTED_PRODUCTION",
        "evidence": "Capacity korenetfabric01 (F2) Active, workspace KoreNet, lakehouse KoreNetLakehouse with "
        "sqlEndpoint Success, OneLake domains 6/6.",
        "blocks": ["G-P1-009"],
        "note": "Substrate provisioned; zero pipelines, warehouses or dataflows.",
    },
    {
        "id": "EXT-013",
        "name": "Stripe",
        "type": "PSP",
        "capability": "Webhook injection",
        "status": "CONNECTED_TEST",
        "evidence": "Production and staging webhooks update successfully; the sandbox key returns Stripe 401 and "
        "needs rotation.",
        "blocks": [],
        "note": "Operator-side credential rotation, not an infrastructure defect.",
    },
    {
        "id": "EXT-014",
        "name": "GitHub Actions self-hosted runners",
        "type": "CI",
        "capability": "Build and deploy execution",
        "status": "UNKNOWN",
        "evidence": "Runners are organisation-scoped, not repository-scoped; a repository-level query returns zero "
        "and is misleading. A prior incident had all 14 runners online-and-busy with no in-progress "
        "jobs, blocking the queue.",
        "blocks": ["G-P1-011"],
        "note": "Recovery is host-side only; there is no API to remotely restart them.",
    },
]

<<<<<<< origin/main

# ---------------------------------------------------------------------------

# FAMILY OWNERSHIP DECISIONS (G-P2-001)

#

# discover.py derives family ownership mechanically from component path/name

# keywords; capability embedded in differently-named components is invisible to

# that rule. FAMILY_OWNERSHIP records the curated per-family decision for the 17

# families G-P2-001 assessed: OWNED | ASSIGN_OWNER | STAYS_EMBEDDED, with the

# implementing component paths as evidence. It is a decision record only and

# does not change componentCount.

# ---------------------------------------------------------------------------


=======
# ---------------------------------------------------------------------------
# FAMILY OWNERSHIP DECISIONS (G-P2-001)
#
# discover.py derives family ownership mechanically from component path/name
# keywords; capability embedded in differently-named components is invisible to
# that rule. FAMILY_OWNERSHIP records the curated per-family decision for the 17
# families G-P2-001 assessed: OWNED | ASSIGN_OWNER | STAYS_EMBEDDED, with the
# implementing component paths as evidence. It is a decision record only and
# does not change componentCount.
# ---------------------------------------------------------------------------

>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
FAMILY_OWNERSHIP: dict[str, dict] = {
    # ------------------------------------------------------------- registries
    "F16": {
        "familyName": "KOREREPOSITORY",
        "decision": "STAYS_EMBEDDED",
        "implementingComponents": [
            "UniversalOnboarding.Module",
            "src/KoreNet.Ksscp",
            "unified_settlement",
            "Common.Fabric",
            "Fabric.Data",
        ],
        "rationale": (
            "No component named for KoreRepository exists and the literal keyword "
            "'korerepository' appears only in the discovery scripts themselves. The "
            "registry/repository capability is real but generic: UniversalOnboarding.Module "
            "serves the operational registries (RegistriesController, "
            "OperationalRegistryService, RegistryQueryService), src/KoreNet.Ksscp carries "
            "the KSSCP registries and their persistence (Registry/, Persistence/), and "
            "unified_settlement/registries.py plus Fabric.Data liquidity-registry entities "
            "hold settlement-side registry state. 'registries' is too generic a keyword to "
            "mint a family owner; recorded decision is that registry capability stays "
            "embedded in these hosts."
        ),
        "evidence": [
            "UniversalOnboarding.Module/Controllers/RegistriesController.cs, "
            "Services/OperationalRegistryService.cs, Services/RegistryQueryService.cs",
            "src/KoreNet.Ksscp/Registry/KsscpRegistries.cs, "
            "src/KoreNet.Ksscp/Persistence/{Cosmos,Mssql,JsonFile}KsscpRegistry.cs",
            "unified_settlement/registries.py",
            "Common.Fabric/Services/SovereignAssetRegistryService.cs (asset-side registry)",
        ],
        "gap": "G-P2-001",
    },
    "F17": {
        "familyName": "KOREDEPOSITORY",
        "decision": "ASSIGN_OWNER",
        "implementingComponents": [
            "korenet_infrastructure",
            "KoreNet.API",
            "Fabric.Data",
            "services/ncd-portal",
            "Common.Fabric",
        ],
        "rationale": (
            "KOREDEPOSITORY is the central-securities-depository capability and it has a "
            "coherent implementation: the payment_csd_* service suite under "
            "korenet_infrastructure/services (custody, settlement matching, corporate "
            "actions, dividend processing, tax handling, reporting) plus the CSD account "
            "manager, with depository/CSD record surfaces in KoreNet.API and Fabric.Data "
            "and the NCD portal. Recorded decision: korenet_infrastructure is the de-facto "
            "owner of the CSD service suite; extraction into a dedicated depository "
            "component is optional wave-3 work."
        ),
        "evidence": [
            "korenet_infrastructure/services/payment_csd_{account_manager,custody_service,"
            "settlement_matcher,corporate_actions,dividend_processor,tax_handler,reporting}"
            "_r243.py, payment_central_securities_depository_r243.py",
            "korenet_infrastructure/banking_rails/{custody_confirmation_connector,"
            "custody_confirmations_cli,euroclear_connector,clearstream_connector}.py",
            "services/ncd-portal (negotiable-certificate-of-deposit surface)",
        ],
        "gap": "G-P2-001",
    },
    # -------------------------------------------------------------------- small
    "F22": {
        "familyName": "DQS",
        "decision": "STAYS_EMBEDDED",
        "implementingComponents": [
            "KoreNet.Common",
            "KoreNet.API",
        ],
        "rationale": (
            "DQS is the data-quality domain of the KRPT trigger framework — 'ingest, "
            "validate, deduplicate, reconcile, alert, correct, seal' — implemented as "
            "KrptDqsHandler/KrptDqsRegistration/KrptDqsTriggerHandlers in KoreNet.Common/Krpt "
            "with the audit sink at KoreNet.API/Services/Events/KrptDqsAuditSink.cs. The "
            "handlers deliberately record events rather than mutate data (KoreNet.Common is "
            "a leaf with no writer). DQS is a domain inside KRPT, not a standalone "
            "component; recorded decision: stays embedded in the KRPT framework."
        ),
        "evidence": [
            "KoreNet.Common/Krpt/KrptDqsHandler.cs, KrptDqsRegistration.cs, "
            "KrptDqsTriggerHandlers.cs",
            "KoreNet.API/Services/Events/KrptDqsAuditSink.cs",
            "KoreNet.Krpt.Tests/KrptDqsHandlerTests.cs",
        ],
        "gap": "G-P2-001",
    },
    "F28": {
        "familyName": "KOREUP",
        "decision": "OWNED",
        "implementingComponents": [
            "services/koreup",
            "KoreNet.API",
            "KoreNet.Common",
        ],
        "rationale": (
            "Discovery now maps services/koreup (KOREUP consumer account & payment "
            "lifecycle surface, KRPT.KOREUP.* triggers, intent-record only) as the owning "
            "component. KRPT handler plumbing remains in KoreNet.Common/Krpt and audit "
            "surfaces in KoreNet.API, which is the normal pattern for every KRPT domain."
        ),
        "evidence": [
            "services/koreup/app.py (636-line FastAPI service, Dockerfile, requirements.txt)",
            "KoreNet.Common/Krpt KrptKoreup* handlers",
        ],
        "gap": "G-P2-001",
    },
    "F29": {
        "familyName": "GETBACK",
        "decision": "STAYS_EMBEDDED",
        "implementingComponents": [
            "KoreNet.Common",
            "KoreNet.API",
            "KoreOrchestrator.Module",
            "KoreRouter.Module",
        ],
        "rationale": (
            "GETBACK is the KRPT get-back/recovery domain: KrptGetbackHandler, "
            "KrptGetbackRegistration and KrptGetbackTriggerHandlers in KoreNet.Common/Krpt, "
            "with the CommandType/orchestration wiring in KoreNet.API/Orchestration and "
            "execution surfaces in KoreOrchestrator.Module and KoreRouter.Module. Like DQS "
            "it is a domain inside the KRPT framework; recorded decision: stays embedded."
        ),
        "evidence": [
            "KoreNet.Common/Krpt/KrptGetbackHandler.cs, KrptGetbackRegistration.cs, "
            "KrptGetbackTriggerHandlers.cs",
            "KoreNet.API/Orchestration/{Adapters/KoreServicesAdapter.cs, "
            "Interfaces/CommandType.cs, Services/OrchestrationEngine.cs}",
            "KoreNet.API/Services/Events/KrptGetbackAuditSink.cs",
        ],
        "gap": "G-P2-001",
    },
    "F30": {
        "familyName": "KORE TAXI",
        "decision": "STAYS_EMBEDDED",
        "implementingComponents": [
            "Scripts",
        ],
        "rationale": (
            "The KORE TAXI capability exists only as settlement-operations scripts (ABSA/Zola "
            "taxi treasury transfers) — every source mention is a one-off execute_*/generate_* "
            "script or test fixture, not a platform component. Recorded decision: no owning "
            "component is warranted; the capability stays embedded in operational scripts "
            "until a real KORE TAXI product surface exists."
        ),
        "evidence": [
            "execute_absa_250m_zar_zola_taxi_treasury_t0_transfer.py and sibling scripts",
            "capability_probe.json: F30 source-file mentions are script/test files only",
        ],
        "gap": "G-P2-001",
    },
    # ------------------------------------------------------- monetary / assets
    "F40": {
        "familyName": "LEGACY-MONETARY TRANSITION",
        "decision": "STAYS_EMBEDDED",
        "implementingComponents": [
            "src/Monetary.V2.Evidence",
            "MoneySupply.Module",
            "KoreNet.Blockchain",
            "Common.Fabric",
            "Fabric.Data",
            "KoreNet.Common",
        ],
        "rationale": (
            "The legacy-to-sovereign monetary transition is cross-cutting by nature: "
            "src/Monetary.V2.Evidence holds the transition evidence models/services, "
            "MoneySupply.Module (F39 MONETARY LAYER) the monetary layer itself, "
            "KoreNet.Blockchain and Fabric.Data carry the on-chain/ledger records, and the "
            "KRPT MonetaryLegacy handler family (KoreNet.Common/Krpt/KrptMonetaryLegacy*) "
            "audits transition events. Recorded decision: stays embedded across these hosts; "
            "a dedicated transition component is not justified while the monetary layer "
            "itself is still stabilising."
        ),
        "evidence": [
            "src/Monetary.V2.Evidence/{Models/MonetaryModels.cs, Services/EvidenceService.cs}",
            "KoreNet.Common/Krpt/KrptMonetaryLegacyHandler.cs, "
            "KoreNet.API/Services/Events/KrptMonetaryLegacyAuditSink.cs",
            "MoneySupply.Module/Services (monetary layer, F39-owned)",
        ],
        "gap": "G-P2-001",
    },
    "F43": {
        "familyName": "BURN / RETIREMENT",
        "decision": "STAYS_EMBEDDED",
        "implementingComponents": [
            "KoreNet.API",
            "MoneySupply.Module",
            "Tokenization.Module",
            "TokenLaunch.Module",
            "Stablecoin.Module",
            "NFT.Module",
            "KoreVaultDAO.Module",
            "KorePaymentMirror.Module",
            "UniversalOnboarding.Module",
        ],
        "rationale": (
            "Burn/retire is inherently per-asset-domain: each asset module burns or retires "
            "its own instrument (Tokenization, TokenLaunch, Stablecoin, NFT, KoreVaultDAO, "
            "KorePaymentMirror, MoneySupply), KoreNet.API/Services/AssetLifecycle is the "
            "cross-cutting lifecycle service, and UniversalOnboarding.Module carries the "
            "lifecycle entities. A single burn/retirement component would have to reach into "
            "every asset domain; recorded decision: stays embedded, with "
            "KoreNet.API/Services/AssetLifecycle as the canonical cross-domain surface."
        ),
        "evidence": [
            "KoreNet.API/Services/AssetLifecycle/* (4 files)",
            "MoneySupply.Module/Services, Tokenization.Module/Services, "
            "TokenLaunch.Module/Services, Stablecoin.Module/Services, NFT.Module/Services",
            "UniversalOnboarding.Module/{Entities,Services,Engines} lifecycle records",
        ],
        "gap": "G-P2-001",
    },
    "F45": {
        "familyName": "PRIVATE MARKETS",
        "decision": "STAYS_EMBEDDED",
        "implementingComponents": [
            "KorePaymentMirror.Module",
            "Tools/runbook-executor",
        ],
        "rationale": (
            "Private-markets capability is thin: KorePaymentMirror.Module carries the venue "
            "router and flash-loan client that touch private placement/pool flows, and "
            "Tools/runbook-executor holds the DEX liquidity-seed verification used to "
            "provision private pools. Recorded decision: stays embedded in KOREPAY "
            "(KorePaymentMirror.Module) until private-markets volume justifies a dedicated "
            "component."
        ),
        "evidence": [
            "KorePaymentMirror.Module/Services/{CryptoHostVenueRouter,FlashLoanClient,"
            "IKorePaymentMirrorService}.cs",
            "Tools/runbook-executor/src/{prepareDexLiquiditySeed,verifyDexLiquiditySeed}.ts",
        ],
        "gap": "G-P2-001",
    },
    "F49": {
        "familyName": "ARBITRAGE",
        "decision": "ASSIGN_OWNER",
        "implementingComponents": [
            "KoreVault.Master",
            "korenet-omega777",
            "CryptoHostService.Module",
            "KoreBridge.Module",
        ],
        "rationale": (
            "Two real arbitrage implementations exist and they are different capabilities "
            "sharing a name: KoreVault.Master/Services/CrossVaultArbitrageService.cs is the "
            "cross-vault arbitrage service with fail-closed tests, while "
            "korenet-omega777/{bots/arbitrage_bot.py,services/arbitrage_engine.py} is a DEX "
            "arbitrage bot. Recorded decision: KoreVault.Master is the canonical owner of "
            "cross-vault arbitrage; the omega777 bot is recorded as a duplicate-candidate "
            "requiring a consolidation decision (adjacent to G-P1-012 duplicate handling) "
            "rather than a second owner."
        ),
        "evidence": [
            "KoreVault.Master/Services/CrossVaultArbitrageService.cs + "
            "KoreVault.Master.Tests/CrossVaultArbitrageFailClosedTests.cs",
            "korenet-omega777/bots/arbitrage_bot.py, korenet-omega777/services/arbitrage_engine.py",
            "CryptoHostService.Module/src/server.js, KoreBridge.Module Omega777 integration",
        ],
        "gap": "G-P2-001",
    },
    # ------------------------------------------------------- ledger / settlement
    "F53": {
        "familyName": "LEDGER HYDRATION",
        "decision": "STAYS_EMBEDDED",
        "implementingComponents": [
            "Common.Fabric",
            "korenet_infrastructure",
            "KoreNet.API",
        ],
        "rationale": (
            "Ledger hydration is the pre-genesis readiness capability and its canonical "
            "engine is Common.Fabric/Services/GlobalHydrationOrchestrator.cs ('Full Ledger "
            "and Account Hydration Engine': account-structure, ledger-entry, vault-pairing "
            "and corridor hydration across 14 ledgers). korenet_infrastructure carries the "
            "gate side — hydration_validator.py plus hydration checks embedded through the "
            "generated payment_* service estate — and KoreNet.API exposes the KRPT "
            "LedgerHydration audit surface. The fleet Hydration Agent "
            "(.github/agents/hydration-agent.agent.md) is the KoreID-gated operational "
            "consumer. Recorded decision: stays embedded; GlobalHydrationOrchestrator is "
            "the named canonical engine."
        ),
        "evidence": [
            "Common.Fabric/Services/GlobalHydrationOrchestrator.cs",
            "korenet_infrastructure/services/hydration_validator.py",
            "KoreNet.API/Services/Events/KrptLedgerHydrationAuditSink.cs",
            ".github/agents/hydration-agent.agent.md",
        ],
        "gap": "G-P2-001",
    },
    "F54": {
        "familyName": "LEDGER MERGE",
        "decision": "STAYS_EMBEDDED",
        "implementingComponents": [
            "Common.Fabric",
            "KORS.GoLive.Module",
            "KoreNet.Common",
            "KoreNet.API",
            "korenet_infrastructure",
        ],
        "rationale": (
            "Ledger merge is split across the orchestration engine and the go-live "
            "canonicaliser by design: Common.Fabric/Services/"
            "LedgerMergeSyncUnifyIntegrateOrchestrator.cs and LedgerSyncOrchestrator.cs are "
            "the merge/sync engine, KORS.GoLive.Module/Services/CanonicalLedgerMergeService.cs "
            "is the canonical merge used at go-live, KoreNet.Common/Krpt/KrptLedgerMerge* is "
            "the audit domain, KoreNet.API/Controllers/LedgerSyncOrchestratorController.cs "
            "the HTTP surface, and "
            "korenet_infrastructure/services/global_ledger_merge_sync_orchestrator.py the "
            "Python-side orchestrator. Recorded decision: stays embedded with "
            "CanonicalLedgerMergeService named as the canonical merge implementation; a "
            "unifying component would duplicate the KRPT/orchestration pattern every other "
            "ledger domain already follows."
        ),
        "evidence": [
            "Common.Fabric/Services/LedgerMergeSyncUnifyIntegrateOrchestrator.cs, "
            "LedgerSyncOrchestrator.cs",
            "KORS.GoLive.Module/Services/CanonicalLedgerMergeService.cs",
            "KoreNet.Common/Krpt/KrptLedgerMerge{Handler,Registration,TriggerHandlers}.cs",
            "korenet_infrastructure/services/global_ledger_merge_sync_orchestrator.py",
        ],
        "gap": "G-P2-001",
    },
    "F57": {
        "familyName": "UETR",
        "decision": "OWNED",
        "implementingComponents": [
            "services/uetr-event-reader",
            "KoreNet.API",
            "Common.Fabric",
            "korenet_infrastructure",
            "Fabric.Data",
            "services/payment-confirmation-fabric",
            "Sentinel",
            "KoreEcoSystem",
        ],
        "rationale": (
            "Discovery maps services/uetr-event-reader as the owning component, but that "
            "service is a Service-Bus observer only — it records UETR event delivery and "
            "explicitly disclaims settlement evidence. The UETR capability itself remains "
            "embedded across the payment estate (KoreNet.API controllers/services/models, "
            "Common.Fabric SettlementTruth/Finality/PaymentConfirmation/KoreChain-ack "
            "stores, Fabric.Data entities, korenet_infrastructure, Sentinel ledger "
            "finality, PaymentFinality.Module, src/modules and the KoreEcoSystem "
            "UetrAnchorService) — the 'six divergent stores' the gap impact names. Recorded "
            "decision: nominally OWNED by services/uetr-event-reader for discovery "
            "purposes; the real consolidation work stays open under G-P0-009/G-P2-001 "
            "wave-3 REFACTOR and must not be read as resolved by the observer service."
        ),
        "evidence": [
            "services/uetr-event-reader/uetr_event_reader/app.py (delivery observer, "
            "DISCLAIMER: not settlement evidence)",
            "KoreNet.API/{Controllers,Services,Models,Workers} — 298 UETR-mentioning files",
            "Common.Fabric/{SettlementTruth,Finality,PaymentConfirmation,KoreChain/"
            "BeneficiaryAck,GAPA} — 233 files",
            "KoreEcoSystem/repos/UetrAnchorService",
        ],
        "gap": "G-P2-001",
    },
    # ------------------------------------------------------------- registries 2
    "F68": {
        "familyName": "ASSET REGISTRY",
        "decision": "ASSIGN_OWNER",
        "implementingComponents": [
            "Common.Fabric",
            "KoreNet.API",
            "Fabric.Data",
            "korenet_infrastructure",
            "ALIE.Module",
            "Sentinel",
            "KoreNet.Blockchain",
        ],
        "rationale": (
            "The canonical asset-registry service already exists: "
            "Common.Fabric/Services/SovereignAssetRegistryService.cs and "
            "SovereignAssetRegistryGrpcService.cs implement the sovereign asset registry "
            "(SovereignRegistryInfo: asset KoreId, jurisdiction, asset class, sovereign "
            "authority, treaty recognition, sovereign hash, legal proof). Supporting "
            "surfaces live in KoreNet.API, Fabric.Data entities, korenet_infrastructure, "
            "ALIE.Module, Sentinel and KoreNet.Blockchain. Recorded decision: "
            "Common.Fabric's SovereignAssetRegistry* services are the de-facto owner; "
            "formal ownership extraction is wave-3 REFACTOR work."
        ),
        "evidence": [
            "Common.Fabric/Services/SovereignAssetRegistryService.cs, "
            "SovereignAssetRegistryGrpcService.cs",
            "Common.Fabric/Services/LicenseRegistrationOrchestrator.cs (registration flow)",
            "Fabric.Data asset/registry entities",
        ],
        "gap": "G-P2-001",
    },
    "F73": {
        "familyName": "HSM",
        "decision": "ASSIGN_OWNER",
        "implementingComponents": [
            "ITT-Transmission-Settlement-Escrow",
            "KoreEcoSystem",
            "KoreNet.API",
            "KoreNet.Common",
            "Fabric.Data",
            "Common.Fabric",
        ],
        "rationale": (
            "The only component built specifically for HSM is the signing gateway at "
            "ITT-Transmission-Settlement-Escrow/production-modules/hsm-signing/"
            "(signing_gateway.py + signing_gateway_api.py). Around it sit the adapter and "
            "failure-handling surfaces: KoreEcoSystem ThalesHSMAdapter, KoreNet.API "
            "Security/KrptHsmFailureClassifier, KoreNet.Common/Krpt "
            "KrptCryptoHsmFailureHandler + KrptKeyLifecycleHandler, Fabric.Data "
            "MilitaryGradeSecurityService and the Common.Fabric signing paths. Recorded "
            "decision: the hsm-signing gateway is the de-facto owner; whether it should be "
            "promoted out of the ITT escrow tree into a dedicated signing-gateway "
            "component is an ENGINEERING extraction decision under this gap."
        ),
        "evidence": [
            "ITT-Transmission-Settlement-Escrow/production-modules/hsm-signing/"
            "signing_gateway.py, signing_gateway_api.py",
            "KoreEcoSystem/repos/CoreBankingAdapters/.../ThalesHSMAdapter.cs",
            "KoreNet.API/Security/KrptHsmFailureClassifier.cs",
            "KoreNet.Common/Krpt/KrptCryptoHsmFailureHandler.cs, KrptKeyLifecycleHandler.cs",
        ],
        "gap": "G-P2-001",
    },
    "F75": {
        "familyName": "ZERO TRUST",
        "decision": "STAYS_EMBEDDED",
        "implementingComponents": [
            "Common.Fabric",
            "KoreNet.API",
            "korenet_infrastructure",
            "apps/benjii-orchestrator",
            "UniversalOnboarding.Module",
        ],
        "rationale": (
            "Zero trust is a cross-cutting security posture, correctly implemented as "
            "shared middleware rather than a component: Common.Fabric/Security/"
            "ZeroTrustMiddleware.cs, ZeroTrustIpAllowlist.cs, IZeroTrustIpAllowlist.cs, "
            "MilitaryGradeSecurityExtensions.cs and LickAuthenticationMiddleware.cs are "
            "consumed estate-wide, the mTLS/JWT/LICK contract is mandated fleet-wide by "
            "AGENTS.md, and the .github/workflows zero-trust/mTLS workflows provision it. "
            "Recorded decision: stays embedded in Common.Fabric/Security — extracting it "
            "would convert a shared library into a deployment dependency every service "
            "must call."
        ),
        "evidence": [
            "Common.Fabric/Security/{ZeroTrustMiddleware,ZeroTrustIpAllowlist,"
            "IZeroTrustIpAllowlist,MilitaryGradeSecurityExtensions}.cs",
            "Common.Fabric/Middleware/LickAuthenticationMiddleware.cs",
            ".github/workflows/{apply-zero-trust-config,register-zero-trust-ip,"
            "issue-vector-zulu-mtls,apply-vector-zulu-mtls-trust}.yaml",
        ],
        "gap": "G-P2-001",
    },
    "F97": {
        "familyName": "LICENSING / AUTHORITY REGISTRY",
        "decision": "STAYS_EMBEDDED",
        "implementingComponents": [
            "Common.Fabric",
            "UniversalOnboarding.Module",
            "KoreNet.API",
            "Fabric.Data",
            "korenet_infrastructure",
            "KoreNet.Common",
        ],
        "rationale": (
            "The licensing/authority-registry capability is split across the registration "
            "engine and the credential/authority stores by design: "
            "Common.Fabric/Services/LicenseRegistrationOrchestrator.cs drives registration, "
            "Fabric.Data/Entities/CorePlatform/{CredentialRegistry,EntityCredentialMap}.cs "
            "and KoreNet.API/Services/CorePlatform/CredentialRegistryService.cs hold the "
            "authority records, EntityVerificationEngine + UniversalOnboarding.Module "
            "(BankProfileEngine, FormSchemaEngine) handle entity verification and "
            "licence-profile onboarding. Recorded decision: stays embedded across these "
            "hosts; a dedicated licensing component is not warranted while authority "
            "records are a platform-wide concern owned by the data platform (F91) and the "
            "onboarding surface."
        ),
        "evidence": [
            "Common.Fabric/Services/LicenseRegistrationOrchestrator.cs",
            "Fabric.Data/Entities/CorePlatform/CredentialRegistry.cs, EntityCredentialMap.cs",
            "KoreNet.API/Services/CorePlatform/CredentialRegistryService.cs, "
            "Services/EntityIntegration/EntityVerificationEngine.cs",
            "UniversalOnboarding.Module/Engines/{BankProfileEngine,FormSchemaEngine}.cs",
        ],
        "gap": "G-P2-001",
    },
}
