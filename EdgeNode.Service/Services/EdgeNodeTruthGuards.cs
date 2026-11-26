using System.Security.Cryptography;
using System.Text;
using Common.Fabric.SettlementTruth;
using KoreNet.EdgeNode.Models;

namespace KoreNet.EdgeNode.Services;

/// <summary>
/// TRUTH-ADOPT settlement-truth guard for EdgeNode routing decisions.
/// Every corridor/rail routing resolution is recorded as a durable
/// internal-outcome decision in the outcome-decision ledger — the
/// "OutcomeDecisionLog" required by TRUTH-ADOPTION. A repeated resolution
/// of the same transaction that produces a DIFFERENT route is conflicting
/// authority and fails closed: the returned decision is marked
/// non-compliant so neither the routing API nor the transaction relay can
/// act on it.
///
/// Process-wide in-memory implementation of the
/// Common.Fabric/SettlementTruth decision-ledger contract; production
/// deployments must back it with a durable store — the fail-closed
/// semantics are identical.
///
/// Not wired (documented, not vacuous): this is a routing/read-path
/// control, not a money-submission boundary — no dedupe or evidence
/// register is applied because no payment is submitted here.
/// </summary>
internal static class EdgeNodeTruthGuards
{
    public const string RoutingScope = "EdgeNode.Routing.Resolve";
    public const string RoutingAction = "RELAY_VIA_SELECTED_RAIL";

    public static readonly InMemoryInternalOutcomeDecisionLedger DecisionLedger = new();

    /// <summary>Stable fingerprint of the resolved routing outcome.</summary>
    public static string InstructionHash(RoutingDecision decision)
    {
        var canonical = string.Join("|",
            decision.TransactionId ?? string.Empty,
            decision.SelectedCorridor ?? string.Empty,
            decision.SelectedRail ?? string.Empty,
            decision.EntryNode ?? string.Empty,
            decision.ExitNode ?? string.Empty,
            decision.SourceJurisdiction ?? string.Empty,
            decision.DestinationJurisdiction ?? string.Empty,
            string.Join(",", decision.IntermediaryNodes ?? []),
            decision.JurisdictionCompliant ? "1" : "0",
            decision.SettlementCurrency ?? string.Empty);
        return Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(canonical))).ToLowerInvariant();
    }

    /// <summary>
    /// Record the routing resolution as a durable outcome decision and
    /// return the advancement verdict. An identical re-resolution replays
    /// cleanly; a conflicting route for the same transaction fails closed.
    /// </summary>
    public static async Task<AdvancementVerdict> RecordRoutingDecisionAsync(
        RoutingDecision decision, CancellationToken ct = default)
    {
        var evidenceRef = InstructionHash(decision);

        await DecisionLedger.DecideAsync(new InternalOutcomeDecisionRequest(
            PaymentId: decision.TransactionId,
            Scope: RoutingScope,
            ProposedOutcome: ProposedInternalOutcome.InternallyFinalised,
            CandidateAuthorities: new[] { "EDGE-NODE-ROUTER" },
            RuleId: PaymentTruthControls.RuleId,
            RuleVersion: PaymentTruthControls.RuleVersion,
            EvidenceRef: evidenceRef,
            Decider: "JURISDICTION-ROUTER",
            NextAuthorisedAction: RoutingAction), ct);

        return await DecisionLedger.AuthorizeAdvancementAsync(
            decision.TransactionId, RoutingScope, RoutingAction, ct);
    }
}
