using System.Text.Json;

namespace KoreNet.Common.Krpt;

public sealed record KrptSettlementAudit(
    string EventType, string CorrelationId, string? CausationId, string TriggerId,
    string OrganizationId, string SettlementReference, string ReferenceShape, string SourceSystem,
    DateTimeOffset TimestampUtc, string Status);

public interface IKrptSettlementAuditSink
{
    Task PublishAsync(KrptSettlementAudit audit, CancellationToken ct);
}

/// <summary>
/// Guards SETTLEMENT records against presenting a reported transition as settlement evidence.
///
/// NostroReconSettlementOrchestrator.GenerateTransactionHash() returned a local HMACSHA256
/// digest as "0x" + hex and stored it in a field called `tx_hash`, which is indistinguishable
/// from a real chain anchor at a glance. That is why settlement anchoring was believed to work
/// for a long time while no settlement hash had ever reached the chain.
///
/// A KRPT handler has no bank connector, no ledger and no chain client - KoreNet.Common is a
/// leaf project with no RPC - so it can establish neither that value settled nor how much. The
/// rule enforced here is therefore naming and non-assertion: no payload may name a field that
/// claims settlement, finality or proof, and no payload may carry a number at all.
/// </summary>
public static class KrptSettlementEvidence
{
    /// <summary>
    /// Field names that assert settlement, finality, proof or a quantity of value. A handler
    /// that has verified none of those may not use the vocabulary. Whole-name matches only, so
    /// `settledByHandler=false` is unaffected by the ban on `settled`.
    /// </summary>
    private static readonly HashSet<string> SettlementClaimingNames =
        new(StringComparer.OrdinalIgnoreCase)
        {
            "settled", "settlement", "finality", "finalized", "irrevocable", "cleared",
            "settlementhash", "settlement_hash", "settlementproof", "settlement_proof",
            "proofofpayment", "proof_of_payment", "bankconfirmation", "bank_confirmation",
            "confirmationreference", "confirmation_reference", "reconciled",
            "amount", "settledamount", "settled_amount", "settlementamount", "settlement_amount",
            "creditedamount", "credited_amount", "debitedamount", "debited_amount",
            "confirmedamount", "confirmed_amount", "balance", "availablebalance",
            "available_balance", "value", "notional", "quantity",
        };

    /// <summary>
    /// Fail-closed: throws when a payload names a settlement-claiming field or carries any JSON
    /// number. Either would present the caller's assertion as a settlement fact in KoreNet's own
    /// voice, which is exactly how a local digest became a believed on-chain settlement anchor.
    /// </summary>
    public static void AssertMakesNoSettlementClaim(string? payload, string triggerId)
    {
        if (string.IsNullOrEmpty(payload))
        {
            return;
        }

        using var document = JsonDocument.Parse(payload);
        Assert(document.RootElement, triggerId);
    }

    /// <summary>
    /// Structural, not textual: property names are read from the parsed document so the domain
    /// id "SETTLEMENT" appearing as a value is not mistaken for a field claiming settlement, and
    /// a figure is rejected because it parses as a JSON number rather than because it matches a
    /// pattern - no formatting choice can smuggle one past.
    /// </summary>
    private static void Assert(JsonElement element, string triggerId)
    {
        switch (element.ValueKind)
        {
            case JsonValueKind.Number:
                throw new InvalidOperationException(
                    $"Refusing to emit a settlement record for '{triggerId}': the payload carries " +
                    $"the numeric value {element.GetRawText()}. Nothing in the envelope " +
                    "substantiates a settled, credited or outstanding figure, so no amount may be " +
                    "republished as KoreNet's own.");
            case JsonValueKind.Object:
                foreach (var property in element.EnumerateObject())
                {
                    if (SettlementClaimingNames.Contains(property.Name))
                    {
                        throw new InvalidOperationException(
                            $"Refusing to emit a settlement record for '{triggerId}': the payload " +
                            $"names '{property.Name}', which asserts a settlement, finality or " +
                            "value fact this handler has not verified. Publish " +
                            "'settlementReference' with settledByHandler=false instead.");
                    }

                    Assert(property.Value, triggerId);
                }

                break;
            case JsonValueKind.Array:
                foreach (var item in element.EnumerateArray())
                {
                    Assert(item, triggerId);
                }

                break;
        }
    }
}

