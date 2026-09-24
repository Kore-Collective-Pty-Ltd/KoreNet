package alie.pep

import future.keywords.in
import future.keywords.if
import future.keywords.contains

default decision := "deny"

decision := "allow" if {
    not any_deny
    not any_obligation
}

decision := "allow_with_obligations" if {
    not any_deny
    any_obligation
}

decision := "deny" if {
    any_deny
}

# ─────────────────────────────────────────────────────
# Deny rules
# ─────────────────────────────────────────────────────

deny contains msg if {
    input.context.instrument in data.static.blacklisted_instruments
    msg := sprintf("Instrument %s is blacklisted.", [input.context.instrument])
}

deny contains msg if {
    input.context.venue in data.static.blacklisted_venues
    msg := sprintf("Venue %s is not approved.", [input.context.venue])
}

deny contains msg if {
    not input.context.instrument in data.static.allowed_instruments
    msg := sprintf("Instrument %s is not in the allowed list.", [input.context.instrument])
}

deny contains msg if {
    some cp in data.static.counterparty_limits
    cp.name == input.context.venue
    input.context.notional > cp.limit
    msg := sprintf("Notional %v exceeds counterparty limit %v for %s.", [input.context.notional, cp.limit, input.context.venue])
}

# A venue with no configured limit would otherwise trade uncapped, since the rule above only
# binds when a matching entry exists. A credit limit is a treasury control, not a default.
deny contains msg if {
    every cp in data.static.counterparty_limits {
        cp.name != input.context.venue
    }
    msg := sprintf("Venue %s has no counterparty limit configured. Set one in counterparty_limits before trading with it.", [input.context.venue])
}

# The cap above is on the ROUTING CHANNEL. The rules below cover who actually owes us: a DEALER
# venue is its own counterparty, a PLATFORM only routes and the dealer that fills carries the
# credit. Keep these in step with ResolveCreditCounterparty in AliePepAuthorizationService.cs.

# Fail closed on an unclassified venue: without a kind we cannot tell whether the venue carries
# the credit itself, so we cannot tell whose limit to apply.
deny contains msg if {
    every v in data.static.venue_kinds {
        v.name != input.context.venue
    }
    msg := sprintf("Venue %s has no venue kind configured. Classify it as DEALER or PLATFORM in venue_kinds before trading with it.", [input.context.venue])
}

deny contains msg if {
    some v in data.static.venue_kinds
    v.name == input.context.venue
    v.kind == "PLATFORM"
    not input.context.executing_counterparty
    msg := sprintf("Venue %s is a multi-dealer platform, so executing_counterparty is required. Credit is owed by the dealer that fills, not by the platform.", [input.context.venue])
}

deny contains msg if {
    some v in data.static.venue_kinds
    v.name == input.context.venue
    v.kind == "PLATFORM"
    input.context.executing_counterparty == ""
    msg := sprintf("Venue %s is a multi-dealer platform, so executing_counterparty is required. Credit is owed by the dealer that fills, not by the platform.", [input.context.venue])
}

# A platform fill must land on a dealer; routing one platform through another leaves the credit
# counterparty still unidentified.
deny contains msg if {
    some v in data.static.venue_kinds
    v.name == input.context.venue
    v.kind == "PLATFORM"
    input.context.executing_counterparty != ""
    not is_dealer(input.context.executing_counterparty)
    msg := sprintf("Executing counterparty %s is not a configured DEALER. A platform order must be filled by a dealer.", [input.context.executing_counterparty])
}

# Bilateral: naming a different party would put the exposure somewhere other than where the
# order says it is.
deny contains msg if {
    some v in data.static.venue_kinds
    v.name == input.context.venue
    v.kind == "DEALER"
    input.context.executing_counterparty != ""
    input.context.executing_counterparty != input.context.venue
    msg := sprintf("Venue %s is a bilateral dealer, so executing_counterparty must be %s or empty; got %s.", [input.context.venue, input.context.venue, input.context.executing_counterparty])
}

# The executing counterparty's own limit is what binds when it differs from the venue.
deny contains msg if {
    some v in data.static.venue_kinds
    v.name == input.context.venue
    v.kind == "PLATFORM"
    is_dealer(input.context.executing_counterparty)
    some cp in data.static.counterparty_limits
    cp.name == input.context.executing_counterparty
    input.context.notional > cp.limit
    msg := sprintf("Notional %v exceeds counterparty limit %v for executing counterparty %s.", [input.context.notional, cp.limit, input.context.executing_counterparty])
}

deny contains msg if {
    some v in data.static.venue_kinds
    v.name == input.context.venue
    v.kind == "PLATFORM"
    is_dealer(input.context.executing_counterparty)
    every cp in data.static.counterparty_limits {
        cp.name != input.context.executing_counterparty
    }
    msg := sprintf("Executing counterparty %s has no counterparty limit configured. Set one in counterparty_limits before trading with it.", [input.context.executing_counterparty])
}

is_dealer(name) if {
    some v in data.static.venue_kinds
    v.name == name
    v.kind == "DEALER"
}

deny contains msg if {
    input.risk_flags.var_breached == true
    msg := "VaR breach flag is active. All executions denied until resolved."
}

deny contains msg if {
    input.risk_flags.liquidity_floor_breached == true
    msg := "Liquidity floor breach. Only defensive actions permitted."
}

deny contains msg if {
    input.risk_flags.volatility_cap_breached == true
    input.context.side == "buy"
    msg := "Volatility cap breached. Buy-side executions denied."
}

deny contains msg if {
    data.static.pep_bypass_allowed == false
    not input.pep_attestation_present
    msg := "PEP attestation is required. No bypass allowed."
}

any_deny if {
    count(deny) > 0
}

# ─────────────────────────────────────────────────────
# Obligation rules
# ─────────────────────────────────────────────────────

obligations contains obj if {
    input.context.market_regime == "stressed"
    obj := {
        "type": "require_human_approval",
        "detail": "Market regime is STRESSED. Human approval required before execution."
    }
}

obligations contains obj if {
    input.context.market_regime == "stressed"
    obj := {
        "type": "dual_control",
        "detail": "Dual-control approval required in stressed market conditions."
    }
}

obligations contains obj if {
    input.context.notional > data.static.max_notional_per_order
    obj := {
        "type": "cap_notional",
        "detail": sprintf("Notional %v exceeds max %v. Must be reduced or split.", [input.context.notional, data.static.max_notional_per_order])
    }
}

obligations contains obj if {
    obj := {
        "type": "enforce_tif",
        "detail": sprintf("Time-in-force must be %s per policy default.", [data.static.time_in_force_default])
    }
}

obligations contains obj if {
    input.context.market_regime == "volatile"
    obj := {
        "type": "downgrade_aggressiveness",
        "detail": "Market is volatile. Aggressiveness downgraded to LOW."
    }
}

obligations contains obj if {
    input.context.market_regime == "stressed"
    obj := {
        "type": "downgrade_aggressiveness",
        "detail": "Market is stressed. Aggressiveness downgraded to DEFENSIVE."
    }
}

any_obligation if {
    count(obligations) > 0
}

# ─────────────────────────────────────────────────────
# Output assembly
# ─────────────────────────────────────────────────────

result := {
    "decision": decision,
    "deny_reasons": deny,
    "obligations": obligations
}
