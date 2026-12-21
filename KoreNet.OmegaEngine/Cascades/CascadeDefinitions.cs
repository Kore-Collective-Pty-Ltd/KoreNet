namespace KoreNet.OmegaEngine.Cascades;

/// <summary>
/// Canonical stage definitions for the sixteen §13 cascade families and the
/// §14 trigger graph. The trigger graph is acyclic by construction — the
/// registry validates it on creation and refuses a cyclic set.
/// </summary>
public static class CascadeDefinitions
{
    private static CascadeStage S(string id, int order, params string[] deps) =>
        new(id, id, order, deps);

    private static CascadeStage Gated(string id, int order, params string[] deps) =>
        new(id, id, order, deps, RequiresApproval: true);

    public static IReadOnlyList<CascadeDefinition> All() =>
    [
        new(CascadeFamily.Evidence,
            [S("ingest_evidence", 0), S("authenticate_source", 1, "ingest_evidence"),
             S("correlate_records", 2, "authenticate_source"), S("commit_truth_object", 3, "correlate_records")],
            [CascadeFamily.Ledger, CascadeFamily.Compliance]),
        new(CascadeFamily.Ledger,
            [S("validate_entry", 0), S("post_journal", 1, "validate_entry"),
             S("verify_balance", 2, "post_journal"), S("commit_ledger_root", 3, "verify_balance")],
            [CascadeFamily.Reconciliation]),
        new(CascadeFamily.Reconciliation,
            [S("load_records", 0), S("match_records", 1, "load_records"),
             S("classify_exceptions", 2, "match_records"), S("resolve_exceptions", 3, "classify_exceptions")],
            [CascadeFamily.Settlement, CascadeFamily.Risk]),
        new(CascadeFamily.Settlement,
            [S("instruct", 0), S("verify_originating_debit", 1, "instruct"),
             S("confirm_system_finality", 2, "verify_originating_debit"),
             S("confirm_beneficiary_credit", 3, "confirm_system_finality"),
             S("confirm_availability", 4, "confirm_beneficiary_credit")],
            [CascadeFamily.Harmonic, CascadeFamily.Liquidity, CascadeFamily.Collateral]),
        new(CascadeFamily.Liquidity,
            [S("classify_holdings", 0), S("verify_custody", 1, "classify_holdings"),
             S("check_encumbrances", 2, "verify_custody"), S("compute_available", 3, "check_encumbrances")],
            [CascadeFamily.Treasury]),
        new(CascadeFamily.Treasury,
            [S("aggregate_positions", 0), S("evaluate_policy", 1, "aggregate_positions"),
             S("propose_movements", 2, "evaluate_policy")],
            []),
        new(CascadeFamily.Collateral,
            [S("value_collateral", 0), S("check_coverage", 1, "value_collateral"), S("apply_haircuts", 2, "check_coverage")],
            [CascadeFamily.Risk]),
        new(CascadeFamily.Compliance,
            [S("screen_parties", 0), S("check_jurisdiction", 1, "screen_parties"),
             S("evaluate_policy", 2, "check_jurisdiction"), S("record_decision", 3, "evaluate_policy")],
            [CascadeFamily.Governance]),
        new(CascadeFamily.Governance,
            [S("load_mandate", 0), S("verify_authority", 1, "load_mandate"),
             Gated("ratify_decision", 2, "verify_authority"), S("record_decision", 3, "ratify_decision")],
            [CascadeFamily.SovereignFederation]),
        new(CascadeFamily.SovereignFederation,
            [S("verify_mandates", 0), S("check_jurisdictional_policies", 1, "verify_mandates"),
             S("federate_records", 2, "check_jurisdictional_policies")],
            []),
        new(CascadeFamily.Identity,
            [S("resolve_koreid", 0), S("verify_credentials", 1, "resolve_koreid"), S("check_delegation", 2, "verify_credentials")],
            [CascadeFamily.Compliance]),
        new(CascadeFamily.Contract,
            [S("load_terms", 0), S("check_conditions", 1, "load_terms"),
             S("execute_obligations", 2, "check_conditions"), S("record_performance", 3, "execute_obligations")],
            [CascadeFamily.Settlement, CascadeFamily.Compliance]),
        new(CascadeFamily.Risk,
            [S("score_exposure", 0), S("check_limits", 1, "score_exposure"), S("emit_findings", 2, "check_limits")],
            [CascadeFamily.Recovery]),
        new(CascadeFamily.Recovery,
            [S("detect_fault", 0), S("isolate_fault", 1, "detect_fault"),
             S("restore_service", 2, "isolate_fault"), S("validate_recovery", 3, "restore_service")],
            []),
        new(CascadeFamily.Jubilee,
            // §29: DISCOVER → VERIFY → RECONCILE → ELIGIBILITY → APPROVE → EXECUTE → UPDATE → VERIFY → SEAL
            [S("discover", 0), S("verify", 1, "discover"), S("reconcile", 2, "verify"),
             S("eligibility", 3, "reconcile"), Gated("approve", 4, "eligibility"),
             S("execute", 5, "approve"), S("update_records", 6, "execute"),
             S("verify_result", 7, "update_records"), S("seal_result", 8, "verify_result")],
            [CascadeFamily.Harmonic, CascadeFamily.Governance]),
        new(CascadeFamily.Harmonic,
            [S("build_alignment_vector", 0), S("compose_seals", 1, "build_alignment_vector"), S("verify_seal", 2, "compose_seals")],
            []),
    ];
}

/// <summary>Family → definition lookup. Construction fails closed on a cyclic trigger graph.</summary>
public sealed class CascadeDefinitionRegistry
{
    private readonly IReadOnlyDictionary<CascadeFamily, CascadeDefinition> _defs;

    public CascadeDefinitionRegistry(IReadOnlyList<CascadeDefinition> definitions)
    {
        var cycles = CascadeEngine.FindCycles(definitions);
        if (cycles.Count > 0)
            throw new InvalidOperationException(
                $"cascade trigger graph contains cycles: {string.Join("; ", cycles)}");
        _defs = definitions.ToDictionary(d => d.Family);
    }

    public CascadeDefinition For(CascadeFamily family) =>
        _defs.TryGetValue(family, out var d)
            ? d
            : throw new KeyNotFoundException($"no cascade definition for {family}");

    public IReadOnlyCollection<CascadeDefinition> All => _defs.Values.ToList().ToList();
}
