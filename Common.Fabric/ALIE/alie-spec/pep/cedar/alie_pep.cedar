// ALIE Policy Enforcement Point - Cedar Policy
// Default-deny. All actions require explicit permit.
// Evaluated before every execution submission.

// ─────────────────────────────────────────────────────
// DENY: Blacklisted instruments
// ─────────────────────────────────────────────────────
forbid (
    principal,
    action == Action::"ExecuteTrade",
    resource
)
when {
    resource.instrument in [
        "CRYPTO-MEME-TOKEN",
        "LEVERAGED-INVERSE-3X",
        "UNRATED-CORP-BOND"
    ]
};

// ─────────────────────────────────────────────────────
// DENY: Blacklisted venues
// ─────────────────────────────────────────────────────
forbid (
    principal,
    action == Action::"ExecuteTrade",
    resource
)
when {
    resource.venue in [
        "UNREGULATED-OTC-DARK",
        "SANCTIONED-EXCHANGE"
    ]
};

// ─────────────────────────────────────────────────────
// DENY: VaR breach active
// ─────────────────────────────────────────────────────
forbid (
    principal,
    action == Action::"ExecuteTrade",
    resource
)
when {
    context.risk_flags.var_breached == true
};

// ─────────────────────────────────────────────────────
// DENY: Liquidity floor breached
// ─────────────────────────────────────────────────────
forbid (
    principal,
    action == Action::"ExecuteTrade",
    resource
)
when {
    context.risk_flags.liquidity_floor_breached == true
};

// ─────────────────────────────────────────────────────
// DENY: Volatility cap breached (buy-side only)
// ─────────────────────────────────────────────────────
forbid (
    principal,
    action == Action::"ExecuteTrade",
    resource
)
when {
    context.risk_flags.volatility_cap_breached == true &&
    resource.side == "buy"
};

// ─────────────────────────────────────────────────────
// DENY: Counterparty limit exceeded
// ─────────────────────────────────────────────────────
forbid (
    principal,
    action == Action::"ExecuteTrade",
    resource
)
when {
    resource.notional > context.counterparty_limit
};

// ─────────────────────────────────────────────────────
// DENY: Venue with no counterparty limit supplied
// The rule above only binds when a limit is present, so an absent one would trade uncapped.
// ─────────────────────────────────────────────────────
forbid (
    principal,
    action == Action::"ExecuteTrade",
    resource
)
unless {
    context has counterparty_limit
};

// ─────────────────────────────────────────────────────
// DENY: Credit counterparty not established
// The cap above is on the routing channel. Credit is owed by whoever fills, which on a
// multi-dealer platform is not the venue. Cedar takes these as resolved context inputs; the
// resolution itself lives in ResolveCreditCounterparty in AliePepAuthorizationService.cs and
// is mirrored in alie_pep.rego.
// ─────────────────────────────────────────────────────
forbid (
    principal,
    action == Action::"ExecuteTrade",
    resource
)
unless {
    context has venue_kind
};

// A platform order must name the dealer behind the fill.
forbid (
    principal,
    action == Action::"ExecuteTrade",
    resource
)
when {
    context.venue_kind == "PLATFORM"
}
unless {
    context has executing_counterparty_is_dealer &&
    context.executing_counterparty_is_dealer == true
};

// The filling dealer's own limit is what binds.
forbid (
    principal,
    action == Action::"ExecuteTrade",
    resource
)
when {
    context.venue_kind == "PLATFORM" &&
    resource.notional > context.executing_counterparty_limit
};

forbid (
    principal,
    action == Action::"ExecuteTrade",
    resource
)
when {
    context.venue_kind == "PLATFORM"
}
unless {
    context has executing_counterparty_limit
};

// ─────────────────────────────────────────────────────
// PERMIT: Allowed instruments in normal/volatile regime
// ─────────────────────────────────────────────────────
permit (
    principal is ALIE::Engine,
    action == Action::"ExecuteTrade",
    resource
)
when {
    resource.instrument in [
        "US-TBILL-3M", "US-TBILL-6M", "US-TBILL-12M",
        "US-TNOTE-2Y", "US-TNOTE-5Y",
        "EUR-BUND-2Y", "GBP-GILT-3M",
        "USD-REPO-ON", "USD-REPO-1W", "USD-FED-FUNDS"
    ] &&
    context.market_regime in ["normal", "volatile"] &&
    resource.notional <= 50000000
};

// ─────────────────────────────────────────────────────
// PERMIT: Stressed regime requires human approval role
// ─────────────────────────────────────────────────────
permit (
    principal is ALIE::HumanApprover,
    action == Action::"ExecuteTrade",
    resource
)
when {
    context.market_regime == "stressed" &&
    principal.role in [
        "chief_risk_officer",
        "treasury_head",
        "system_admin"
    ] &&
    resource.instrument in [
        "US-TBILL-3M", "US-TBILL-6M", "US-TBILL-12M",
        "US-TNOTE-2Y", "US-TNOTE-5Y",
        "EUR-BUND-2Y", "GBP-GILT-3M",
        "USD-REPO-ON", "USD-REPO-1W", "USD-FED-FUNDS"
    ]
};

// ─────────────────────────────────────────────────────
// PERMIT: Read-only operations always allowed
// ─────────────────────────────────────────────────────
permit (
    principal,
    action in [
        Action::"ViewDecision",
        Action::"ViewExecution",
        Action::"ViewObjective",
        Action::"ViewAuditTrail",
        Action::"ViewTelemetry"
    ],
    resource
);