/// <summary>
/// Shared behaviour for the SETTLEMENT domain. Abstract so it declares no canonical identity;
/// each trigger gets a concrete handler in KrptSettlementTriggerHandlers.cs.
///
/// These RECORD that some system reported a settlement state transition. Nothing here settles,
/// reconciles, confirms finality or resolves a dispute: a SETTLED handler records that a
/// settlement was <em>reported</em>, a RECONCILED handler reconciles nothing, and a REVERSED
/// handler reverses nothing. The domain's own invariant is that no override may manufacture
/// settlement evidence and that absent evidence the state remains NOT_VISIBLE - this process
/// holds no such evidence, so every accepted result carries settledByHandler=false,
/// finalityVerifiedByHandler=false, onChainVerified=false, bankConfirmationVerified=false,
/// financialStateChanged=false and externalAuthorityVerified=false, and
/// <see cref="KrptSettlementEvidence.AssertMakesNoSettlementClaim"/> refuses any payload that
/// names a settlement field or carries a figure.
/// </summary>
public abstract class KrptSettlementHandlerBase(
    KrptTriggerRegistry registry, IKrptSettlementAuditSink auditSink) : IKrptTriggerHandler
{
    public const string Domain = "SETTLEMENT";

    private const string IdPrefix = "KRPT.SETTLEMENT.";

    public abstract string TriggerId { get; }

    public async Task<KrptDispatchResult> HandleAsync(KrptEnvelope envelope, CancellationToken ct = default)
    {
        ArgumentNullException.ThrowIfNull(envelope);
        ct.ThrowIfCancellationRequested();
        var triggerId = TriggerId;

        if (!registry.TryGet(triggerId, out var spec) || spec.Domain != Domain)
            return KrptDispatchResult.Refuse(triggerId, string.Empty, KrptRefusalReason.UnknownTrigger,
                "NOT_A_SETTLEMENT_TRIGGER");
        if (envelope.TriggerId != triggerId)
            return KrptDispatchResult.Refuse(triggerId, string.Empty, KrptRefusalReason.EvidenceMismatch,
                "TRIGGER_MISMATCH");
        if (!MatchesSpec(envelope, spec))
            return KrptDispatchResult.Refuse(triggerId, envelope.CorrelationId, KrptRefusalReason.EvidenceMismatch,
                "INVALID_METADATA");
        // The catalog declares OBSERVE for NOT_VISIBLE and VISIBLE and RECONCILE for RECONCILED.
        // No KRPT handler in this repository actuates, so the trigger's own declared mode is
        // refused too: accepting RECONCILE would let a caller believe a reconciliation had run.
        if (envelope.ExecutionMode != KrptExecutionMode.Validate)
            return KrptDispatchResult.Refuse(triggerId, envelope.CorrelationId,
                envelope.ExecutionMode == KrptExecutionMode.Observe
                    ? KrptRefusalReason.ObserveMode
                    : KrptRefusalReason.NotAuthorized,
                "UNSUPPORTED_MODE");

        var settlementReference = envelope.EntityId;
        var status =
            string.IsNullOrEmpty(settlementReference) ? "SETTLEMENT_REFERENCE_MISSING"
            : string.IsNullOrEmpty(envelope.OrganizationId) ? "TENANT_MISSING"
            // An unsourced settlement claim is indistinguishable from one this process invented,
            // which is the shape that made a locally computed digest look like a chain anchor.
            : string.IsNullOrEmpty(envelope.SourceSystem) ? "SOURCE_SYSTEM_MISSING"
            : "SETTLEMENT_TRANSITION_RECORDED";
        var accepted = status == "SETTLEMENT_TRANSITION_RECORDED";
        var shape = KrptChainEvidence.DescribeShape(settlementReference);

        await PublishAsync(envelope, accepted, status, settlementReference, shape, ct);

        if (!accepted)
            return KrptDispatchResult.Refuse(triggerId, envelope.CorrelationId,
                KrptRefusalReason.EvidenceMismatch, status);

        var detail = JsonSerializer.Serialize(new
        {
            status,
            domain = Domain,
            settlementReference,
            referenceShape = shape,
            // The only fact established here is who said it, not that what they said is true.
            reportedBy = envelope.SourceSystem,
            settledByHandler = false,
            finalityVerifiedByHandler = false,
            onChainVerified = false,
            bankConfirmationVerified = false,
            financialStateChanged = false,
            externalAuthorityVerified = false,
            reconciledByHandler = false,
            disputeAdjudicatedByHandler = false,
            reversedByHandler = false,
        });
        KrptSettlementEvidence.AssertMakesNoSettlementClaim(detail, triggerId);
        KrptChainEvidence.AssertMakesNoAnchorClaim(detail, triggerId);
        return KrptDispatchResult.Ran(triggerId, envelope.CorrelationId) with { Detail = detail };
    }

    private async Task PublishAsync(KrptEnvelope envelope, bool accepted, string status,
        string? settlementReference, string shape, CancellationToken ct)
    {
        var audit = new KrptSettlementAudit(
            EventName(accepted ? "completed" : "refused"), envelope.CorrelationId, envelope.CausationId,
            TriggerId, envelope.OrganizationId ?? string.Empty, settlementReference ?? string.Empty, shape,
            envelope.SourceSystem ?? string.Empty, DateTimeOffset.UtcNow, status);
        var serialized = JsonSerializer.Serialize(audit);
        KrptSettlementEvidence.AssertMakesNoSettlementClaim(serialized, TriggerId);
        KrptChainEvidence.AssertMakesNoAnchorClaim(serialized, TriggerId);

        using var deadline = CancellationTokenSource.CreateLinkedTokenSource(ct);
        deadline.CancelAfter(KrptAuditDelivery.Bound);
        try
        {
            await auditSink.PublishAsync(audit, deadline.Token).WaitAsync(deadline.Token);
            deadline.Token.ThrowIfCancellationRequested();
        }
        catch (OperationCanceledException) when (ct.IsCancellationRequested)
        {
            throw new OperationCanceledException("Settlement record cancelled.", ct);
        }
        catch (OperationCanceledException) when (KrptAuditDelivery.IsBoundExpiry(deadline.Token, ct))
        {
            throw KrptAuditDelivery.Timeout("Settlement audit delivery");
        }
        catch (Exception)
        {
            throw new InvalidOperationException("Settlement audit delivery unconfirmed.");
        }
    }

    /// <summary>`KRPT.SETTLEMENT.SETTLED` -> `krpt.settlement.settled.completed`.</summary>
    private string EventName(string outcome) =>
        string.Concat("krpt.settlement.", TriggerId.AsSpan(IdPrefix.Length), ".", outcome).ToLowerInvariant();

    private static bool MatchesSpec(KrptEnvelope envelope, KrptTriggerSpec spec) =>
        envelope.Domain == spec.Domain &&
        envelope.Kind == spec.Kind &&
        envelope.Risk == spec.Risk &&
        envelope.Authorization == spec.Authorization &&
        envelope.Boundary == spec.Boundary &&
        envelope.AuditClassification == spec.AuditClassification &&
        envelope.DataClassification == spec.DataClassification;
}
