# API CI Remediation Checkpoint

Status: IN PROGRESS; NOT READY TO DEPLOY. No production mutation or new approval signing was performed during this remediation. Existing consumed/expired rollout envelopes cannot be reused.

## Latest Contract Repairs

PR #7371 is now at `0ecbcb61bde992dbc46d257f0375f31b038fe346`, incremental tree `25a491abdad557a7732a100882c8b96c56cfca37`, parent `dbe78f07cd8facd5a455fc3be85c039b5f89d630`. GitHub confirmed OPEN at that head with checks running. No merge or deployment was performed.

- Apex console's generated module now matches the canonical control-plane module byte-for-byte, removing the retired event topic. The repository synchronizer changed only that drifting copy; coverage includes all discovered copies with the existing minimum preserved.
- Metrobank readiness tests no longer depend on local bank documents or import-time credential lookups. They use temporary synthetic payloads, test missing/malformed payload rejection, and block subprocess execution during module load and checks. Production readiness and execution code are unchanged.
- Workforce roster tests reflect the established canonical slug and include a synthetic unmapped employee to preserve fallback coverage. Production identity mapping is unchanged.
- KorePulse tests reflect service port 8080 forwarding to 8081, verify default digest rendering, and exercise explicit tag fallback. No chart image pin or deployment configuration changed.

Final isolated combined verification: **99 passed**, superseding the 75-test intermediate result. Evidence: `tests.xml` and `tests.log` under the directory in `.tmp/ci-contracts-candidate.json`. `.tmp/ci-contracts-tree.json` binds the incremental Git tree; candidate hashes were verified before publishing. The existing temporary snapshot is now at this latest candidate, so earlier snapshot manifests describe historical source states.

The separate Service Bus configuration test already had concurrent repairs in the shared checkout; those were not included. Broader CI failures remain under source-specific triage. This result is not a full Linux CI pass, live bank readiness or deployment authorization.

## Payroll And Reporting Follow-Up

