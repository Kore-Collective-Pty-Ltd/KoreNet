# Genesis Block 07 — Forensic Reconstruction Report

**Date:** 2026-09-13
**Baseline inspected:** `8305ed6ce4`; subsequent source changes described below
**Scope:** §34 A–F of the Continental Bridge / Arena / Genesis Block 07 brief
**Status:** Production commitment UNRESOLVED; no activation or deployment performed by this work

> **Evidence discipline.** Every claim below is either (a) verified directly against
> the working tree on 2026-09-13, or (b) explicitly attributed to the prior genesis
> truthfulness audit of 2026-09-03 and marked `[2026-09-03 audit]`. Claims are limited
> to the stated evidence. Historical observations are not current runtime proof.
> Values that cannot be derived from authoritative inputs are marked
> `UNRESOLVED` rather than estimated.

## Approved preparation: two runbook proposals

The owner approved preparing the Genesis-only rollout registration and a second
proposal covering the remaining work from Genesis through Bridge and Arena.
This approval is recorded as preparation only, not execution or activation.

1. [Genesis-only rollout draft](../config/runbooks/RB-MCP-GENESIS-ROLLOUT-001.yaml):
  `RB-MCP-GENESIS-ROLLOUT-001`, fixed to `akskoreneet`, namespace
  `korenet-copilot`, deployment/container `mcp-genesis`, repository `mcp/genesis`.
  It proposes reusing the existing exact-target rollout adapter, with immutable
  candidate and rollback digests, fresh snapshot/evidence bindings, approved
  source, signed parameters, expiry, nonce replay protection, PNR, kill-switch,
  readiness and no-cookie MCP verification. Rollback must be verified; uncertain
  outcomes cannot trigger automatic retries. The earlier image observations
  are evidence references to refresh, not executable defaults.
2. [Genesis-to-Bridge/Arena gap-closure draft](../config/runbooks/RB-GENESIS-BRIDGE-ARENA-GAP-CLOSURE-001.yaml):
  `RB-GENESIS-BRIDGE-ARENA-GAP-CLOSURE-001`, a planning/verification-only staged
  proposal covering original brief sections 0-35. It grants no master execution
  authority and cannot invoke the rollout draft as an automatic child command.

The second proposal requires these evidence-gated stages in dependency order:

| Stage | Deliverable |
|---|---|
| S01 | Repository forensics, historical verification and authoritative-owner reconciliation |
| S02 | Genesis observability, authenticated evidence retrieval and scoped transport repair |
| S03 | Canonical field specification, reconstruction, state roots, trust and correction/version policy |
| S04 | Existing-database migrations, immutable events and canonical transaction-reference graph |
| S05 | Continental Bridge, verified participants, corridors, routing, liquidity and Oracle references |
| S06 | Vault/escrow/Universal Settlement lifecycles, payment messages, posting and finality evidence |
| S07 | Arena execution identity, controlled lifecycle, approvals, Sentinel and human intervention |
| S08 | APIs, cross-system reconciliation cases, audit, observability and drift detection |
| S09 | Independent acceptance, security, replay/failure/restart and full section 27 reconstruction tests |
| S10 | Separately governed release, live verification, SharePoint publication and section 34 A-W closure report |

All stage states are NOT_STARTED in this proposal: existing work and test results
must be attached and independently reviewed rather than inferred as completion.
Missing external data, unverified identity, failed checks or uncertain outcomes
block the dependent stages. Code rollback must never be presented as reversal of
financial finality. Activation, monetary corrections, mint/burn, funds transfers,
escrow release, settlement, bank instructions and ledger mutation require separate
authority and are not executable through the gap-closure plan.

Both drafts are PROPOSED_NOT_EXECUTABLE, registered=false, executable=false,
disabledForExecution=true. No new dispatcher or adapter entries were found in the
executor source during preparation. No registration service was mutated, no
confirmation was issued, and no signature or production operation was performed.
Required next steps: implement/test the scoped adapter, review/register through
the approved service, refresh evidence, then obtain a fresh target-bound approval.

[Preparation contract tests](../tests/runbooks/test_genesis_preparation_contracts.py):
16 passed under isolated Python 3.11 with pytest, PyYAML and jsonschema. They check
the fixed target, disabled state, approval boundaries, schema rejections, dependency
ordering and coverage of sections 0-35. These tests validate the proposals, not
production execution or completion of the underlying gaps.

