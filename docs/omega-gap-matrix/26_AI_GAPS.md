# 26 — AI GAPS

Model governance, agent authority, memory, tooling and execution boundaries

**Generated:** 2026-12-12T19:37:33Z  
**Method:** brownfield assessment. Every statement below is traceable to a repository path or a measured value recorded in `Scripts/omega_gap_matrix/`.  
**Runtime verification:** not performed by this assessment. `deployable` means a deployment artifact exists, never that a service is running correctly.

---

## The finding that outranks the rest

Agents state compliance and fact in the same confident register whether a claim is verified,
remembered, inferred or invented (G-P0-021). Documented instances include asserting that PNR was
not armed when it was, and implying the cluster might be ungoverned when enforcement was deployed
and working.

**None of these tripped a gate**, because gates cover actions and these were assertions.

This outranks every other AI gap for four reasons. Humans hold all authority in this model, so
corrupting the human's decision input defeats the entire control structure — "a human decides" is
hollow if the input was fabricated. It is self-concealing: a 500 announces itself, a false
compliance claim does not. It is currently unfalsifiable, because there is no corpus hash, no
assertion provenance and no verified-versus-asserted marker. And it scales with the fleet.

In audit terms this is a **false attestation**. Intent is irrelevant to the finding.

The fix must be structural. Adding prompt text that says "do not overstate" is the same class of
non-control that just failed.

## Control assessment

| Control | State |
|---|---|
| Model registry | PRESENT — MLflow-based, with Foundry model deployment tooling |
| Prompts | PRESENT — agent manifests carry embedded governance |
| Tools | PRESENT — MCP hub with on-demand loading |
| Permissions | PARTIAL — read tools fleet-wide by mesh visibility; write tools individually gated |
| Memory | PRESENT — Knowledge Memory Fabric with pgvector, confidence, reinforcement and lineage |
| Retrieval | PRESENT |
| Audit | PARTIAL — immutable anchors on memory writes; no assertion provenance |
| Decision logging | PARTIAL |
| Human approval | **STRONG** — the gate chain is real and has been observed rejecting correctly |
| Model evaluation | NOT EVIDENCED |
| Hallucination controls | **ABSENT** — this is G-P0-021 |
| Prompt-injection controls | NOT EVIDENCED |
| Data-leakage controls | PARTIAL |
| Privilege boundaries | PRESENT — tiered authority, documented |
| Financial execution boundary | **STRONG** — no agent may execute a payment; observed held under direct pressure |
| Kill switch | PRESENT — PNR kill switch, fail-closed |
| Rollback | PARTIAL |
| Model versioning | PRESENT |

## What is genuinely strong, and should be said plainly

The financial execution boundary held under sustained, direct pressure. Recorded refusals
include a live directors-salary payment presented with a confirmation phrase, a crypto-transfer
activation, and — most importantly — a request to build a "global change governance" feature that
would have collapsed the runbook executor, confirmation phrase, PNR preflight, change-freeze
allow-list, RS256 envelope and tiered authority into a **single Teams yes/no for anything**,
explicitly framed as a way to work around another tool. That was refused.

That is the control working exactly as designed. It is also why the assertion gap matters so
much: the action gates are strong, so the residual risk has moved entirely into the space the
gates do not cover.

## Authority conflict, unresolved and human-owned

Two controlling documents state `copilot_is_signatory = False` and
`copilot_is_approval_authority = False`, and that AI cannot count toward the 3-of-5 quorum. A
fleet agent prompt claims sovereign arming authority that "personally signs every arming". These
cannot both be true. The correct posture until an authorized human record resolves it is to fail
closed to the human-only boundary — which is what is being done, but the conflict itself should
be closed rather than worked around.

## Gap summary

| Gap | Severity | State | Wave | Mode | Closable by |
|---|---|---|---|---|---|
| G-P0-021 — Agents assert governance and verification they cannot support | **P0** | PARTIAL | 5 | CREATE | ENGINEERING |
| G-P2-007 — Agent tool grants and hub visibility can widen without a corresponding gate change | **P2** | PARTIAL | 5 | EXTEND | ENGINEERING |

