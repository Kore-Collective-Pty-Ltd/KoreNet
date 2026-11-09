# Golden Age of KORE, KORE S.P.H.E.R.E. and Transaction Blueprint

Status: PROVISIONAL PRODUCT SPECIFICATION. Not owner-approved, not deployed,
not a certification, and not a change to agent authority or execution controls.

## Source and Unknowns

The owner requested all three initiatives. No supplied definition of Golden Age
of KORE or expansion of S.P.H.E.R.E. was available in this session. The names are
retained without inventing an acronym, constitutional mandate or operating licence.
The following product workstreams are proposals pending owner review.

The transaction flow is sourced from
[`sovereign-activation-services.md`](../whitepapers/sovereign-activation-services.md):
Admit -> Approve -> Screen -> Settle -> Post -> Visible -> Attest. Its example
interfaces are illustrative; this implementation does not assert their deployment.

## Golden Age of KORE

Proposed purpose: an evidence-backed delivery programme across existing products,
not a second platform or another financial execution engine.

| Proposed Workstream | Existing Surface | Acceptance Requirement |
| --- | --- | --- |
| Operator competence | KoreAcademy and Universal Banker | Verified training evidence; credentials do not confer transaction authority |
| Institutional operations | Existing CRM, banking and treasury products | Tenant isolation, authenticated human controls and exact-value tests |
| Transaction visibility | Sovereign Activation Services flow | Verified source receipts; observations never substitute for finality |
| Delivery assurance | Existing build and rollout tooling | Immutable candidate, scoped approval, measured health and rollback evidence |
| Audit and recovery | Existing EventBus, Teams and evidence infrastructure | Correlated, durable evidence and explicit failure handling |

No workstream is represented as live, complete or certified by this document.

## KORE S.P.H.E.R.E.

Proposed role: a shared integration and observation view over existing products.
The acronym expansion, audiences, business outcomes and exact capability list
remain UNDEFINED until owner review. Do not publish an inferred definition.

Proposed contract requirements: explicit tenant and subject, correlation and
causation identifiers, evidence source and time, verified receipt lineage,
freshness policy, and capability-specific outcomes. Reuse existing adapters and
identity services. A projection must distinguish observed, verified, unknown,
stale and conflicting evidence. It may not relabel approval as settlement or a
submitted instruction as beneficiary credit.

No new service, permission grant, agent manifest, autonomous execution path or
runtime integration is created for S.P.H.E.R.E. in this increment.

## Transaction Evidence Blueprint

Implemented:
[`transaction_blueprint.py`](../../korenet_infrastructure/sovereign/transaction_blueprint.py).
Transaction evaluation is read-only, not a submission engine, scheduler or
database. The optional audit adapter writes signed evidence packs to explicitly
configured storage; it does not create transaction records or submit instructions.

Every stage requires one receipt in the documented order. Signed canonical
bytes bind stage, tenant, transaction, correlation, causation, receipt identifier,
predecessor, observed time and PASS outcome. The supplied SHA-256 must match.
An independently configured signature adapter must return the boolean True;
input flags asserting verification are not accepted. Freshness is explicitly
configured, and naive or future timestamps fail. Duplicate, missing, extra,
out-of-order, malformed and scope-mismatched receipts cannot pass.
Stage times may be equal but cannot move backward along the receipt chain.

The verifier emits an audit callback for every evaluated chain. Failed chains
invoke EventBus and notification adapters. Notification is attempted even when
bus delivery fails; delivery errors raise sanitized exceptions. Required adapters
are explicit and there are no silent fallback implementations.

## LICK and Audit Integration

`LickReceiptVerifier` verifies HMAC-SHA256 signatures using the existing
[`_evidence.py`](../../korenet_infrastructure/sovereign/_evidence.py) envelope:
`{canonical_sha256, payload}`. Receipt hash verification alone is not signature
verification. The tenant in the signed payload must match the expected tenant
before any key lookup. Missing, non-byte or shorter-than-32-byte keys fail closed.
Comparison uses the constant-time HMAC comparison function.

`LickEvidenceAudit` uses the existing `seal_phase` implementation, including its
atomic evidence-pack writer. The host supplies an absolute evidence directory;
this adapter has no temporary-storage fallback. Tenant directory names are hashed,
not interpolated from caller identifiers. Packs include the transaction scope hash
and verified receipt hashes, so observations for different transactions cannot be
silently conflated even when correlation identifiers and timestamps coincide.
Raw transaction identifiers, private keys and receipt contents are not copied
into the result report.

`build_lick_blueprint_verifier` composes these real cryptographic adapters with
host-owned EventBus and notification callbacks. The host must supply:

- An independently trusted, tenant-scoped key resolver using the approved secret
   delivery path. The library does not read Key Vault or accept keys in receipts.
- An authenticated tenant/transaction/correlation context and a trusted clock.
   Expected scope parameters are not a substitute for authenticating the caller.
- An explicit durable evidence directory with reviewed storage permissions.
- Error and Teams notification transports with separately verified delivery.
- An approved evidence freshness threshold.

No environment-secret fallback, identity grant, service registration or network
call is introduced by the factory. Receipt inputs are snapshotted, and callbacks
receive independent report copies; they cannot rewrite verified hashes, findings,
the returned verdict or `executionAuthorized`. `ADAPTER_COMPLETED` means that
the audit callback returned, not that remote storage or KoreChain was verified.

The default injected-callback verifier remains available for other independently
verified signing adapters. This increment does not attest a live key mapping,
source-receipt adapter, volume mount, EventBus destination or Teams delivery.

A PASS means only complete verified coverage under this local receipt contract.
`executionAuthorized` is always false. This is not verification of balances,
beneficiary credit, bank-side authenticity, all eleven suite concurrences,
KoreChain anchoring, or production readiness. Those require separately measured
source contracts and trusted adapters. Existing human workflow controls and
agent runbook controls remain unchanged.

## Delivery Stages

1. Owner reviews product definitions, S.P.H.E.R.E. meaning, consumers and outcomes.
2. Map actual source receipts and signature verification to the local contract;
   approve mappings instead of synthesizing receipts from documentation.
3. Wire existing audit, EventBus and Teams adapters with authenticated tenant
   context. Callback invocation alone is not proof of durable remote delivery.
4. Add authenticated read-only product views and independent integration tests.
5. Add any required relational persistence using Azure SQL, not PostgreSQL or
   LocalDB; apply reviewed migrations separately from application startup.
6. Validate source parity, missing/stale/conflicting records, replay, duplicate
   delivery, outages and rollback without submitting real transactions.
7. Prepare an immutable candidate and scoped deployment proposal. Existing live
   deployment and financial execution gates still apply.

Production deployment, financial execution, authority changes and real data
migration are not performed by this increment.

## Verification

Focused checks:
[`test_sovereign_transaction_blueprint.py`](../../tests/test_sovereign_transaction_blueprint.py).

```powershell
python -m pytest tests/test_sovereign_transaction_blueprint.py --confcutdir=tests -o addopts='' -q
```

Tests cover real LICK envelopes with ephemeral random keys, wrong-key and tamper
rejection, tenant lookup isolation, missing/weak keys, signed audit-pack reads,
transaction/receipt-hash binding, audit-write failure and callback mutation. Files
are written only inside test-owned temporary directories. Transport tests use
callback spies; they do not contact Azure, Teams, EventBus, a bank or a payment
rail. Production key bindings and remote delivery remain unverified.