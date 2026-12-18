# ALIE PEP - Open Policy Agent (OPA)

## Overview

This directory contains the OPA Rego policy and static data for the ALIE Policy Enforcement Point.

## Files

| File | Purpose |
|------|---------|
| `alie_pep.rego` | Main policy: default-deny, deny rules, obligation rules, decision output |
| `data.static.json` | Static reference data: allowed/blacklisted instruments, counterparty limits, thresholds |

## Identifying a counterparty

A counterparty code is a **brand, not a legal person**. The BIC directory carries 200 entities
named "Morgan" and 41 named "Merrill"; a broker-dealer arm is a different legal entity from the
bank, with a different balance sheet, a different master agreement and a different position in a
default waterfall. Credit is extended to exactly one of them, so a new counterparty must say which:

```json
{
  "name": "EXAMPLE-DEALER",
  "limit": 25000000,
  "legal_entity": { "bic": "AAAAGB2L", "name": "EXAMPLE DEALER LIMITED" }
}
```

Verify the BIC against the ISO 9362 directory rather than composing one — an invented BIC is
indistinguishable from a real one at review time. Entries predating this field are grandfathered in
`AlieCounterpartyLegalEntityTests`; **anything new without a `legal_entity` fails that test.**
Reusing an existing code for a different legal entity of the same brand is the failure it guards
against.

## Decision Model

The PEP produces one of three decisions:

| Decision | Meaning |
|----------|---------|
| `allow` | Action permitted with no additional constraints |
| `deny` | Action blocked; `deny_reasons` array explains why |
| `allow_with_obligations` | Action permitted if caller satisfies listed obligations |

## Deny Conditions

1. Instrument is blacklisted
2. Venue is blacklisted
3. Instrument not in allowed list
4. Notional exceeds the venue's own limit (the routing-channel cap)
5. Venue has no configured limit
6. Venue has no `venue_kinds` classification
7. Venue is a `PLATFORM` and the order names no executing counterparty
8. Named executing counterparty is not a configured `DEALER`
9. Venue is a `DEALER` and a different executing counterparty is named
10. Notional exceeds the executing counterparty's limit, or that counterparty has none
11. VaR breach flag active
12. Liquidity floor breached
13. Volatility cap breached (buy-side only)
14. PEP attestation missing when bypass is disabled

### Channel cap vs credit limit

Rule 4 caps the **routing channel**. Rules 6-10 cover **who owes us**: a `DEALER` venue is its own
counterparty, while a `PLATFORM` only routes and the dealer that fills carries the credit. Both
apply, so a platform order is bound by the smaller of the two.

## Obligation Conditions

1. **Stressed market**: requires human approval + dual-control
2. **Notional exceeds max**: must be reduced or split
3. **TIF enforcement**: default time-in-force applied
4. **Volatile market**: aggressiveness downgraded to LOW
5. **Stressed market**: aggressiveness downgraded to DEFENSIVE

## How to Disable PEP Bypass

PEP bypass is **disabled by default** (`pep_bypass_allowed: false` in `data.static.json`).

To ensure it can never be enabled:
1. Set `pep_bypass_allowed` to `false` in `data.static.json`
2. Remove any environment variable override: `unset ALIE_PEP_BYPASS`
3. In the ALIE policy YAML, ensure `pep.bypass_allowed: false`
4. Deploy OPA with `--set decision_logs.console=true` to audit all evaluations

## Testing

```bash
# Evaluate a sample input against the policy
opa eval -d alie_pep.rego -d data.static.json -i sample_input.json "data.alie.pep.result"

# Run unit tests (if alie_pep_test.rego exists)
opa test . -v
```

## Input Schema

```json
{
  "action": "execute_rebalance",
  "objective_id": "OBJ-TREA-USD00001",
  "context": {
    "instrument": "US-TBILL-3M",
    "venue": "TRACE",
    "notional": 2500000,
    "side": "buy",
    "market_regime": "normal"
  },
  "risk_flags": {
    "var_breached": false,
    "liquidity_floor_breached": false,
    "volatility_cap_breached": false
  },
  "pep_attestation_present": true
}
```
