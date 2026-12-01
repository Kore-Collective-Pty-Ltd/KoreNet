using System.Security.Cryptography;
using System.Text;
using Common.Fabric.SettlementTruth;
using LIFE.Orchestrator.Models;

namespace LIFE.Orchestrator.Services;

/// <summary>
/// TRUTH-ADOPT settlement-truth guard for the L.I.F.E lane invoker —
/// <see cref="LaneStepInvoker.InvokeAsync"/> fans each lane step out to a
/// downstream module endpoint, including money-moving steps
/// (SATOSHI.Settle, KoreLedger.Post, UBI.Disburse). TRUTH-ADOPTION requires
/// an OutcomeDecisionLog entry per lane step: every invocation is recorded
/// as a durable internal-outcome decision, and a conflicting or absent
/// authority fails closed — the step is BLOCKED before any downstream call.
///
/// Process-wide in-memory implementation of the
/// Common.Fabric/SettlementTruth decision-ledger contract; production
/// deployments must back it with a durable store — the fail-closed
/// semantics are identical.
///
/// Not wired (documented, not vacuous): the invoker is an HTTP fan-out
/// boundary, not the settlement authority — dedupe and evidence are
/// enforced at the downstream money paths themselves.
/// </summary>
internal static class LifeTruthGuards
{
    public static readonly InMemoryInternalOutcomeDecisionLedger DecisionLedger = new();

    /// <summary>Stable fingerprint of the lane-step invocation.</summary>
    public static string StepInstructionHash(string step, LifeRequest request)
    {
        var canonical = string.Join("|",
            step ?? string.Empty,
            request.Lane ?? string.Empty,
            request.OriginCode ?? string.Empty,
            request.TargetCode ?? string.Empty,
            request.RiskBand ?? string.Empty,
            request.Payload ?? string.Empty);
        return Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(canonical))).ToLowerInvariant();
    }

    /// <summary>
    /// Record the lane-step invocation as a durable outcome decision and
    /// return the advancement verdict. Callers MUST fail closed (BLOCKED)
    /// when <c>!Allowed</c>.
    /// </summary>
    public static async Task<AdvancementVerdict> RecordStepDecisionAsync(
        string step, LifeRequest request, string instructionHash, CancellationToken ct)
    {
        var correlationKey = !string.IsNullOrWhiteSpace(request.CorrelationId)
            ? request.CorrelationId
            : (!string.IsNullOrWhiteSpace(request.RequestId) ? request.RequestId : step);
        var scope = $"Life.Lane.{step}";
        var action = $"INVOKE_{step.Replace('.', '_').ToUpperInvariant()}";

        await DecisionLedger.DecideAsync(new InternalOutcomeDecisionRequest(
            PaymentId: correlationKey,
            Scope: scope,
            ProposedOutcome: ProposedInternalOutcome.InternallyFinalised,
            CandidateAuthorities: new[] { "LIFE-ORCHESTRATOR" },
            RuleId: PaymentTruthControls.RuleId,
            RuleVersion: PaymentTruthControls.RuleVersion,
            EvidenceRef: instructionHash,
            Decider: "LANE-STEP-INVOKER",
            NextAuthorisedAction: action), ct);

        return await DecisionLedger.AuthorizeAdvancementAsync(correlationKey, scope, action, ct);
    }
}
