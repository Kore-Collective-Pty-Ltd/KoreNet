# W5-EVIDENCE-BUS — Cross-Module Settlement-Fact Exchange

Remediates the W4-TRUTH-CSharp2 caveat: `KoreNet.Ledger.Core`'s
`PromotionEngine` fails closed on PROMOTED→SETTLED/IMMUTABLE until an
upstream rail module records `RailSettlement`/`DestinationPosting`
evidence — but every module held its **own** process-wide in-memory
`ISettlementEvidenceRegister`, so no cross-module evidence producer
existed and promotions could never succeed in production.

Design chosen: **file-based fact journal under the SAME durable store
directory** (the option recommended in the task). The PCF
(`PaymentConfirmationFabric.Module`) was surveyed and rejected as the
bus — it is a dedicated payment-*evidence ingest* plane
(`/payments/evidence` → `IPaymentEvidenceStore`, own
`RailFinalityEvaluator`), not a settlement-fact register; layering the
guard contracts onto it would duplicate the evidence model. The journal
rides the existing `KORENET_PAYMENT_TRUTH_STORE_DIR` /
`PaymentTruth:StoreDirectory` configuration — **no new config surface,
no new service, no HTTP hop**.

No git commit made. `KoreNet.API` and already-wired module files
untouched.

---

## What changed

### New file

- `Common.Fabric/SettlementTruth/SettlementFactJournal.cs`
  - `SettlementFactJournal` — append-only JSONL fact journal, **one file
    per `SettlementEvidenceClass`** at
    `<store-base>/payment-truth/evidence-journal/facts-{Class}.jsonl`,
    written through the same `JsonlAppendStore` semantics as the other
    durable guards (fsync per append, cross-process `.lock` lockfile,
    torn-trailing-line tolerance, corrupt-line skip on read).
    - `Append(fact)` — appends a `SettlementFactJournalEnvelope`
      `{SchemaVersion, RecordedAtUtc, Writer=host:pid, Fact}`.
    - `ReadAll()` / `ReadForPayment(paymentId)` — dedupes by `FactId`
      (first wins), served from a per-class cache invalidated on
      file write-time/length change, so cross-process appends become
      visible **without restart** — the property the old durable
      register lacked (it replayed only at construction).
    - `ForBaseDirectory(dir)` — durable instances cached per directory;
      `null` → `SharedInMemory` (explicit opt-in, see below).
    - `Uncached(dir)` — internal, for restart-simulation tests.
  - `JournalSettlementEvidenceRegister : ISettlementEvidenceRegister` —
    decorator: `RecordAsync` delegates to the inner register and
    appends **only accepted** facts to the journal (rejected claims
    never become cross-module evidence); `GetFactsAsync`/`ProjectAsync`
    merge inner + journaled facts (dedupe by `FactId`) and project with
    the register's own semantics via a scratch
    `MemorySettlementEvidenceRegister.RestoreFact`.

### Edited files

- `Common.Fabric/SettlementTruth/PaymentTruthDurableStores.cs`
  - `ResolveEvidenceRegister` now returns
    `JournalSettlementEvidenceRegister(DurableSettlementEvidenceRegister, journal)`
    **when a durable directory is configured**. With no durable path it
    returns the bare memory register — **prior per-resolution isolation
    is preserved** in the non-production fallback (auto-sharing the
    in-memory journal broke evidence isolation for existing consumers;
    caught by `RailFinalWithoutBeneficiaryCredit_IsPartialOutcome`).
  - New `ResolveEvidenceJournal(IConfiguration?)` for hosts/tests that
    want the journal explicitly (`SharedInMemory` when unconfigured).
- `KoreNet.Ledger.Core/Services/LedgerTruthGuards.cs` — doc comment
  only: records that the evidence register is journal-backed and that
  journaled facts satisfy the internal settlement leg only, never
  beneficiary credit. **No logic change** — `HasSettlementEvidenceAsync`
  picks up cross-module facts automatically through
  `ProjectAsync`.
- `Common.Fabric.Tests/SettlementTruth/SettlementFactJournalTests.cs`
  — **new**, 8 tests (see Verification).
