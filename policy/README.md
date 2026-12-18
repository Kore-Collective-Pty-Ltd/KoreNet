# KoreNet Policy-as-Code (Enhancement #21 — Rank 1)

Declarative authorization/governance policy served as signed OPA bundles and evaluated by
OPA sidecars (PDPs) co-located with each service. This is the Wave 0 foundational primitive
that the rest of the Top-100 enhancements consume.

See the blueprint: [`../docs/architecture/enhancements/02-policy-as-code-engine.md`](../docs/architecture/enhancements/02-policy-as-code-engine.md).

## Layout

```
policy/
  korenet/
    authz.rego          # main authorization policy (deny-by-default)
    authz_test.rego     # OPA unit tests (opa test ./policy)
  data.json             # role -> permitted action names (bundle data document)
  .manifest             # OPA bundle manifest (roots + revision)
```

## Doctrine

- **Deny by default.** A missing/unmatched policy denies (fail-closed).
- **Money movement is never auto-allowed.** `money_movement` actions carry the
  `require_dual_approval` obligation; the PEP must route them to the runbook gate
  (`CONFIRM RUNBOOK EXECUTION: <id>` + PNR preflight) — the policy alone never authorizes a payment.
- Decisions are logged with the input hash + bundle digest and LICK-anchored (see #70).

## Local development

```powershell
# Install OPA (once): https://www.openpolicyagent.org/docs/latest/#running-opa
opa test ./policy -v          # run unit tests
opa fmt --diff ./policy       # check formatting
opa build -b policy -o bundle.tar.gz   # build a bundle (Phase 2 signs with cosign)
```

## Evaluate a decision

```powershell
opa eval -b policy -I 'data.korenet.authz.decision' <<'JSON'
{ "actor": { "tier": "quantum-sovereign", "role": "operator" },
  "action": { "name": "getSettlementTotals", "money_movement": false } }
JSON
```

## CI

`opa test` + `opa fmt` are wired into the reusable governance gate
(`.github/workflows/_reusable-governance-gate.yml`), which every enhancement pipeline calls.
