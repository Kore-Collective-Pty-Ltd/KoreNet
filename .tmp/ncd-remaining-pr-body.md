## Summary
Publish the tested NCD save-remediation candidate without deploying it. This is a partial implementation of NCD_SAVE_FAILURE_REMEDIATION, not a claim of completed provider verification or registry readiness.

- Return actionable save/identifier errors, missing requirements and correlation IDs; preserve authoritative failedChecks and legacy partial-edit behavior.
- Validate submitted amounts, currencies, identifiers and issuer fields before persistence; reject non-finite values without rounding.
- Add tenant-bound M365 admin source-mapping proposals and separate-person approve/reject review with version checks. Approved mappings remain UNVERIFIED and become STALE when instrument identity, amount or currency changes.
- Commit validated changes before index publication; expose postcommit synchronization failures without encouraging duplicate saves.
- Replace the NCD push-triggered build/deploy workflow with manual build-only dispatch, exact source/confirmation validation, commit-tagged ACR output and a digest receipt containing correlation/causation metadata. Remove latest tagging, AKS credentials, kubectl deployment and exec steps.

## Verification
- 128 isolated regression tests passed, 0 failures: test_ncd_single_instrument_isolation.py, test_ncd_rollback_api.py and test_ncd_portal_html.py.
- Includes actual JS save-handler tests, Flask route/auth tests, single-record persistence and mapping invalidation tests, workflow structure checks, and execution of the receipt emitter using synthetic values.
- Snapshot base: beab65de6a35782ce8c67a4437794513f0e1f936. Main at 785eb9a42bfc2aa86937da601a835797e05ca56d had no changes to these paths or checked shared dependencies.
- Exact eight-file tree: f8c6dfa8755122d5152474cf3c484948397e085f. Published commit: 6ba05825eb3cc0087b8c0abdb31892d45b046247.
- git diff --check passed; shared checkout HEAD and index preserved through isolated-index publication.

## Remaining Work / Governance
- Draft: trusted provider retrieval, automatic verified funding/settlement linkage and full Euroclear/registry-readiness integration remain incomplete.
- Existing lifecycle audit/EventBus delivery is best-effort; durable audit and end-to-end Teams delivery are not established by this change. Build receipt is an artifact, not proof of EventBus delivery.
- No payment execution, fund movement, signing, approval-gate bypass, merge, image-build dispatch or deployment performed.
- Future image build requires manual build-only confirmation and exact current-main SHA. Deployment remains a separate governed rollout; no live NCD application update is claimed.

CorrelationId: ncd-save-pr-6ba05825eb3cc0087b8c0abdb31892d45b046247

## Follow-Up: Evidence Assessment And Delivery Outcomes

Published commit: `14a9680e2beab4ea259eea78e82e280b767bf9d3`.
Exact follow-up tree: `2bc71eba832347432616b97b7f4f87783e374b69`.

- Add read-only, version-bound mapping assessments. Approved mappings remain unverified; provider verification is NOT_PERFORMED and registry readiness is NOT_DETERMINED.
- Load assessment when the edit panel opens; reject late responses targeting another instrument, display retrieval failures, and escape displayed values across all three JavaScript copies.
- Discover the existing mapping endpoint and actual NCD readiness route through the shared control-center catalogue. No new service/agent authorization grants.
- Replace daemon-thread lifecycle sends with bounded, broker-acknowledged publication, preserving legacy consumer fields and adding correlation metadata.
- Report local audit-write failures and publication failures with sanitized structured errors, existing observer routing and operator-visible warnings. A completed save stays successful; warnings do not invite duplicate submission.
- Test the HTTP control-center adapter against an explicit catalogue fixture instead of a changing production catalogue count.

### Verification

159 tests passed with no exclusions on the exact isolated snapshot, including the NCD guard, Flask routes/auth, real JavaScript helper execution, workflow checks and shared control-center suite. The nine-file follow-up passed `git diff --check`; candidate hashes were checked before publication. Shared checkout HEAD and staged entries were preserved. The earlier eight-file/128-test evidence above describes the preceding commit only.

### Explicit Limits

Acknowledged sending is not a transactional outbox or persisted replay. Registry, local audit file and broker do not share an atomic commit. Broker acknowledgment is not consumer or Teams receipt. Provider-backed identity/provenance and verified funding/settlement linkage remain unresolved. No image-build dispatch, merge, deployment, live instrument mutation, financial execution or signature was performed. Existing build-only workflow and deployment gates are unchanged by this follow-up.

CorrelationId: ncd-followup-14a9680e2beab4ea259eea78e82e280b767bf9d3

## Remaining Code Committed

Published commit: `c1098f4318dd48d26bc78fba621061e0280679f6`.
Tree: `2edc4666577939e9733e7049e45c5b86f3b47716`.

- Remove synthetic Core Banking health, posting-status, artifacts and nostro fallbacks. Unavailable provider evidence returns a correlated 503 BLOCKED response.
- Validate GET payload shapes and requested identities, reject ambiguous fields and malformed values, and propagate caller cancellation. Posting behavior is unchanged.
- Add the remediation notes with the current source and delivery limitations, distinguishing historical observations from current candidate validation.
- Independently rerun 159 isolated NCD/control-center tests. All nine published follow-up files match that snapshot, and the corresponding local source hashes are unchanged.
- Clean-build and run 46 connector tests against the PR's dependency sources in an isolated snapshot, including its Fabric.Data protobuf input. TRX confirms 46 executed and passed, zero failures or errors.
- The three-file commit passed whitespace and exact-file-membership checks. Remote SHA verified; shared HEAD and staged entries preserved. No unrelated working-tree changes were committed.

### Completion Requirements

This remains a draft, not a completed production remediation. Automatic verified linking and full registry readiness require an approved tenant-scoped source contract and verifiable provider/settlement records. A mapping review or editable VERIFIED label is not that evidence. Durable replay and confirmed downstream/Teams delivery remain unimplemented or unverified; acknowledged publication does not establish either. CI, review, image build and governed deployment must finish before release can be claimed. No merge, build dispatch, signing or deployment was performed.

CorrelationId: ncd-remaining-c1098f4318dd48d26bc78fba621061e0280679f6