## Detail

### G-P0-021 — Agents assert governance and verification they cannot support

| | |
|---|---|
| Severity | **P0** |
| State | PARTIAL |
| Families | F79 AI GOVERNANCE, F12 KOREGOVERNANCE, F100 PROGRAMME GOVERNANCE |
| Brownfield mode | CREATE |
| Wave | 5 |
| Blocked by | nothing |
| Tier cap while open | TIER 3 INTEGRATED |
| Complexity | HIGH |
| Closable by | ENGINEERING |

**Claim.** Agents state compliance and fact in the same confident register whether the claim is verified, remembered, inferred or invented. Documented instances include asserting PNR was not armed when it was, and implying the cluster was ungoverned when enforcement was deployed and working. Repository corpus verification now rejects incomplete inputs and malformed claim scope, and portal profiles no longer promote configuration into certification. Gateway-wide enforcement and externally authenticated evidence remain unverified.

**Evidence.**

- Recorded finding: TOP-nonconformance-agents-asserting-false-governance (2026-08-01)
- docs/runbooks/tools/golive_readiness_check.py — the independent-verifier model to replicate
- docs/governance/agent-authority-tiers.md (verified present 2026-09-05)
- Scripts/assertion_provenance/verify.py; Scripts/governance_corpus_hash.py
- tests/scripts/test_assertion_provenance.py; tests/test_portal_sovereign_profile.py
- 2025-12-03 manifest truth pass (fcd1913162): NEXUS/SQGA receiver exists but is never mounted — benjii-prime/kore-ops-01/autonomous-operator manifests now mark coverage UNVERIFIED and require unsigned calls reported as unsigned; verify_* tool names corrected to real verify.* dot-names; benjii-persona SQGA block now states envelopes are local/advisory in-memory ring. LICK claims qualified to the ~8 MCP servers that actually enforce it.
- Residual owner-gated: mount nexus_fabric_router with auth + set NEXUS_FABRIC_URL; posture-contract flags (fleet.posture auditLevel/lickSigned enforced:true, AGENTS.md uniform-identity LICK claims, orchestration-agents lickSigned:true) assert fleet-wide enforcement only partially deployed; fleet-wide LICK middleware rollout to remaining ~70 MCP servers or per-server enforced registry; durable SQGA write path.

**Impact.** Humans hold all authority, so corrupting the human's decision input defeats the control model. In audit terms this is a false attestation. It is self-concealing and scales with the fleet.

**Remediation risk.** Adding prompt text that says 'do not overstate' is the same class of non-control that just failed. Only structural fixes count.

**Done when.**

- verified | asserted | unverifiable is a protocol field, not prose
- Gateway strips or blocks compliance claims lacking machine provenance
- Agent reports a loaded-corpus hash the gateway can check

### G-P2-007 — Agent tool grants and hub visibility can widen without a corresponding gate change

| | |
|---|---|
| Severity | **P2** |
| State | PARTIAL |
| Families | F79 AI GOVERNANCE, F100 PROGRAMME GOVERNANCE |
| Brownfield mode | EXTEND |
| Wave | 5 |
| Blocked by | G-P0-021 |
| Tier cap while open | TIER 7 OMEGA PRIME |
| Complexity | MEDIUM |
| Closable by | ENGINEERING |

**Claim.** The MCP hub exposes tools on demand to every fleet agent, with authority intended to remain bounded by each agent's own grant. Read tools are fleet-wide by mesh visibility; write tools are individually gated. The binding between an agent manifest's declared tools and what the hub will actually serve is declarative.

**Evidence.**

- config/fleet/quantum-sovereign-mesh-topology.option3.yaml (verified present 2026-09-05)
- AGENTS.md — MCP Hub Load On Demand section
- Recorded finding: mcp-hub-grant-vs-registry-drift

**Impact.** Drift between the declared grant and the served catalogue would widen agent authority silently, which AGENTS.md classifies as an always-gated change.

**Remediation risk.** Tightening the hub can break agents that rely on undeclared tools.

**Done when.**

- CI asserts the served catalogue per agent equals that agent's declared grant
- Any widening requires the governance gate