Current work is published in [PR #7371](https://github.com/Kore-Collective-Pty-Ltd/KoreNet/pull/7371), branch `fix/api-ci-payroll-adadda76`, head `dbe78f07cd8facd5a455fc3be85c039b5f89d630`, tree `1481c9eb9c7a5730827c700d3a512b098d33fdc2`. Its initial commit is `c068787c25286cbec0eebb1663cf301d99e00117`, based on main `2f9ebcb5dac76a0ce7e2d599c25265493490151e`. GitHub confirmed OPEN at the final head; checks were still running. PR #7368 is already merged as `05b12a1671dace9d90c07066ca0780e262452f2f`.

- Verified and corrected the prior unverified negative UETR tests: required source arguments now allow them to reach identifier rejection.
- Rollback tests mock the worker's second deployment read and verify restoration after the actual simulated rollout failure.
- Payroll rail/orchestrator tests no longer replace the shared sovereign package at collection. Environment changes are test-scoped. Previously failing employee-import tests pass in the combined order without changes to their production helpers.
- Offline PayPack fixtures supply synthetic original UUIDv4 UETRs; tests verify preservation and reject missing/malformed identifiers. Generated test documents are not evidence of real credit, settlement, ledger posting or bank confirmation.
- Gateway readiness loads its exact entrypoint under a unique module name, preserving an unrelated cached `main` module.
- Koreaudit probe tests parse rendered YAML and check `/health/live` for startup/liveness and `/health/ready` for readiness. No chart permissions or probe behavior changed.
- Unified master reports copy `commandTriad` from the existing fleet configuration instead of hardcoding the retired identity. No execution authority or gate logic changed.

Final isolated result: **75 passed** on Windows/Python 3.13, superseding the initial 68-test run. JUnit and log: `reporting/tests.xml` and `reporting/tests.log` beneath the directory recorded in `.tmp/ci-payroll-candidate.json`. `.tmp/ci-reporting-candidate.json` and `.tmp/ci-reporting-tree.json` bind the final increment. Shared Git HEAD/index were preserved, and only eight owned files are included across the two commits.

Snapshot reuse: the existing temporary snapshot was advanced from `3c20c184bf5a21c8b1ae949e158d0689633c2c04` to the current-main base using 14 verified changed paths, then overlaid with the tested fixes. Prior source backups are under `payroll-followup/prior-source`; old snapshot manifests are historical. Avoid full repository archives without checking disk space.

Latest failing baseline retrieved: workflow `34976488297`, Python 3.11 job `104405393710`, artifact `pytest-report-3.11-1`, retained at `.tmp/pr7368-latest-python311/pytest-report.txt`. Remaining failures still require source-specific triage; no full CI PASS or live deployment is asserted. No runbook execution, owner signing, bank transaction or live infrastructure mutation occurred in this follow-up.

## Blocker Follow-Up

### Continued Matrix Remediation

PR #7368 was extended with `4e2b5fd2ad9964d3c7062962919927cbb12484e8` and `3c20c184bf5a21c8b1ae949e158d0689633c2c04`. The latter is the current published head from this workstream. Neither commit was merged or deployed by this workstream.

The completed Python 3.12 job `104301217736` on the earlier PR head reported 135 failures and 59 errors. Full source evidence was downloaded from workflow `34944698779`, artifact `pytest-report-3.12-1`, to `.tmp/pr7368-python312-artifact/pytest-report.txt`. This is the historical failing baseline, not a count of failures remaining after these fixes.

New repairs:
- Root CI installs `qrcode[pil]==7.4.2`, matching the NCD service declaration; dependency parity is tested.
- Business-suite and six infrastructure route assertions use public OpenAPI paths rather than FastAPI's private route representation. The business-suite checks and six infrastructure checks also passed under isolated FastAPI 0.141.1.
- Each specialized image-build wrapper gets a private shared-engine instance. Importing KoreOracle, PaymentReconciliation or approvals wrappers no longer mutates KoreVaults' identity, parser or receipt validator. Cross-import regression coverage added.
- CRM tests bind their own auth implementation, and optional-module doubles are scoped/restored through monkeypatch. A combined CRM-before-NCD run exposed and then verified removal of a leaked partial ReportLab module.
- Executor catalogue verification asserts the UID-bound full-template rollback; approvals Docker-context tests respect the final artifact deny/reset without forbidding unrelated pinned ZIP exceptions.
- Tier-one RBAC tests validate all five documents, including the exact NetworkPolicy role/binding/policy scope, without changing permissions.
- External-integration tests use the correct services namespace and exercise existing public provider behavior with mocked HTTP, instead of removed private helpers.

Isolated verification: 231 tests passed in the primary combined matrix-repair run; six targeted infrastructure route tests passed under FastAPI 0.141.1; three executor catalogue Jest tests passed; the final import-interaction run passed 63 tests. These scopes overlap and must not be summed. JUnit/log files are `matrix-repairs.*`, `matrix-routes.*` and `matrix-imports.xml` in the parent of the snapshot identified by `.tmp/ci-matrix-candidate.json`. Incremental tree hashes were checked before both pushes; the shared Git branch/index were unchanged.

The first new archive extraction exhausted disk space. Only that failed extraction and its archive were removed, recovering space; its overlay was preserved. The prior isolated snapshot was reused after exact source checks, with replaced files backed up under the `priorSourceBackup` field in `.tmp/ci-matrix-candidate.json`. Its earlier manifest is now historical; `SNAPSHOT-SUPERSEDED.txt` marks that reuse. Do not treat the old snapshot hashes as current or repeat full-repository archives without checking disk space.

Remaining failures are still under triage. In particular, the separate demo FastAPI entrypoint test expects trade-finance routes with demo authentication; those routes were not exposed merely to satisfy CI. Full Linux CI success, release build and live deployment remain unverified. No failures were waived and no CI test exclusions were added.

The owner's subsequent "fix blockers" request was implemented in [PR #7368](https://github.com/Kore-Collective-Pty-Ltd/KoreNet/pull/7368). Base: `b591dc1f56631b88d6bfc83a80421b8207f8f836`; commit: `9bdff454652af9faf56ff05aebbf98617d3f1caf`; tested tree: `8017c8248e995054fb3837a03179836361b8879f`. GitHub confirmed the PR OPEN/non-draft at that exact commit, with CI queued/running. PR #7367 was already merged by another action when this follow-up began.

- Production OAuth rejection is restored for both production environment signals. Environment override flags cannot bypass it; errors retain their cause and emit sanitized correlated events. Tests include the actual ABSA connector's disconnected outcome after mocked OAuth failure.
- HSBC engagement and rail-requirements artifacts are generated from existing package identifiers and remain pending bank review, with no payment initiation requested. Manifest completeness, package binding and rehashed tampering are checked.
- Standard Bank tests now enforce the approved parameterized YAML contract, per-secret scopes, allowed roles/names, cross-subscription rejection and read-only dry run. The provisioning handler is unchanged.
- Bob catalog and pipeline registrations and dispatch branches are restored through the shared executor, disabled by default with the existing signed-intent/PNR/kill-switch controls. No live activation occurred.
- Bob's incompatible PowerShell argument handoff is replaced with the existing Workload Identity-backed Graph credential transport. Exact ZIP bytes are preserved, publication and installation are verified, and ambiguity, incomplete collections, mutation and downgrades are rejected. The three existing packages match the original pins and are included byte-for-byte with exact Docker exceptions; no token cache or PowerShell dependency was added.

Verification: **361 combined tests passed** in the isolated follow-up source tree, one existing deprecation warning. Isolated locked `npm ci --ignore-scripts` and executor typecheck passed. JUnit: `blocker-tests.xml` beneath the directory in `.tmp/ci-blockers-candidate.json`; source hashes and published tree independently verified. These results supersede the earlier 359-test intermediate run. The 14-file candidate excludes unrelated shared executor edits.

Current remaining gates are full Linux/Python CI, any additional failures it reports, live catalog-publisher permissions/readiness, and the previously required source-bound release image plus fresh approved rollout envelope. The named code blockers below are historical now, not a request for another approval. No full-CI PASS, live readiness, merge of #7368 or deployment is asserted.

## Earlier Remediation

Published as draft [PR #7367](https://github.com/Kore-Collective-Pty-Ltd/KoreNet/pull/7367), branch `fix/api-ci-remediation-adadda76`, commit `d19de26489b522b69f511804e0b276a50a8de86e`, tree `14516c921b7233c55b92b17c85da1ca6d418a139`. GitHub confirmed OPEN/draft with the intended 30 files; CI checks were running at the last inspection. No merge or deployment occurred. GitHub MCP creation was denied by its token; authenticated `gh` created the PR after verifying no duplicate existed.

Continuation artifacts: `.tmp/ci-remediation-candidate.json` identifies the source-isolated snapshot and tested hashes; `.tmp/ci-remediation-tree.json` identifies the byte-preserving tree; `.tmp/ci-remediation-pr.md` records the published scope and blockers. The candidate was built from main without altering the shared checkout branch/index. It excludes unrelated shared-file changes and does not re-add NCD JavaScript fixes already present in its base.

## Verified Repairs

- COV tests supply a synthetic original customer-leg UETR and verify missing/invalid identifiers are rejected. Production validation remains unchanged.
- LIFE bridge now generates canonical UUIDv4 transfer identifiers using the existing `new_uetr` utility. Supplied transfer identifiers are not replaced. Bridge/exchange tests use their existing local doubles.
- Root requirements declare the NCD service's `python-barcode==0.15.1` dependency. API CI no longer suppresses dependency installation or pytest failures; image build still depends on the test job.
- Both NCD script variants reject malformed/unavailable registry data and display unavailable KPIs rather than stale values or verified zeros. Explicit identifier-publication rejection produces the existing synchronization warning without undoing or repeating a committed save.
- NCD workflow fixtures cover the existing current-main or ancestor-with-identical-build-inputs contract and source-binding receipt fields. No workflow approval condition was relaxed.
- `ScaffoldPersistedRecords.__len__` uses its existing hydrated snapshot under its lock, restoring list-like dashboard compatibility. No persistence write semantics changed.
- Replay validation no longer defaults absent/invalid counters to zero. Known grouped response shapes are parsed; unsupported/missing evidence is UNVERIFIED rather than PASS.
- Executor packaging tests accept equivalent grouped COPY instructions while retaining the exact source/destination requirements.
- Metrobank router tests use an injected asynchronous proxy and a minimal app; they verify exact path/body forwarding and preserve pending, forbidden and unavailable upstream responses. They no longer reach real network services or expect fabricated settlement finality.
- Bob repair fixtures supply the now-required explicit test slot, derive its environment names, and reject invalid/missing slots. No slot defaults or live identity grants changed.
- Proposal-pack tests independently calculate expected amounts from supplied registry fields instead of imposing obsolete hardcoded proposal values. Source data was not modified.
- Bootstrap rollback captures a private temporary UID-bound JSON patch restoring the complete prior pod template, since revision history is disabled. Rollback is armed before patching, still attempts deployment restoration after CSI restoration failure, preserves nonzero failure status and removes the temporary snapshot on exit. Existing earlier workflow steps are not covered by this final-stage snapshot.
- Payroll tests no longer replace the shared sovereign package globally, use test-scoped environment values, and supply a valid synthetic payload UETR.
- Statement adapters register readers without calling `connect()`, preserve multiple accounts at one bank, reject duplicate result labels before retrieval, and reject malformed or mismatched-account statements before publication. Retrieval errors are sanitized and routed with correlation metadata; routing failure propagates.
- Statement ingestion now checks the production EventBus acknowledgement rather than using the fire-and-forget helper. Missing publishers, non-OK acknowledgements and transport exceptions cannot report successful ingestion. This is event publication, not payment execution; durable deduplication and downstream Teams delivery are not established by these tests.
- Helm tests reflect the committed Graph, Redis and storage alias migrations without modifying live secrets or chart configuration. KorePulse coverage now renders both digest and tag image branches rather than requiring an empty default digest.

## Test Evidence

The combined repaired batch passed **312 tests**, with one existing `websockets.legacy` deprecation warning. Evidence: `.tmp/ci-remediation-fixed-final.xml` and `.tmp/ci-remediation-fixed-final.log`. This is NOT a passing full CI suite. Both edited workflows parsed as YAML and both edited NCD scripts passed `node --check`.

The separate complete `tests/test_korenet_infrastructure.py` partition then passed **10,705 tests**, with 30 FastAPI lifecycle deprecation warnings, in 846.67 seconds. Evidence: `.tmp/ci-scaffold-current.xml` and `.tmp/ci-scaffold-current.log`. The run finished normally; no background verification remains outstanding for this partition. These two runs are distinct scopes and do not establish full-repository CI success.

Earlier bounded current-source triage reports are retained at `.tmp/ci-remediation-bounded.xml`, `.tmp/ci-remediation-next.xml` and `.tmp/ci-remediation-payroll.xml`. Several failures in those snapshots have since been repaired above; they are historical triage results, not a final remaining-failure count. The first unbounded rerun did not produce completion evidence and is not counted as a test result.

## Unresolved Requirements

An isolated candidate based on main commit `2a21f1c7b93977d735e1c79ff106d589d6ac14f3` passed all **304 tests in its changed test files** (one existing deprecation warning). Evidence is `candidate-tests.xml`/`candidate-tests.log` under the temporary directory recorded in `.tmp/ci-remediation-candidate.json`. This does not replace a full Linux/Python 3.12 CI run. The current statement slice separately passed 34 tests; the Helm contract slice passed 105 tests. These scopes overlap and must not be added together.

Remaining reproduced blockers include the absent `RB-BOB-MCP-AGENT-CATALOG-DEPLOY-001` and `RB-PIPELINE-ROLLOUT-001` executor registrations, the Standard Bank tests' obsolete fixed-identity/bootstrap API assumptions, and the HSBC bundle's missing engagement/rail-requirements artifacts. Registration and OAuth authority changes require explicit policy direction; bank-facing content cannot be fabricated to satisfy a test. A renewed request for scoped policy approval returned owner-unavailable text, not approval. Those changes remain untouched.

The broad CI failure inventory includes additional secret-projection contracts, privileged runbook registrations, missing interfaces/artifacts and service route expectations. These need source-specific validation against current main; changing tests merely to match broken code is not remediation. Unrelated concurrent work exists in the shared checkout, including NCD source/test changes and executor workflow/Dockerfile edits. Any publication must isolate only reviewed changes and be tested against the resulting main-based tree.

One confirmed blocker requires an owner policy decision: [sovereign_override_gate.py](../../korenet_infrastructure/banking_rails/sovereign_override_gate.py) currently always allows overrides and its live-OAuth guard is a no-op. [The tests](../../tests/test_sovereign_override_gate.py) expect production fail-closed behavior plus an environment-based break-glass path. Neither unconditional overrides nor an environment-only break-glass should be selected silently by a CI repair. The assistant requested explicit approval to restore fail-closed production behavior without implicit override; the owner was unavailable, so no approval was inferred and the file was not changed.

Deployment remains blocked until CI remediation is complete, required policy decisions are recorded, the isolated changes are validated/merged, a new source-bound image passes release checks, and the owner provides fresh live rollout approval under the existing executor/PNR controls. Healthy current production probes and previously passing dry runs do not waive these requirements.