- `PaymentTruthDurableStoresTests.cs` / `PaymentTruthControlsTests.cs` —
  added `[Collection("PaymentTruthStoreEnv")]` (defined in the new test
  file, `DisableParallelization = true`) because the suites mutate
  `KORENET_PAYMENT_TRUTH_STORE_DIR`/`DOTNET_ENVIRONMENT` process-wide;
  this also fixes a pre-existing env race between the two suites.

### Consumer wiring — none required (by design)

Every wired module resolves its register through the
`InMemorySettlementEvidenceRegister` facade →
`PaymentTruthStores.ResolveEvidenceRegister`, so producers
(PaymentFinality.Module `FinalityTruthGuards`, KoreSettlement.Module,
Escrow.Module, SovereignEscrow.Module, GBCC.TransactionFlow, RTN rail
submitters, …) write through to the journal and consumers
(Ledger.Core `LedgerTruthGuards`, PaymentFinality finality paths)
read merged facts — **zero per-module edits**. `PaymentFinality.Module`
needed no changes.

Matching semantics are unchanged: facts match on `PaymentId`
(ordinal) — the same identity `PaymentIdentityFor(KoreId → Uetr →
entryId)` already produces; amount/currency equality is enforced at
record time for credit-class facts. Deployment note: producer and
consumer must agree on payment identity (KoreId/UETR) — unchanged from
the W4 contract.

---

## Trust boundary (evidence-class separation preserved)

- A journal fact is a **claim by the recording module**, stamped with
  `Issuer` and a `host:pid` writer tag — the journal authenticates
  nothing itself; it inherits the trust of the durable store directory
  (filesystem access is already the trust domain of every other
  payment-truth store).
- Facts enter the journal **only after** the producing register's full
  `Validate` accepted them: `PRODUCTION` environment required,
  payment-identity match, and for `BeneficiaryCredit`/
  `EndToEndCompletion` the authenticated + authoritative +
  amount + currency match.
- Classes are never collapsed: a rail module's `RailSettlement` fact
  satisfies only the rail-settlement leg of a consumer projection —
  `PartialOutcome` stays true while credit is outstanding, and
  `BeneficiaryCredit`/`EndToEndCompletion` still require their own
  recorded facts. **Journaled facts are never auto-promoted to
  beneficiary credit**; downstream beneficiary-credit rules are
  unchanged.
- Direct file tampering is out of scope of the store trust domain
  (same as every other `*.jsonl` guard store); corrupt lines are
  skipped, never interpreted.

---

## Verification

| Check | Result |
|---|---|
| `dotnet build Common.Fabric` | 0 errors, 0 warnings |
| `dotnet build KoreNet.Ledger.Core` | 0 errors, 0 warnings |
| `dotnet build PaymentFinality.Module` | 0 errors, 0 warnings |
| `dotnet test Common.Fabric.Tests --filter SettlementTruth` | **57/57 passed** (49 pre-existing + 8 new) |

New tests (`SettlementFactJournalTests`):
- `Journal_RoundTrip_CrossModule_RailSettlementVisibleToConsumer` —
  producer/consumer as two independent register instances over one
  journal dir; consumer fails closed before the fact, sees
  `RailSettled`+`PartialOutcome` after, never `BeneficiaryCredited`.
- `Journal_RoundTrip_DestinationPosting_And_UploaderRestart` — uncached
  journal instance replays purely from JSONL (restart survival).
- `Journal_MissingFact_FailsClosed`, `Journal_FactForOtherPayment_
  DoesNotLeak`, `Journal_RejectedFact_NeverEntersJournal` —
  fail-closed-on-missing-fact coverage.
- `Journal_RailFact_DoesNotBecomeBeneficiaryCredit` — class separation.
- `Facade_ProducerConsumer_ShareJournal_WhenEnvConfigured` — the real
  `InMemorySettlementEvidenceRegister` facade path two modules use.
- `Journal_ExplicitSharedInstance_SharesFacts_SameProcess` —
  `SharedInMemory` opt-in semantics.

## Ops note

Set `KORENET_PAYMENT_TRUTH_STORE_DIR` (or `PaymentTruth:StoreDirectory`)
to a **shared persistent volume** visible to all settlement modules
before Production rollout — that single setting now carries dedupe,
decision, atomicity, execution-guard AND the cross-module evidence
journal. Without it, Production fails closed at guard construction
(unchanged W4 posture) and PROMOTED→SETTLED remains blocked by design.
