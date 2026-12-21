namespace KoreNet.OmegaEngine.Capabilities;

/// <summary>
/// Ω20 OmegaFinal — verified completion and finality.
/// </summary>
/// <remarks>
/// Evaluates the finality requirements applicable to a workflow and returns a
/// verdict per finality dimension. The dimensions are deliberately independent:
/// a technical workflow can be complete while the financial transaction it
/// describes remains unsettled, and settlement-finality does not imply
/// beneficiary availability (directive §9, §26). A claim of finality that is
/// not backed by the required evidence is rejected with the missing evidence
/// enumerated — completion is never asserted, only verified.
/// </remarks>
public sealed class OmegaFinalService : IOmegaCapabilityService
{
    public OmegaCapabilityDescriptor Descriptor { get; } = new(
        "OMEGA-20", "OmegaFinal",
        "Verified completion and finality — per-dimension evidence evaluation",
        ["capability-registry", "payment-finality", "ledger-finality"], new Dictionary<string, string>
        {
            ["claims.v1"] = "finality-claim",
            ["finality-verdict.v1"] = "finality-verdict",
        });

    public enum DimensionState { Satisfied, Unsatisfied, NotApplicable }

    /// <summary>
    /// Workflow families and the evidence each finality dimension requires.
    /// Dimensions with no requirements for a family evaluate NotApplicable.
    /// </summary>
    private static readonly IReadOnlyDictionary<string, (string[] Workflow, string[] Settlement, string[] Availability)> RequirementsByFamily =
        new Dictionary<string, (string[], string[], string[])>(StringComparer.Ordinal)
        {
            ["technical_workflow"] = (["steps_completed", "outputs_verified"], [], []),
            ["reconciliation"] = (["steps_completed", "outputs_verified"],
                                  ["records_matched_or_exceptioned", "recon_audit_trail"], []),
            ["settlement"] = (["steps_completed", "outputs_verified"],
                              ["originating_debit_confirmed", "settlement_system_finality", "beneficiary_credit_confirmed"],
                              ["funds_availability_attested"]),
            ["deployment"] = (["steps_completed", "outputs_verified", "health_verified", "rollback_path_validated"], [], []),
            ["jubilee"] = (["steps_completed", "outputs_verified"],
                           ["legal_authority_verified", "creditor_approval_recorded", "ledger_update_applied"],
                           []),
        };

    public sealed record FinalityClaim(
        string WorkflowId,
        string WorkflowFamily,
        IReadOnlyList<string> PresentedEvidence,
        bool ClaimsSettlementFinality,
        bool ClaimsAvailability);

    public sealed record FinalityVerdict(
        string WorkflowId,
        DimensionState WorkflowComplete,
        DimensionState SettlementFinal,
        DimensionState AvailabilityConfirmed,
        bool ClaimSupported,
        IReadOnlyList<string> UnsupportedClaims,
        IReadOnlyList<string> MissingEvidence);

    public FinalityVerdict Verify(FinalityClaim claim)
    {
        var knownFamily = RequirementsByFamily.TryGetValue(claim.WorkflowFamily, out var req);
        var family = knownFamily
            ? req
            : (["steps_completed", "outputs_verified"], Array.Empty<string>(), Array.Empty<string>());

        var presented = claim.PresentedEvidence.ToHashSet(StringComparer.Ordinal);

        (DimensionState State, List<string> Missing) Check(string[] required) =>
            required.Length == 0
                ? (DimensionState.NotApplicable, [])
                : required.All(presented.Contains)
                    ? (DimensionState.Satisfied, [])
                    : (DimensionState.Unsatisfied, required.Where(e => !presented.Contains(e)).ToList());

        var workflow = Check(family.Workflow);
        if (!knownFamily)
        {
            workflow = (DimensionState.Unsatisfied, ["workflow-family-requirements-unknown"]);
        }
        var settlement = Check(family.Settlement);
        var availability = Check(family.Availability);

        var unsupported = new List<string>();
        if (claim.ClaimsSettlementFinality && settlement.State != DimensionState.Satisfied)
            unsupported.Add("settlement_finality");
        if (claim.ClaimsAvailability && availability.State != DimensionState.Satisfied)
            unsupported.Add("availability");

        var missing = workflow.Missing.Concat(settlement.Missing).Concat(availability.Missing).ToList();

        return new FinalityVerdict(
            claim.WorkflowId,
            workflow.State, settlement.State, availability.State,
            unsupported.Count == 0 && workflow.State == DimensionState.Satisfied,
            unsupported, missing);
    }

    public Task<OmegaCapabilityProbe> ProbeAsync(CancellationToken ct = default)
    {
        var full = Verify(new FinalityClaim(
            "w-settle-ok", "settlement",
            ["steps_completed", "outputs_verified",
             "originating_debit_confirmed", "settlement_system_finality",
             "beneficiary_credit_confirmed", "funds_availability_attested"],
            ClaimsSettlementFinality: true, ClaimsAvailability: true));

        var premature = Verify(new FinalityClaim(
            "w-settle-premature", "settlement",
            ["steps_completed", "outputs_verified", "originating_debit_confirmed"],
            ClaimsSettlementFinality: true, ClaimsAvailability: false));

        var technical = Verify(new FinalityClaim(
            "w-tech", "technical_workflow",
            ["steps_completed", "outputs_verified"],
            ClaimsSettlementFinality: false, ClaimsAvailability: false));

        var operational = full.ClaimSupported
                          && full.SettlementFinal == DimensionState.Satisfied
                          && full.AvailabilityConfirmed == DimensionState.Satisfied
                          && !premature.ClaimSupported
                          && premature.UnsupportedClaims.Contains("settlement_finality")
                          && premature.MissingEvidence.Contains("settlement_system_finality")
                          && premature.MissingEvidence.Contains("beneficiary_credit_confirmed")
                          && technical.ClaimSupported
                          && technical.SettlementFinal == DimensionState.NotApplicable;

        var findings = operational
            ? (IReadOnlyList<string>)[]
            : new List<string> { "self-verification failed: finality dimensions did not evaluate as specified" };

        return Task.FromResult(new OmegaCapabilityProbe(
            Descriptor.CapabilityId, operational,
            new Dictionary<string, string>
            {
                ["probe_claims"] = "3",
                ["premature_rejected"] = (!premature.ClaimSupported).ToString(),
            },
            findings,
            OmegaProbeDigest.Of(
                [$"{full.WorkflowId}:{full.SettlementFinal}",
                 $"{premature.WorkflowId}:{premature.ClaimSupported}",
                 $"{technical.WorkflowId}:{technical.SettlementFinal}"])));
    }
}