## Remote transport repair build checkpoint

The cookie-dependent session-routing repair is published in
[PR #7320](https://github.com/Kore-Collective-Pty-Ltd/KoreNet/pull/7320), head
`bc4bafaa0a09e9623b7ef848833754c341454c10`. At this checkpoint the PR remains open.
The Genesis job in [run 34763427136](https://github.com/Kore-Collective-Pty-Ltd/KoreNet/actions/runs/34763427136/job/103740125522)
passed both real HTTP tests, including alternating replicas without cookies.
The broader Python 3.10/3.11/3.12 CI checks are failing; this is not an all-green PR.

The image build used PR merge revision
`fad6b3280b2bb5a324fe8397d877f2d6492b917d`. Git comparison confirmed its Genesis
server sources and brain-layer build workflow are identical to the repair head.
ACR run `df6bb` pushed the image, and a separate manifest metadata read confirmed:

```text
korenetsacr.azurecr.io/mcp/genesis@sha256:0926be58fcf3c21eb9761d12bd78695eefdb1dde6a234661fcd7cc8410996a10
```

Manifest creation time: `2026-09-13T14:45:22.0750886Z`. The workflow also updated
the shared `7.7.7` tag; that mutable tag must not be used as deployment evidence.
The runtime image itself has not been launched and tested in isolation here.

A fresh read of deployment `korenet-copilot/mcp-genesis` on `akskoreneet`
still references digest
`sha256:7627e814dbe2d2e60ca881c368673635a7861d57f53ea679fc8661afe9459313`,
generation 2, with two updated, ready and available replicas. This establishes
that the repair has not been deployed to this workload at the checkpoint.

Deployment authorization remains unresolved for a single-service change:
- `RB-KRN-SPLIT-BRAIN-CONVERGE-001` does not include `mcp/genesis` or the Genesis
  deployment in its configured allowlist.
- `RB-MCP-FLEET-DIGEST-ROLLOUT-001` requires exactly 17 fixed targets and excludes
  Genesis.
- `RB-UNIFIED-MEMORY-BRAIN-CONVERGENCE-001` includes Genesis but requires all eleven
  images, the exact main revision and the canonical manifest digest; it cannot
  accept a Genesis-only update.

No allowlist, runbook registration, approval envelope, cluster image or financial
state was changed. A Genesis-only rollout needs an explicitly approved scoped
registration (or an explicitly approved broader existing rollout), then verified
image/rollback evidence, PNR preflight and the required signed confirmation.

## Follow-up verification (2026-09-13)

- Dedicated PR/manual CI configuration: `.github/workflows/genesis-block07-canonical-ci.yml`.
  Read-only permissions, self-hosted Linux, Python 3.11, .NET 10; no deployment job.
  GitHub execution and required-check configuration have not been verified.
- Isolated Python 3.11 with only pytest and eth-account: **198 passed, 1 skipped**.
  The skipped source-contract case has no broadcast call to check.
- Local .NET build: **0 warnings, 0 errors**. Source contracts are not compiled
  behavioral integration tests and are not substitutes for external evidence.
- Genesis package imports are lazy; canonicalization imports with site packages
  disabled. Initializer changes trigger the CI workflow.
- Decimal serialization and burn scaling now preserve exact digits independently
  of Decimal context precision. Non-finite burn inputs, fractional base units,
  lossy integer coercions and uint256 overflow are rejected.
- Structural verification rejects malformed chain IDs, addresses, hashes and block
  numbers rather than treating nonempty sections as sufficient evidence.
- Calldata comparison hashes the supplied bytes against the producer's sorted,
  compact, ASCII-escaped JSON encoding. Duplicate fields and whitespace changes
  cannot disappear through reserialization; malformed attestations return failed
  checks instead of raising out of the verifier. This remains a comparison of
  caller-supplied data, not independent chain authentication.
- Matching the producer's ASCII escaping changes attestation digests containing
  non-ASCII text relative to the earlier candidate implementation. No persisted
  commitment is rewritten. Existing candidate records need explicit provenance
  and protocol-version review before deployment or adoption.
- .NET read methods refuse unsupported reads instead of inventing state or
  submitting chain anchors. Clock ticks were removed from three hash inputs.
  Epoch generation still includes randomness; this is not a complete canonical
  genesis protocol or an idempotent creation implementation.
- Source readiness returns HTTP 503 while evidence is unresolved; HTTP/gRPC no
  longer claim production readiness. Liveness remains separate. These source
  changes have not been deployed and live probe wiring has not been verified.
- No full §27 reconstruction has succeeded: signing trust, previous-block linkage,
  authoritative financial inputs and stored canonical state remain unresolved.

### Existing-pack verification

`verify_sealed_block07` now consumes the existing `seal_phase` on-disk contract:
`evidence`, `canonical_sha256`, and `lick_signature_hex`. It independently
recalculates the full-payload hash and HMAC-SHA256 and compares them in constant
time. B07-15 reports payload integrity, B07-16 reports HMAC verification with the
supplied key, and B07-17 checks the candidate commitment inside the sealed payload.
The expected authoritative commitment remains a separate input; it is never
inferred from the same envelope being checked.

Tests use the actual sealing/writing helper with ephemeral local keys and temporary
files. They demonstrate wrong-key rejection, metadata tampering detection, rejection
after an attacker recomputes the public hash, and detection of a validly signed
but incorrect candidate commitment. No production pack or production key was used.
An HMAC proves possession of a shared key, not certificate-backed signer identity
or authority. B07-14 and aggregate canonical status remain fail-closed.

Read-only command: `Scripts/verify_genesis_block07.py`.

```text
python Scripts/verify_genesis_block07.py <existing-evidence-pack-path>
```

Optional inputs are `--expected-commitment <approved-digest>`,
`--known-commitments <existing-json-list-path>`, and
`--verification-key-env <environment-variable-name>`. The key is resolved using
the existing LICK helper; never put key material on the command line. The command
does not access Key Vault, sign, submit transactions, modify the evidence pack or
change canonical state. Duplicate JSON fields are rejected.

It emits machine-readable JSON. Exit 1 means failed checks or invalid inputs;
exit 2 means unresolved requirements. Exit 0 is reserved for a fully canonical
result and is intentionally unreachable until independent trust/authority checks
are implemented and satisfied. Missing trust must never be overridden to get a
successful exit code.

Workspace filename discovery found no `block07-sovereign-genesis*.json` pack.
This is not proof that one does not exist in deployed storage or another location.
Operational reconstruction needs the existing pack location plus approved key
and certificate provenance, registry scope, and previous-block evidence.

### Registry and storage discovery follow-up

The offline verifier now treats an empty commitment registry as UNRESOLVED,
rejects malformed registry entries and expected digests with structured failed
checks, and tolerates repeated identical digests without inventing a conflict.
A matching caller-supplied list still does not establish registry authority,
completeness, tenant scope or chain scope.

`config/runbooks/sovereign-cutover-v1.yaml` names
`deployments/sovereign_evidence` as its evidence directory. A recursive JSON scan
of that repository directory found no top-level
`Block07SovereignGenesisOrchestrator` payload, `sarb_attestation`,
`genesis_block_hash` or `genesisBlockHash`, inspecting either the envelope's
`evidence` object or the document root. It did not inspect deployed volumes or
prove absence of nested references or differently structured artifacts.

Read-only `genesis_listAnchors(anchorType=genesis, limit=10)` returned
`success=false`, `status=ERROR`: Genesis PostgreSQL is not configured. Correlation:
`d4b4ceee-0d4d-4f54-9f10-0f826f568a61`. This is a failed lookup, not an empty
registry or evidence that no genesis exists. The originating MCP registration has
not been conclusively identified; this error must NOT be treated as a confirmed
production database outage. This MCP's knowledge-anchor chain has not been
established as the monetary Block 07 source of truth.

Source `deploy/k8s/mcp-brain-layer.yaml` imports `mcp-brain-config` and
`mcp-brain-db` for `mcp-genesis` in `korenet-copilot`. A subsequent read of the live
deployment confirmed these references, no CSI mount on this workload, and two
ready replicas. Secret contents were not retrieved. The live
`mcp-vectormesh-keyvault` SecretProviderClass references vault `koreconfigsa`,
object `FabricDb-ConnectionString`, and target Secret `mcp-vectormesh-db`; that is
a different target from the Genesis deployment's `mcp-brain-db`.
`Tools/mcp-genesis-server/src/index.ts` selects the first
defined connection-string alias; an empty preferred alias can mask subsequent
ones, but whether that caused the tool error remains unknown. No fallback or
database identity was changed without evidence.

The workspace has both remote `genesis-mcp` (HTTP at
`https://mcp-genesis.korenet.cloud/mcp`) and `genesis-mcp-local` (Node stdio).
The latter uses `${input:postgres_connection_string}`, a password `promptString`
with no default or command resolver; it is not automatic Key Vault retrieval.
The only nonempty Genesis log found under the current VS Code log session was
the local server's log in window155: Running, seven tools discovered. The matching
remote log was empty. Neither the original correlation ID nor the database error
appeared in the local log, so exact call attribution remains unresolved.

Subsequent remote-server evidence supersedes the earlier connection uncertainty
for two retries. Pod `mcp-genesis-d77c955f6-xvxt2` logged `genesis_listAnchors` for
correlation `4834e343-5d0c-487d-b6f3-d418545d6a92` at
`2026-09-13T02:32:04.864Z`, and `c7280d61-1765-47dc-9c67-10c04fe4423b` at
`2026-09-13T02:45:07.977Z`. The inspected source emits these LOW success records
after `await op()` returns. These requests reached the deployed server; the
client's cancellation message does not establish user cancellation. Returned
anchor contents were not delivered to this session and remain unknown.

Public HTTPS `/healthz` returned 200 with service `mcp-genesis-server` and
`postgresConfigured=true`; `/readyz` returned 200 with `status=ready`. This does
not prove monetary Genesis validity, but contradicts treating the earlier
configuration error as evidence of a current remote database outage.

The live ingress has persistent cookie affinity. Its actual annotations omit
the source manifest's `auth-tls-*` controls. Controller configuration shows no
explicit proxy-buffering override; buffering has NOT been established as the
interruption cause. No transport or security configuration was changed. Client
response handling, session continuity and ingress access logs need correlation
before choosing a remediation. Do not replay writes after an interruption:
server-side execution can succeed even when a response is lost.

A credential-free local SDK experiment and the new
`Tools/mcp-genesis-server/transport.test.cjs` regression both completed against
the actual built server. The regression checks HTTP liveness 200/readiness 503
without database configuration, initialization, successful `tools/list`, two
correlated `genesis_getAnchor` validation-error responses on the same session,
and HTTP 404 / MCP -32001 for an unknown session. The tested calls do not query
the database, sign, or transfer value. The child process is stopped afterward.

`npm --prefix Tools/mcp-genesis-server run test:transport` builds TypeScript and
passes the real HTTP integration test. The dedicated `mcp-transport` job in
`.github/workflows/genesis-block07-canonical-ci.yml` runs it on Node 20 using
locked npm dependencies and read-only repository permissions. Workflow structure
was validated locally; a GitHub run has not been verified. Neither production
transport behavior nor ingress configuration was changed. Local success does
not rule out a deployed SDK-version difference, proxy/client response handling,
or a data-dependent serialization failure on production results.

Further evidence: pod logs contain the latest retry correlation
`bb266a49-d393-4b73-a060-738546d87156` at `2026-09-13T03:20:07.164Z`.
A bounded ingress-log sample contained no matching Genesis upstream records;
this is not proof that the ingress never received or completed the request.

Pending server-source instrumentation now emits `MCP_HTTP_RESPONSE_FINISHED`
on response completion, `MCP_HTTP_RESPONSE_INTERRUPTED` for an unfinished
non-GET response, and LOW `MCP_HTTP_EVENT_STREAM_CLOSED` for ordinary GET stream
closure. Correlation values are UUID-validated; telemetry contains only method,
HTTP status and elapsed milliseconds, not request payloads or session IDs.
Server-side completion does not prove the client received the response.
The real HTTP test verifies correlation preservation, successful discovery,
session reuse, invalid-correlation sanitization and separate-session SSE closure.
Build and test pass locally. The unfinished non-GET disconnect branch is not yet
covered by this test. No image was rebuilt in ACR or deployed; this source change
is diagnostic instrumentation, not a verified fix for the remote interruption.

Do not copy production connection strings into chat, disable TLS/mTLS, change
database aliases, or repoint Genesis at the VectorMesh database to make this
lookup pass. No further database-configuration repair is justified by the
observations above.

The diagnostic was published successfully to `korenet-infrastructure-errors`
at `2026-09-13T02:18:04.396Z`; the Teams HIGH alert was confirmed at
`2026-09-13T02:18:55.245Z`, both under the correlation ID above. Those alerts report
a lookup failure, not a verified production configuration defect; use the routing
clarification above before proposing infrastructure remediation.

---

## A. Repository findings

### A.1 Two independent Block 07 implementations exist

At least two different Block 07 implementation surfaces coexist; their authority
relationship has not been established:

| # | Implementation | Language | Tracked | Produces |
|---|---|---|---|---|
| 1 | `GenesisBlock07.Module` | C# / .NET 10 | yes | gRPC service, KoreChain anchor |
| 2 | `korenet_infrastructure/genesis/block07_sovereign_genesis_orchestrator.py` | Python | yes | on-chain attestations + M1 burn |

They use different commitment code. Source alone does not establish which runs in
production, whether they share downstream persistence, or which is authoritative.
Both contain chain-writing paths; neither was executed during these checks.

### A.2 Continental Bridge and Arena discovery remains incomplete

Repo-wide regex searches return **zero matches**:

- `Continental ?Bridge|ContinentalBridge` → 0
- `KoreArena|Kore Arena|ArenaExecution` → 0

These name searches do not prove equivalent capabilities absent under other names.
Existing corridor, participant, orchestration and settlement owners still require
reconciliation. Implementing software does not require inventing production
participants, liquidity or transaction records.

### A.3 Historical observations only `[2026-09-03 audit]`

- `genesis_core.genesis_runs` = **0 rows**; all `genesis_*` schemas migrated but empty.
- `korenet-ledgertruth:77.7.7` is a **stub image** — `GET /openapi.json` returns
  39 bytes and exposes no genesis routes, so `POST /api/genesis/execute` has nowhere
  to land.

These observations have not been refreshed. An empty table in one system cannot
prove that no Genesis has executed or that no sealed evidence exists elsewhere.
No authoritative sealed production evidence pack was established in this work.

---

## B. Existing Block 07 implementation findings

This section records defects in the original baseline, not current deployed state.
See the follow-up above for source repairs. External anchor persistence and deployed
images have not been independently audited here.

All references: [GenesisBlock07.Module/Services/GenesisBlock07Service.cs](GenesisBlock07.Module/Services/GenesisBlock07Service.cs)

### B.1 The commitment is non-reproducible by construction

```csharp
var data = $"GB07:{epochId}:{request.BlockId}:...:{DateTime.UtcNow.Ticks}";
```

`ComputeGenesisBlockHash` ([L548](GenesisBlock07.Module/Services/GenesisBlock07Service.cs#L548))
appends `DateTime.UtcNow.Ticks`. `GenerateEpochId`
([L538](GenesisBlock07.Module/Services/GenesisBlock07Service.cs#L538)) uses `UtcNow`
plus `Guid.NewGuid()`. Identical inputs therefore produce a **different hash on every
invocation**, and `Ticks` is never persisted — so the commitment can never be
recomputed by anyone, including the system that produced it. `ComputeFinalityProof`
carries the same defect.

This directly violates §3: canonical serialization must not depend on runtime
timestamps or random identifiers.

### B.2 The read path fabricates, using a different hash function

`GetGenesisStateAsync` ([L181](GenesisBlock07.Module/Services/GenesisBlock07Service.cs#L181))
returns `ComputeHash($"genesis-{epochId}")` — **not** the value produced by
`ComputeGenesisBlockHash`. The live response field `genesis_block_hash:
c26d965c…d19ea4` `[2026-09-03 audit]` is therefore simply
`SHA256("genesis-" + epochId)`. It is not the genesis block hash and has never been.

The same method also hardcodes `"ACTIVE"`, `0` signatures collected, an empty
signatory collection and empty metadata, regardless of actual state.

### B.3 Nothing is persisted

No `DbContext`, repository or migration exists in any `.cs` file in the module.
`EntityFrameworkCore` and `Npgsql` appear only as transitive entries in
`packages.lock.json` via `Common.Fabric`. This absence is the direct cause of B.2:
the read path fabricates because there is no stored state to read.

### B.4 No verification operation exists

[genesisblock07.proto](GenesisBlock07.Module/Protos/genesisblock07.proto) declares
eight RPCs. A case-insensitive search for `verify` returns **zero matches**. The
§5 `VERIFY_GENESIS_BLOCK_07` capability has no implementation.

### B.5 The commitment covers no financial state

The hashed tuple is `blockId + commander + operator + treasurer + network` plus
entropy. It contains no state root, no monetary-state commitment, no settlement
commitment, no participant commitment and no previous-block reference.

### B.6 Documentation contradicts the code

[docs/Genesis_Block_07_Architecture.md](docs/Genesis_Block_07_Architecture.md)
documents operations `InitializeGenesisBlock`, `CreateSignatoryChain`,
`AnchorDayZero`, `ValidateSignatoryChain` and `RotateSignatoryKey`. **None of these
exist** in the proto. Conversely `SealGenesisEpoch`, `AuthorizeOperation`,
`GetLedgerAnchor` and `InitializeMoneySupplyLayer` exist but are undocumented. The
same document asserts the modules carry "zero stubs, mocks, or simulations", which
B.2 contradicts.

---

## C. Why the previous Block 07 was "verified" yet incorrect

The baseline source has defects that prevent trusting its returned hash as a
reconstruction of the created commitment:

1. The creating hash is unreproducible (B.1), so no recomputation is possible.
2. The reading hash is a different function (B.2), so what is displayed was never
   the commitment.
3. Nothing is stored (B.3), so there is no record to compare against.
4. No verification RPC is exposed in the inspected proto (B.4).

The exact historical verification procedure was not recovered or replayed. It is
not established that it compared a string to itself or that every verification
path was incapable of failure.

This is the same closed-loop pattern the 2026-09-03 audit found in
`S13/S14/S15` + `V02/V03`, where executors wrote `true` literals that the verifiers
then read back as proof.

---

## D. Canonical Block 07 definition

Implemented in [korenet_infrastructure/genesis/block07_canonical.py](korenet_infrastructure/genesis/block07_canonical.py)
The initial module and unit tests landed in `ef1423c4c8`; later precision and CI
changes are working-tree changes pending review.

The module is standalone and side-effect free: no network, database, signing or
mutation. Its stated scope boundary is that the orchestrator *produces* the anchor
and evidence pack, and this module *consumes* it and answers independently whether
that constitutes a valid Block 07.

**Canonical subset.** `build_canonical_block07` projects the evidence pack onto only
fields supplied in the evidence pack as claimed chain data:
protocol version, chain id, deployer address, and three legs — SARB attestation,
Investec attestation, M1 burn — each carrying transaction hash, block number, block
hash, receipt status and an attestation digest. All presentation, timing and
operator metadata is excluded. This projection is a candidate evidence commitment,
not an approved monetary-state root. Caller-supplied receipts and calldata are not
independently authenticated by this offline function.

**Determinism rules.** Mapping keys are sorted so insertion order cannot influence
the digest; sequence order is preserved as semantic; `float` is **rejected outright**
(`CanonicalizationError`) because IEEE-754 formatting is platform-sensitive;
`Decimal` is normalised to exponent-free text; bytes are hex-encoded; JSON is emitted
with `sort_keys=True`, no whitespace, and `allow_nan=False`.

**Unresolved is not a pass.** `CheckStatus` is a three-valued enum
(`PASS` / `FAIL` / `UNRESOLVED`). `verify_block07` sets `canonical = True` only when
every check passes; absent evidence yields `UNRESOLVED` and never silently passes.
This is the §2 anti-fabrication rule made executable.

**Checks implemented** (`B07-01` … `B07-09`): structural completeness, protocol
version, canonical serializability, commitment match, SARB and Investec attestation
↔ on-chain calldata binding, and on-chain receipt success for all three legs.

Those comparisons operate on supplied evidence, not independently fetched chain
data. B07-10 through B07-13 check anchor windows, monetary quantities and supplied
commitment conflicts. B07-14 cannot pass: signature trust remains unresolved or
fails when absent. Certificate validation, previous-block linkage, authoritative
registry lookup and correction/version checks are not implemented.

---

## E. Canonical commitment

```
commitment = SHA256( b"korenet.genesis.block07.commitment.v1\x00"
                     || canonical_json(build_canonical_block07(evidence)) )
```

The prefix separates the intended hashing domain; it does not make SHA-256
collisions mathematically impossible.

### E.1 Production commitment — `UNRESOLVED`

No production commitment is stated. Authoritative inputs and their provenance
have not been established; the historical observations in A.3 are insufficient
to decide whether such inputs exist elsewhere.

### E.2 Synthetic verification vector

The value below was produced from **synthetic test input** to demonstrate the
algorithm. It is **not** a genesis commitment and carries no financial meaning:

```
e1ad7a482d828cd45a3cf05cf328a1f69ce1af22868a69a64d29615e71575cb4
```

---

## F. Verification evidence

Executed 2026-09-13 against the working tree:

| Property | Method | Result |
|---|---|---|
| Deterministic | commitment computed twice over same input | identical |
| Key-order independent | top-level keys reversed, recomputed | identical |
| Tamper-evident | `sarb.block_number` 7 → 8 | commitment changed |
| Float rejected | `canonical_json({'amount': 1.1})` | `CanonicalizationError` |
| Embed-safe | commitment written back into payload, recomputed | identical |

The last row matters: the orchestrator performs
`payload["canonical_commitment"] = compute_commitment(payload)`. Because
`build_canonical_block07` reads a fixed key set that excludes
`canonical_commitment`, this is **not** self-referential and is stable — verified
empirically, not assumed.

> **Fragility to watch.** That safety is a consequence of the projection's fixed key
> list. If `build_canonical_block07` were ever changed to pass through unknown keys,
> the embed would become self-referential and the commitment unstable. A regression
> test must pin this.

### F.1 Orchestrator guards

`block07_sovereign_genesis_orchestrator.py` (+153 / −20) adds fail-closed guards,
all raising `Block07GenesisError` rather than defaulting:

- `_resolve_burn_config` — burn amount from explicit config; rejects non-positive and ambiguous configuration
- `_get_token_decimals` — reads decimals from the contract instead of assuming 18
- `_require_success` — asserts on-chain receipt status
- `_require_anchor_window` — asserts block number within the sovereign anchor window \[7, 14]
- attaches `canonical_commitment` to the sealed payload

The guard suite now passes 58 unit tests. Its local doubles do not provide real
chain evidence, and the tests do not sign, submit or settle transactions. They
do not establish that the complete execution path is production-safe.

---

## V. Remaining blockers

| # | Blocker | Effect |
|---|---|---|
| V1 | Authoritative sealed evidence not established | Production commitment is `UNRESOLVED` |
| V2 | Runtime images, data and probe wiring not reverified | Deployment readiness cannot be asserted |
| V3 | Authority relationship between implementations unresolved | Canonical owner cannot yet be selected |
| V4 | Signing key / certificate reference for the genesis signer not established | §5 signature and trust-chain checks cannot be implemented |
| V5 | Intended previous-block reference undefined | §3 chain linkage cannot be validated |

---

## W. Explicitly NOT implemented

Stated plainly to avoid any false impression of completion:

- **Full §27 acceptance test remains incomplete.** Unit regressions exist, but
  independent signature, state-root, dependency and stored-record verification
  against authoritative inputs have not succeeded.
- **§6–9 Continental Bridge and §10–11 Arena** — not implemented by this work;
  equivalent existing capabilities require further discovery and reconciliation.
- **.NET source fixes are not deployment evidence.** No live update was performed.
- **No persistence or migration** for canonical Block 07 (§18).
- **No `VerifyGenesisBlock` API or RPC** exposed (§19); verification exists only as
  an importable Python function.
- **No genesis drift detector** (§28).
- **No signature generation or certificate-chain validation** (§5) — checks B07-01…09
  cover structure, canonicalization, calldata binding and receipt status only.
- **Nothing deployed** (§31); no SharePoint publication (§30).
- **CI execution on GitHub and branch-protection enforcement** — not verified.

---

## Conclusion

Candidate commitment code, guard tests and local CI validation exist. They do not
establish the canonical production value, historical execution status or finality.
Under §35 this work must not activate Genesis while authority and evidence remain
unresolved. No assertion is made that every existing activation path is disabled.
