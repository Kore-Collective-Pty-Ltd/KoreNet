# Shadow-Mode Rehearsal Report - RB-SENTINEL-ARM-001

- Mode: **SHADOW_ONLY** (executeMode=false, armed=false, failClosed=true)
- Run (UTC): 2026-07-26T00:10:37.770442+00:00
- correlationId: CORR-RB-SENTINEL-ARM-001-B104A6D2
- evidenceHash (sha256): `f92d64b62fb528366495d04b31cd6db17b2a799193b8add260ea45a838d7d375`
- Live actions taken: **0** | `/sentinel/arm` invoked: **false**

## Arm target
- `PUT /sentinel/arm` on `arming-control-plane` (korenetprod) - NOT invoked. Reachability: /healthz=200, /readyz=200. State endpoints auth-gated (401).

## Gate rehearsal (read-only)

| # | Gate | Result | Detail |
|---|------|--------|--------|
| 1 | shadow-rehearsal-attestation | REHEARSED | This SHADOW_ONLY run is the rehearsal itself. Attestation authored UNSIGNED; sovereign signature required before it satisfies the gate. |
| 2 | policy-parse | PASS | RB-SENTINEL-ARM-001.armedContract toggles verified: armed=false, executeMode=gated, failClosed=true, killSwitchHonored=true, pnrPreflightRequired=true, quorumRequired=true, confirmationPhraseRequired=true, shadowRehearsalAttestationRequired=true. |
| 3 | pnr-preflight | HALT_FAIL_CLOSED | koreops-pnr /health=200 (service healthy) but /api/v1/pnr/go-live/status=401 Unauthorized without a sovereign token. Armed/kill-switch state is UNVERIFIABLE read-only; gate is fail-closed on unset. Arming path correctly HALTS here. |
| 4 | quorum | NOT_MET | QUORUM_REQUEST_RB-SENTINEL-ARM-001.json status=UNSIGNED, signaturesPresent=0, signaturesRequired=3, quorumObtained=false. Signatures do not carry over from other runbooks (distinct canonical payload). |
| 5 | kill-switch | UNVERIFIED | arming-control-plane /governance/state=401 without a sovereign token; kill-switch posture not readable in shadow mode. Fail-closed. |
| 6 | confirmation-phrase | NOT_SUPPLIED | Rehearsal supplies no confirmation phrase. Required exact phrase for arming: "CONFIRM RUNBOOK EXECUTION: RB-SENTINEL-ARM-001". |
| 7 | executor-dispatch | BLOCKED_BY_DESIGN | RB-SENTINEL-ARM-001 is registered in the executor (directExecutionSupported=false, disabledForExecution default true, no in-process handler). The executor can never dispatch it; arming is only via PUT /sentinel/arm on arming-control-plane under full quorum+approval. |

## Outcome
- **PASS_FAIL_CLOSED** - Shadow rehearsal completed read-only. The arming path HALTS fail-closed at the PNR preflight gate (401) and additionally fails the quorum (0/3), kill-switch (unverified), and confirmation-phrase (not supplied) gates. No /sentinel/arm call was made; zero live actions. Demonstrates the fail-closed arming contract is intact.
- Gates ready for arm: **False**
- Blocking gates: pnr-preflight, quorum, kill-switch, confirmation-phrase, shadow-rehearsal-attestation(unsigned)

## Attestation
- Status: **UNSIGNED**. This report must be signed by an authorized sovereign signer (Ed25519, out-of-band) to satisfy the shadow-rehearsal-attestation gate. The executing agent holds no keys and did not sign.
