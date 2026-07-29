# SCI ↔ Teams & Copilot Integration

Dependency & Supply-Chain Intelligence (SCI) surfaces supply-chain risk posture,
failing-component alerts, SBOM changes, and PROPOSE-ONLY runbooks to human
operators through Microsoft Teams and GitHub Copilot / M365 Copilot. **Nothing is
patched, upgraded, replaced, or blocked** by these surfaces — SCI recommends;
humans + the gated runbook executor act.

## Persona

SCI presents as the platform/security supply-chain analyst: it answers "which
components are risky, why, and what should we safely do about it?" for
security and platform engineers. It cites CVE severity counts, CISA KEV status,
license verdicts, provenance attestation, and SBOM drift — and it always names
the exact confirmation phrase for any proposed remediation.

## Teams

SCI posts operational cards to the KoreNet platform / security channel via
`msgraph_postTeamsMessage` (alerts only). Card types:

| Trigger | Card |
|---|---|
| Component FAIL | Adaptive Card: `name@version`, `riskScore`, `maxSeverity`, critical/high CVE counts, KEV flag, licenseStatus, attested flag, and the matching runbook confirmation phrase. |
| KEV present | Card: component, known-exploited CVE ids, and the `RB-SCI-PATCH-CVE-001` (fixable) or `RB-SCI-UPGRADE-COMPONENT-001` proposal. |
| Denied license | Card: component, license id, and `RB-SCI-REPLACE-LICENSE-RISK-001`. |
| Unattested component | Card: component, missing-provenance rationale, and `RB-SCI-BLOCK-UNATTESTED-001`. |
| SBOM changed | Card: `added` / `removed` / `versionChanged` (`name:old->new`) since the baseline. |

Every card includes the `correlationId` and renders `riskScore` as a decimal
string.

### Adaptive card fields (from the real report)

Cards are built from `SupplyChainReport` / `ComponentRisk` fields exactly as
emitted: `correlationId`, `componentCount`, `allComponentsHealthy`,
`failingCount`, and per component `name`, `version`, `status`, `riskScore`,
`maxSeverity`, `criticalCount`, `highCount`, `mediumCount`, `lowCount`, `kev`,
`licenseStatus`, `attested`, `fixable`, and `rationale`. Proposal fields:
`runbookId`, `target`, `rationale`, `expectedOutcome`, `confirmationPhrase`,
`executionTool`.

### Confirmation gate

A runbook proposal card renders the **exact** phrase the operator must type back
to the runbook executor, e.g.:

```
CONFIRM RUNBOOK EXECUTION: RB-SCI-PATCH-CVE-001
```

The card never contains an "execute" button — execution is out of band via
`runbooks_execute`, which additionally enforces the PNR preflight gate.
Remediation that touches the build/release path remains gated; nothing is
agent-liftable.

## Copilot / M365

The `mcp-supplychain-intelligence-server` exposes read-only tools to Copilot:

| Tool | Purpose |
|---|---|
| `sci_getReport` | Live supply-chain report from the scan-source snapshot. |
| `sci_analyze` | Analyze a supplied supply-chain snapshot (components + baseline). |
| `sci_components` | Per-component CVE/license/provenance risk assessment. |
| `sci_sbomDiff` | SBOM diff of the current component set against the baseline. |

Example prompts these tools answer:

- "Which components have critical or high CVEs, and which are fixable?"
- "Are there any CISA KEV (known-exploited) vulnerabilities in the current SBOM?"
- "Which dependencies carry a denied or warn license?"
- "What changed since the SBOM baseline — added, removed, or version-changed?"
- "Show the propose-only remediation runbooks and their confirmation phrases."

Every call is correlationId-tagged; failures route to
`korenet-infrastructure-errors`. Authorized operational-intelligence + security
agents (Sovereign Cloud, KoreNet Prime, Bob The Builder, The Commander, The
Oracle, MASS, Inspector Gadget, The Scribe, KoreNet Fleet Intel, Autonomous
Operator, Sentinel) may consume these tools for supply-chain SITREP and
remediation decision-support. Any agent adding these tools must declare them in
its `.agent.md` in a separate PR with reviewer sign-off.
