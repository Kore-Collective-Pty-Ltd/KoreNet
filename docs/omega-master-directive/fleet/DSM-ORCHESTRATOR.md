# DSM-ORCHESTRATOR — Desired-state manifest remediation (orchestrator, 2026-11-22)

## Scope
`config/desired-state/*.json` — the authoritative desired-state manifests:
`global.core.json`, `cluster-akskoreneet.korenet.json`,
`cluster-sa-southafricanorth.banks.json`, `cluster-sa-southafricanorth.korenet.json`,
`cluster-sea-southeastasia.banks.json`.

## Directive §1 application

1. **Redundancy floor.** Every component whose documented envelope permits
   `MaxReplicas >= 2` now has `MinReplicas = 2` ("scaled up by default",
   "a single running replica does not satisfy a higher approved target" —
   the Max headroom is the documented higher target; floor-2 is the
   role-appropriate baseline for redundancy). MaxReplicas untouched — sanctioned
   burst headroom preserved.
   - **70 components raised** (1→2). Files: global.core (1: omega-engine),
     akskoreneet.korenet (1: omega-engine), sa-southafricanorth.korenet (68).
   - **29 components carry Max>=5 headroom** (ledger-layers 30, ledger-core 20,
     satellite-feed 20, gbcc/jpm/banking/cases/fx/… 10) — floor kept at 2;
     owner may raise the approved floor if the full headroom is the intended
     steady-state.
2. **Singletons annotated, not silently lifted.** 195 components with
   `MaxReplicas == 1` (all 32 bank agent-nodes in `*.banks` manifests —
   per-institution connectors — plus korenet-umbrella singletons) carry
   `korenet.io/singleton: "documented-single-instance-target; uplift requires
   authorised owner decision"`. Bank agent nodes are signing/connector roles —
   uplift requires leader-election/fencing (IDEMP fleet workstream).
3. **Human-only scale-down marker.** All 298 components carry
   `korenet.io/scale-down-requires: authenticated-human-instruction` +
   `korenet.io/approved-replicas` — consumed by `ScaleInstructionReconciler`
   (KoreNet.OmegaEngine/DesiredState) and the GitOps/CI verification
   (scripts/verify_scale_targets.py — GITOPS-CI workstream).
4. **Quorum flag.** `korechain-validators` (Min=Max=1, quorum role) flagged
   `korenet.io/quorum-flag` + `korenet.io/fencing-required` — below the 3-node
   quorum floor; uplift requires fencing + owner decision.
5. **Basis recorded.** Every change is in `Amendments[]` on each manifest
   (`by: owner-directive-2026-11-22-benjii-prime-fleet`) and `floor-basis`
   metadata per component.

## Numbers
- 5 manifests, 298 components, all annotated.
- 70 raised to floor-2; 195 singletons annotated; 1 quorum flag; 0 scale-to-zero
  or suspend-on-idle fields existed in the DSMs (verified — none present).

## Campaign status — closeout (2026-11-29)

**Status: closeout.** The DSM redundancy/singleton/instruction posture above is
now part of a converged fleet rollout rather than a pending desired-state-only
change. The campaign register is `CONSOLIDATED-GAPS.md`; its end-state split is
authoritative. Current state relevant to DSM operations:

- **Converged/closed:** omega-engine `0.2.0-full-caps` rollout with scale-control
  wiring; payment-truth store volume wiring; wave30 fleet convergence at
  337/337 deployments on the corrected digest with 0 CrashLoopBackOff; GitOps
  re-enabled and final state `sync=Synced health=Healthy`.
- **In-flight acceptance:** deployment evidence records the standalone module
  images rebuilt net10 and rolled with 20/20 rollouts / 29/29 pods healthy, but
  final owner acceptance/digest confirmation remains a closeout action.
- **Still owner/external gated:** credential rotation + coordinated git-history
  scrub; CSRB ZAR 1B re-attestation; production `settlement_transactions`
  SPENDABLE-row review/signoff; real external bank transports/endpoints;
  residual desk topology, agent-grant, and repair-scope decisions.

This closeout does **not** relax the human-only scale-down marker, singleton
annotations, or quorum/fencing requirements. Those controls remain binding.

## Unresolved / owner decisions
- Bank agent-node singletons (32+3): uplift to 2 requires fencing design —
  flagged, not lifted.
- `korechain-validators` quorum floor — needs ≥3 with fencing; owner decision.
- 29 Max>=5 services: floor-2 applied; whether the approved steady-state is the
  full Max is an owner capacity decision (recorded in coverage matrix).
