# KoreNet Ensure Orchestrator + Digital Twin (scaffold)

This directory is a **self-contained, read-only-by-default** deliverable that answers two
requests:

1. *"Build an AI orchestrator to ensure all the above is there"* → **Ensure Orchestrator**
2. *"Activate a digital twin in the tenant where it's running, connected to it"* →
   **gated twin activation** (scaffold + runbook only — live activation is operator-gated)

It **does not** duplicate any of the existing 39 orchestrator modules. Instead it composes the
existing read-only [KoreNet Verification Suite](../Scripts/Invoke-KoreNetVerificationSuite.ps1)
and the runbook executor, following the same safety posture.

---

## 1. Ensure Orchestrator (read-only)

[`ensure/Invoke-KoreNetEnsureOrchestrator.ps1`](ensure/Invoke-KoreNetEnsureOrchestrator.ps1)
verifies the fleet + platform surface declared in
[`ensure/ensure-manifest.yaml`](ensure/ensure-manifest.yaml):

| Domain | What it ensures |
|---|---|
| `agents` | All `.github/agents/*.agent.md` declare `model: claude-opus-4-8`; `benjii-prime` keeps its maximal grant; `bob-the-builder` holds **no** bank rails |
| `teamsManifests` | All Teams manifests are version `777777.0.0`; reports (advisory) any missing `eventbus-dashboard` tab |
| `mcp` | Every watchdog-monitored MCP server resolves in the hub (`.vscode/mcp.json`) |
| `digitalTwin` | Twin scaffold present; **never** activates it |
| `platform` | Optionally runs the read-only Verification Suite (`-RunVerificationSuite`) |

**Run it:**

```powershell
# Read-only conformance scan (repo state only)
pwsh -File orchestration/ensure/Invoke-KoreNetEnsureOrchestrator.ps1

# Also probe the live platform + emit the gated twin activation PROPOSAL
pwsh -File orchestration/ensure/Invoke-KoreNetEnsureOrchestrator.ps1 -RunVerificationSuite -ProposeTwin
```

- Emits **structured JSON logs** (`correlationId`/`severity`/`timestamp`/`source`) per doctrine §8.
- Writes a JSON conformance report to `receipts/ensure-conformance-<stamp>.json`.
- Exits **non-zero** if any `GAP` or `ERROR` is found (fail-explicit). Advisories do not fail.
- It **never** writes, deploys, moves funds, or executes a runbook.

---

## 2. Digital Twin — gated activation

Per [`100-digital-twin-environment.md`](../docs/architecture/enhancements/100-digital-twin-environment.md)
(Rank 99), the twin is a **high-fidelity, fully isolated replica**. Risk N ("twin accidentally
connects to prod") is **HIGH**, so activation is gated and fail-closed.

| Asset | Purpose |
|---|---|
| [`twin/RB-TWIN-ACTIVATE-001.runbook.yaml`](twin/RB-TWIN-ACTIVATE-001.runbook.yaml) | Gated activation runbook (shadow by default) |
| [`twin/twin-namespace.template.yaml`](twin/twin-namespace.template.yaml) | Isolated namespace + **default-deny** NetworkPolicy (isolation guard) + cost quota |
| [`twin/twin-provision.bicep`](twin/twin-provision.bicep) | Isolated provisioning scaffold in a **separate subscription** — no prod peering, no prod secrets, synthetic data only |

### Isolation invariants (enforced by gates, doctrine §H/§I/§O)

- Separate subscription — **no** network peering to `korenetprod`.
- **No** prod credentials / prod Key Vault references injected.
- **Synthetic / anonymized data only** — never a prod data copy.
- **No** real money rails connected.
- Automated isolation verification (`T00`/`T04`) must pass **before and after** provisioning;
  any prod reachability triggers immediate teardown (`T99`) + `CRITICAL` audit event.

### To activate (operator-gated — the agent will not do this)

The Ensure Orchestrator only **proposes** activation. To actually activate the twin, an operator
must run the runbook with the **exact** confirmation phrase:

```
CONFIRM RUNBOOK EXECUTION: RB-TWIN-ACTIVATE-001
```

and satisfy all gates: `confirmationPhrase`, `isolationVerified`, `syntheticDataOnly`,
`costApproved`, `quorumApproval`. The runbook defaults to **shadow** (plan-only) mode; no live
resource is created until every gate passes.

> The twin is "connected to" the tenant only in the sense of running **in an isolated
> subscription within the same tenant** — it is network-sealed from production by construction.
