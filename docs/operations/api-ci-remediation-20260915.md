# API CI Remediation Checkpoint

Status: IN PROGRESS; NOT READY TO DEPLOY. No production mutation or new approval signing was performed during this remediation. Existing consumed/expired rollout envelopes cannot be reused.

## Portal Parent-Package Collection Repair

Published [PR #7427](https://github.com/Kore-Collective-Pty-Ltd/KoreNet/pull/7427), commit `639d5a29e584d7600430b5a9beafbac7085eb024`, base `b0411fc024a62eeeb75293f9a81807217eb4db86`, tree `9854b653bdb93b539ea93b730c1419355905d656`.

Run `35292031363`, Python 3.12 job `105436732093`, failed during collection of the portal ecosystem test: `services.shared` resolved through `korenet_infrastructure/services`, whose interceptor raised `attempted relative import beyond top-level package`. The earlier leaf-module collision tests missed this parent-package conflict. This test-only correction loads shared dependencies under a private filesystem-backed package, scopes its parent registration, and preserves global `services` bindings and `sys.path`.

All 15 tests pass separately on Python 3.10, 3.11 and 3.12 in isolated local environments using committed source dependencies. Subprocess regressions cover cached and search-path parent conflicts; package/standalone compatibility and offline transport coverage remain. Pinned formatter checks, formatting AST preservation, editor diagnostics, whitespace and exact one-file tree verification pass. These are local Windows results, not a full Linux CI pass. Evidence: `.tmp/ci-portal-parent-candidate.json`, `.tmp/ci-portal-parent-tree.json`, and `python310.xml`, `python311.xml`, `python312.xml` in the recorded stage. Shared HEAD/index were unchanged.

The older Python 3.10 report from run `35286886199` ends at 88% with `PYTEST_EXIT=124`, without a final failure summary. Its marker was concatenated to progress text and rejected by that revision's verdict helper. Current main instead runs `timeout 45m pytest -q` directly; no historical wrapper was restored or timeout weakened. Collection repair does not establish resolution of the separate full-suite timeout or remaining failures. No merge, deployment, signing or financial operation was performed in this continuation.

Scheduling blocker confirmed after publication: #7427 has credential/document guards and KoreAcademy checks queued, but no main CI Python matrix run. Current `.github/workflows/ci.yml` declares only `workflow_dispatch`. Git blame attributes the manual-only trigger block to snapshot commit `01753e9b4db` (#7425), not this repair. The proposed next action is to restore only `pull_request` testing for main, keeping push-triggered build/deploy paths disabled. No trigger was changed or workflow manually dispatched pending owner direction on that recently merged scheduling change.

## Shared Portal Import Collision

Published [PR #7424](https://github.com/Kore-Collective-Pty-Ltd/KoreNet/pull/7424), commit `e5e827e68f8b7eb246715f2e2b12b9f03d1c78a4`, base `0c9edc16e9d88aeea4ef0889d963fcf7459eaba2`, tree `b8468beec5a6466e5deed9c4fa14b0d000b1071e`.

The framework-list assertion from CI run `35278376982` passes alone but failed when the real CRM `portal_sovereign_profile` was preloaded. Shared modules were resolving unqualified dependencies through that cached service-local module. Package-loaded shared orchestrator/mesh modules now use sibling imports; standalone imports remain supported. Tests explicitly load the shared package, mock HTTP probes offline, and cover conflicting top-level module names plus standalone compatibility in subprocesses.

All 13 tests pass in the isolated stage using the committed profile and registry, excluding unrelated local profile edits. Pinned Black/isort and whitespace checks pass. AST comparison verifies the production changes outside dependency imports are formatting-only. The three-file tree preserved shared HEAD/index. Evidence: `.tmp/ci-portal-imports-candidate.json`, `.tmp/ci-portal-imports-tree.json`, and `tests.xml` in the recorded stage. No deployment or financial behavior was changed.

The dated ABSA PDF source exists only in the local workspace and has no history on main at inspection. Its document-specific CI failure remains open; no transaction source content was reconstructed or published. #7421 remained open with checks queued at the start of this continuation. Full CI and release readiness remain unverified.

## Approved ABN Manifest Contract Repair

After the owner instructed continuation of the proposed signed-contract change, published [PR #7421](https://github.com/Kore-Collective-Pty-Ltd/KoreNet/pull/7421), commit `935a49d3403fe3147b0ae63f7d2154ced43a3840`, base `0c9edc16e9d88aeea4ef0889d963fcf7459eaba2`, tree `748cd71c125adb6f0ecc3b4240256b25fe332f51`.

The canonical standalone ingress now owns both ABN hostnames and all three routes, including Account Information. Its duplicate in the credentials-page manifest is removed. Structured YAML comparison verifies the page ConfigMap, Deployment and Service are unchanged. Both rollout consumers retain the route set.

Account Information runbook version 2 requires `ingressManifestSha256` in addition to `manifestSha256`; the executor registration and spec require both. Missing, malformed or mismatched ingress hashes fail before Kubernetes access. Both reviewed files receive server-side dry-run validation and are applied together. A failed or partial apply triggers restoration of captured resources; both hosts are verified for all three paths. Fresh approval envelopes binding both hashes are required for future operations. Existing PNR, confirmation, signature, kill-switch and permission controls remain unchanged.

Verification: 25 offline tests pass in a source-isolated stage, including hash rejection, missing input, dry-run rejection, partial-apply rollback, post-verification rollback and both-host route checks. Pinned Black/isort, isolated executor `npm ci` and `tsc --noEmit`, whitespace checks and diagnostics pass. The exact 11-file candidate excludes unrelated NCD index edits and preserved shared HEAD/index. Evidence: `.tmp/ci-abnamro-candidate.json`, `.tmp/ci-abnamro-tree.json`, `.tmp/stage_abnamro_contract.cjs`, and `tests.xml` in the recorded stage. A registration-extraction assertion first rejected an ambiguous runbook-ID match; the title-bound extraction then passed.

This supersedes only the ABN contract-decision blocker below. No deployment, live Kubernetes request, credential retrieval, signing or financial execution occurred. Full CI, merge and deployment are not established by these focused checks.

## Remaining Contract Decisions

PR #7417 (`fix/api-ci-anchor-adadda76`) was verified OPEN at `9a8fac4841701a42d5b44b2d731ecc24c4133902`, with pre-commit and Python checks queued. Its scoped anchor-test results do not establish full-suite health.

Further triage of retained CI run `35278376982` found contract changes that must not be hidden by weakening tests:

- `api/fastapi/escrow_endpoints.py` rejects a missing LICK key during import. Only one route calls `verify_lick_signature`; merely removing the import guard to satisfy the loading test risks enabling other paths without signature verification. No escrow code or authentication control was changed.
- Both ABN manifests define `korenet/abnamro-tenant`. The credential-page copy provides one hostname and Account Information routing; the standalone ingress provides both hostnames but not Account Information. A local consolidation passed the two ingress tests, but caller inspection showed the Account Information runbook hashes/applies only the page manifest and the route-repair runbook permits exactly two routes. The incomplete three-file edit was withdrawn, with an empty Git diff against main verified. A complete repair needs coordinated canonical-ingress consumption, signed coverage for both manifest inputs, route validation, and mocked rollback tests; no live apply is authorized by these findings.
- `Scripts/Deploy-Phase0RunbookExecutor.ps1` has no BoFA edge RBAC apply step, matching the deployment-wiring assertion failure. Adding it would alter agent permission provisioning; neither the RBAC apply path nor its test was changed.

These remain unresolved failures, not waived checks. Approval for the runbook-contract or permission-provisioning changes must precede their implementation. No deployment, financial execution, signing or credential retrieval occurred in this triage.

## KoreBank And Build Contract Tests

Published [PR #7408](https://github.com/Kore-Collective-Pty-Ltd/KoreNet/pull/7408), initial commit `eb4a700cfae0a9519c94cf9917758109a04e6ce0`, follow-up head `3331f34db59be3c13f4d97f6eaff69a82338ec5d`, base `ddf7636d6406004db4f526a72e427e4cd665e880`, tree `7d84f94f17aac287f8442044f4aaf50ec5cff909`. Only two tests change; the production runbook and build workflow are unchanged.

- Correct the stale KoreBank valid-image fixture to the validator's existing `korebank-portal` repository; explicitly reject a legacy `banking-portal` digest. An autouse fixture blocks Kubernetes and public HTTP transports during all five tests, including mocked rollback and dry-run paths.
- Correct the executor build test's stale `env.DOCKERFILE` condition expectation to the existing `inputs.dockerfile` condition. Also verify input binding, file validation, environment export, validation/staging/build ordering, and Dockerfile consumption by the build command.

All six tests pass together in an isolated stage using exact committed dependencies. Pinned Black and repository-aware isort pass; editor diagnostics report no errors. The publication tree contains only the two test files; shared HEAD/index were unchanged during tree construction. Evidence: `.tmp/ci-korebank-candidate.json`, `.tmp/ci-korebank-tree.json`, and `tests.xml` in the recorded stage.

PR #7405 was verified merged as `35e27df56a89f3829cd39914b3902b1365a52cf3`; this continuation did not merge it. Earlier CI run `35278732454` ended with pre-commit and the Python matrix cancelled, not passed. #7408's checks were queued at publication.

During final verification, another action merged main into #7408 at `b300897cd1906b41fc9ce73ebfa787a08f2dd8d3`, then merged the PR as `1ff71d6a320ac9b042f10bc676392353e0ff83aa` at `2026-09-17T22:57:03Z`. This continuation did not perform that merge. A direct Git comparison confirms both tests, their runbook/workflow/config dependencies, and formatter settings are unchanged from tested commit `3331f34db59be3c13f4d97f6eaff69a82338ec5d`. The final PR diff remains two test files. Full-suite verification and deployment remain pending; the merge is not evidence of CI success.

## Controller Source Encoding

Published [PR #7405](https://github.com/Kore-Collective-Pty-Ltd/KoreNet/pull/7405), commit `a52614bd99f00ed8eb310fd6d3d323dd1717ce5f`, based on `7292c0d40cc3d80c77188af55727ce11c27f3bf7`, tree `1ce082d2afbd0915d258b34b20fecacea8e544a7`. The committed signoff controller contained invalid UTF-8 bytes at offsets 401 and 2171, causing the strict source-decoding failure in CI run `35271408875`. Exactly those two `0x9d` punctuation bytes were replaced with ASCII hyphens in an isolated source copy. One occurs in an XML summary; the other is in the `boardNote` response string. All other bytes and CRLF line endings are preserved; authentication and execution code are unchanged.

The unchanged controller-auth boundary tests pass against the pinned source stage (three tests). Strict UTF-8 decoding, exact byte-difference assertions, candidate hashes and one-file tree scope pass. No .NET compilation or deployment is claimed. Evidence: `.tmp/repair_controller_encoding.cjs`, `.tmp/ci-encoding-candidate.json`, `.tmp/ci-encoding-tree.json`, and `tests.xml` in the recorded stage. Shared controller edits were not overwritten; shared HEAD/index remained unchanged during tree construction.

Latest GitHub observations: #7401's Runbook Executor CI passed; #7398's Python matrix remains in progress on FX-1, FX-2 and FX-5, with pre-commit queued for `self-hosted, linux`. Repository runner enumeration returned zero, which does not enumerate organization runners. Organization runner inspection returned HTTP 403 requiring runner-management permission; no expanded credentials or runner-policy changes were attempted. #7398, #7401 and #7405 remain open. Merge and deployment are still pending, not waived by focused test passes.

## Executor Build-Context Parity

Published [PR #7401](https://github.com/Kore-Collective-Pty-Ltd/KoreNet/pull/7401), commit `b4f87c20326e22121a7b4d62a0016bed83e69f49`, based on `af99df308d1cc4032a2c95269cb455548e4b3cde`, tree `1b3cd7075b8037ee7d3f129f6940db5c71ceb7e2`. The existing parity test reproduced missing Dockerfile inputs on exact main-branch source. The correction adds 17 explicit paths to the PowerShell stager; Dockerfile, package contents, permissions, registrations and approval controls are unchanged.

The focused parity checks pass (three tests), every Dockerfile COPY source exists in the pinned Git tree, and PowerShell syntax parsing passes. The stage cleanup and copy script itself was not executed; no cloud build or deployment occurred. Evidence: `.tmp/ci-stager-stage.json` and `.tmp/ci-stager-tree.json`. A concurrent shared-index change stopped the first publication guard; the index was not restored or overwritten. Revalidation succeeded with shared HEAD/index unchanged, then the isolated commit was published.

The two reported payroll import-resolution tests pass in isolation but remain unresolved as possible collection-order failures. No payroll tests were changed in this continuation. PR #7398's Fleet Option3 Verify and Register Audit checks passed; pre-commit was still queued and Python matrix verification remained incomplete at this checkpoint. Neither PR has been merged by this session.

## Repository-Aware Isort Follow-Up

PR #7385 was subsequently observed merged as `a4a564ba3dfc3baca750efb09243157cc03870fd`; this session did not perform that merge. Its CI run `35271408875`, pre-commit job `105371472969`, still modified two test files. The minimal formatting stage lacked repository packages, causing isort to classify first-party imports incorrectly despite its earlier local pass.

Published [PR #7398](https://github.com/Kore-Collective-Pty-Ltd/KoreNet/pull/7398), commit `0d67af328dbe1017553bb7b917fcd5e132080ace`, based on `6f0d7895242e3d991b3642f018ed1a3350712a09`, tree `47923081d2127cb0a54c5f9c857a65a7d64499ab`. Only `tests/test_life_ladder_probe.py` and `tests/test_korenet_infrastructure.py` change: import-group spacing and one local `ValidationError` import order. No production or governance change.

Verification: Black 24.3.0 and isort 5.12.0 pass with explicit repository/src source paths; recorded hashes, scoped imports and non-import ASTs match the source-bound candidate. All eight staged LIFE tests and the moved-import infrastructure test pass (nine tests, four existing FastAPI deprecation warnings). Candidate construction preserved the shared Git HEAD/index. Evidence: `.tmp/ci-isort-layout-candidate.json`, `.tmp/ci-isort-layout-tree.json`, `.tmp/verify_isort_layout.py`, and `isort-layout-tests.xml` in the recorded stage. New CI run `35278732454` was queued at publication; full CI, merge and deployment are not claimed complete.

## Pinned Formatting And LIFE Test Follow-Up

PR #7382 is confirmed merged as `ef64d2181c3f275eaac9ac9f2975316d53e926e3`. Its completed pre-commit job `105177245945` reported seven Python files requiring Black/isort and the PowerShell bootstrap shell file requiring a final newline. The Python matrix still failed; retained report: `.tmp/pr7382-python312/pytest-report.txt`.

Published [PR #7385](https://github.com/Kore-Collective-Pty-Ltd/KoreNet/pull/7385), branch `fix/api-ci-format-adadda76`. Formatting commit `bd2e40c658a3ae7b2fd24f1ac79972cb9094a44d` is based on `abd400e0262fafbcda5064604f39774ed48371f9`; separate LIFE test repair `e60f6ab21dadac48b5cae24c8cc6c93846832039` is the final head, tree `729f06ace0730714a137ca848cc117e88c75dc9d`. GitHub confirmed OPEN at the final head with checks still running. No merge or deployment was performed.

- Recovered the existing minimal stage identified by `.tmp/ci-format-stage.json` and verified all original bytes against its recorded base. Rebased only after confirming target files and formatter settings were unchanged on current main.
- Applied the exact pinned hooks: Black 24.3.0, isort 5.12.0, pre-commit-hooks 4.5.0. Black preserved complete Python ASTs; after isort, scoped import inventories and non-import ASTs remained identical. Second-run checks for Black, isort, EOF and trailing whitespace passed without changes. The shell change is final-newline-only and passed Bash syntax validation.
- The large infrastructure test module has a 23-line formatting diff. Most formatting volume is line wrapping in the deployment script. Four mocked logging/timeout tests plus two subtests passed from the formatted stage; ten unrelated deployment-schema cases were not exercised by that scoped run.
- LIFE's all-green test incorrectly reused the governance response for LifeBridge health, omitting the required `status: ok`. Endpoint-specific mocks now verify success and reject unhealthy status, absent status and HTTP 503. All eight LIFE tests passed from the pinned-formatted stage; the production probe source matches the PR base and is unchanged.

Source manifests: `.tmp/ci-format-candidate.json`, `.tmp/ci-life-candidate.json`, corresponding tree files; formatter validation script `.tmp/validate_ci_format.py`. Formatting was performed only in the source-bound temporary stage, not across the shared checkout. Shared Git HEAD/index remained unchanged. Full pre-commit CI, the remaining Python failures, release build and deployment remain open; focused passes are not a full-suite success claim.

## September 17 Logging And CI Isolation

Published [PR #7382](https://github.com/Kore-Collective-Pty-Ltd/KoreNet/pull/7382), branch `fix/api-ci-september17-adadda76`. Initial commit `0e22f5f02bf33349fc21bd16e952c9d1c18dc195` is based on `d8fb72d3a3ca42a0d942e5d58ec8f70ba23514b0`; PowerShell prerequisite increment `a276c8500d6e9fb7dfa579a188b705257e0d222e`; final head `b2f4da7c5fe888fd14a2ea30ec67d9aae78bcfe5`, tree `f8afff18beea55309fe0aa6d9b247364bb48b216`. GitHub confirmed OPEN at that head. No merge or rollout was performed.

- Redact command arguments and captured stdout/stderr in deployment audit records, including direct failure emissions and timeout exception diagnostics. Internal subprocess results remain intact for parsing. Deployment schema and approval checks are unchanged.
- Remove the remaining sovereign package replacements in bank-ACK/vault-resolver tests; scope their environment changes. Explicitly select file-based mTLS mode in three Citibank tests to prevent inherited universal-mode settings from changing the test path.
- Bootstrap absent Linux x86_64 PowerShell under RUNNER_TEMP without elevation. Pin 7.4.13 with Microsoft's release SHA-256 `59e5df675dacbfe45374c32c1bf2480168a33243423c9b19252d0476fd1b748c`; verify before extraction and before PATH publication. Existing PowerShell 7.2+ is accepted. Both Python CI workflows invoke the prerequisite.
- Autonomy CLI tests use a fail-on-call Azure stub and verify inventory/hash rejection before Azure invocation. A corrupt-download test verifies no extraction or PATH publication after a checksum mismatch.
- CI job `104432243790` showed Black/isort mutating the generated Apex copy before pytest. Move those mutating hooks to an independent job/checkout; retain the existing advisory lint posture and nonmutating Black/isort checks in the test matrix. This addresses recurring byte-parity failures without weakening the synchronizer.

Verification on source-isolated candidates: logging/import slice 20 test cases plus two subtests (JUnit reports 22 outcomes), full Citibank class 25 passed, final workflow/bootstrap/Apex slice 11 passed. Six bootstrap/autonomy tests also passed under Linux/Python 3.12 in a network-disabled, read-only container. The image build exercised the real checksum-verified PowerShell download. These scopes overlap and must not be summed.

Evidence manifests: `.tmp/ci-september17-candidate.json`, `.tmp/ci-pwsh-candidate.json`, `.tmp/ci-lint-isolation-candidate.json` and corresponding tree files. The shared snapshot now reflects the final lint-isolation increment; earlier manifests are historical. JUnit under `september17/`: `logging-imports.xml`, `citibank.xml`, `pwsh/tests.xml`, `pwsh/isolation-tests.xml`. The local Linux verification image is `korenet-ci-pwsh-check:adadda76`; it was not pushed.

Remaining: ten other tests in the deployment-script module were deselected for focused logging validation and remain unverified/failing against the older runtime schema; no CI exclusions were added. Full repository Python matrix success, additional historical failures and release-image readiness remain open. No credentials retrieved, signatures minted, financial state changed or live runbooks executed by this workstream.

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