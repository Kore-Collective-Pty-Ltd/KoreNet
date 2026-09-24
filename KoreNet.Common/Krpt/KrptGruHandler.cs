using System.Globalization;
using System.Text.Json;

namespace KoreNet.Common.Krpt;

public sealed record KrptGruAudit(
    string EventType, string CorrelationId, string? CausationId, string TriggerId,
    string OrganizationId, string UnitReference, string ReferenceShape, string SourceSystem,
    DateTimeOffset TimestampUtc, string Status);

public interface IKrptGruAuditSink
{
    Task PublishAsync(KrptGruAudit audit, CancellationToken ct);
}

/// <summary>
/// Shared behaviour for the GRU domain - reference-unit valuation, pegging, reserve validation
/// and arbitrage. Abstract so it declares no canonical identity; each trigger gets a concrete
/// handler below.
///
/// These RECORD that some system reported a valuation, peg or reserve event. The domain's own
/// rule is that pegging must derive from independently verified data, and KoreNet.Common is a
/// leaf project with no oracle, no rate source, no reserve custodian client and no ledger - so
/// no handler here may value, revalue, peg, unpeg, validate a reserve or execute an arbitrage.
/// A REVALUE or PEG.APPROVE handler records that something was reported and by whom; it never
/// revalues anything and never sets a peg.
///
/// The figure itself is deliberately never carried. Nothing in the envelope substantiates a
/// rate, so emitting one would manufacture the exact evidence the domain requires to be
/// independently verified: every accepted result carries valuationVerifiedByHandler=false and
/// no numeric value at all, and a reference that is itself a bare number is refused rather than
/// echoed as if it were an identifier.
/// </summary>
public abstract class KrptGruHandlerBase(
    KrptTriggerRegistry registry, IKrptGruAuditSink auditSink) : IKrptTriggerHandler
{
    public const string Domain = "GRU";

    private const string IdPrefix = "KRPT.GRU.";

    public abstract string TriggerId { get; }

    public async Task<KrptDispatchResult> HandleAsync(KrptEnvelope envelope, CancellationToken ct = default)
    {
        ArgumentNullException.ThrowIfNull(envelope);
        ct.ThrowIfCancellationRequested();
        var triggerId = TriggerId;

        if (!registry.TryGet(triggerId, out var spec) || spec.Domain != Domain)
            return KrptDispatchResult.Refuse(triggerId, string.Empty, KrptRefusalReason.UnknownTrigger,
                "NOT_A_GRU_TRIGGER");
        if (envelope.TriggerId != triggerId)
            return KrptDispatchResult.Refuse(triggerId, string.Empty, KrptRefusalReason.EvidenceMismatch,
                "TRIGGER_MISMATCH");
        if (!MatchesSpec(envelope, spec))
            return KrptDispatchResult.Refuse(triggerId, envelope.CorrelationId, KrptRefusalReason.EvidenceMismatch,
                "INVALID_METADATA");
        // The catalog declares APPROVAL_REQUIRED, PROPOSE, CONTROLLED_EXECUTION and EMERGENCY_STOP
        // across this domain. None of them is honoured here: no handler in this domain actuates,
        // so anything beyond recording a report is refused rather than partially performed.
        if (envelope.ExecutionMode != KrptExecutionMode.Validate)
            return KrptDispatchResult.Refuse(triggerId, envelope.CorrelationId,
                envelope.ExecutionMode == KrptExecutionMode.Observe
                    ? KrptRefusalReason.ObserveMode
                    : KrptRefusalReason.NotAuthorized,
                "UNSUPPORTED_MODE");

        var unitReference = envelope.EntityId;
        var status =
            string.IsNullOrEmpty(unitReference) ? "UNIT_REFERENCE_MISSING"
            // A bare number does not name a unit, it states a value. Echoing one would put an
            // unverified valuation figure into the record under the guise of an identifier.
            : LooksLikeBareValue(unitReference) ? "UNIT_REFERENCE_IS_A_BARE_VALUE"
            : string.IsNullOrEmpty(envelope.OrganizationId) ? "TENANT_MISSING"
            // An unsourced valuation claim is indistinguishable from one this process invented.
            : string.IsNullOrEmpty(envelope.SourceSystem) ? "SOURCE_SYSTEM_MISSING"
            : "GRU_VALUATION_REPORT_RECORDED";
        var accepted = status == "GRU_VALUATION_REPORT_RECORDED";
        var shape = KrptChainEvidence.DescribeShape(unitReference);

        await PublishAsync(envelope, accepted, status, unitReference, shape, ct);

        if (!accepted)
            return KrptDispatchResult.Refuse(triggerId, envelope.CorrelationId,
                KrptRefusalReason.EvidenceMismatch, status);

        var detail = JsonSerializer.Serialize(new
        {
            status,
            domain = Domain,
            unitReference,
            referenceShape = shape,
            // The only fact established here is who reported it, not that the report is true.
            reportedBy = envelope.SourceSystem,
            revaluedByHandler = false,
            pegSetByHandler = false,
            valuationVerifiedByHandler = false,
            reserveVerifiedByHandler = false,
            arbitrageExecutedByHandler = false,
            independentDataVerifiedByHandler = false,
            financialStateChanged = false,
            externalAuthorityVerified = false,
            onChainVerified = false,
        });
        KrptChainEvidence.AssertMakesNoAnchorClaim(detail, triggerId);
        return KrptDispatchResult.Ran(triggerId, envelope.CorrelationId) with { Detail = detail };
    }

    private async Task PublishAsync(KrptEnvelope envelope, bool accepted, string status,
        string? unitReference, string shape, CancellationToken ct)
    {
        var audit = new KrptGruAudit(
            EventName(accepted ? "completed" : "refused"), envelope.CorrelationId, envelope.CausationId,
            TriggerId, envelope.OrganizationId ?? string.Empty, unitReference ?? string.Empty, shape,
            envelope.SourceSystem ?? string.Empty, DateTimeOffset.UtcNow, status);
        KrptChainEvidence.AssertMakesNoAnchorClaim(JsonSerializer.Serialize(audit), TriggerId);

        using var deadline = CancellationTokenSource.CreateLinkedTokenSource(ct);
        deadline.CancelAfter(KrptAuditDelivery.Bound);
        try
        {
            await auditSink.PublishAsync(audit, deadline.Token).WaitAsync(deadline.Token);
            deadline.Token.ThrowIfCancellationRequested();
        }
        catch (OperationCanceledException) when (ct.IsCancellationRequested)
        {
            throw new OperationCanceledException("GRU valuation report cancelled.", ct);
        }
        catch (OperationCanceledException) when (KrptAuditDelivery.IsBoundExpiry(deadline.Token, ct))
        {
            throw KrptAuditDelivery.Timeout("GRU audit delivery");
        }
        catch (Exception)
        {
            throw new InvalidOperationException("GRU audit delivery unconfirmed.");
        }
    }

    /// <summary>`KRPT.GRU.PEG.APPROVE` -> `krpt.gru.peg.approve.completed`.</summary>
    private string EventName(string outcome) =>
        string.Concat("krpt.gru.", TriggerId.AsSpan(IdPrefix.Length), ".", outcome).ToLowerInvariant();

    /// <summary>True when the reference is only a number, e.g. a rate pasted into the subject field.</summary>
    internal static bool LooksLikeBareValue(string? value) =>
        !string.IsNullOrWhiteSpace(value) &&
        decimal.TryParse(value, NumberStyles.Float, CultureInfo.InvariantCulture, out _);

    private static bool MatchesSpec(KrptEnvelope envelope, KrptTriggerSpec spec) =>
        envelope.Domain == spec.Domain &&
        envelope.Kind == spec.Kind &&
        envelope.Risk == spec.Risk &&
        envelope.Authorization == spec.Authorization &&
        envelope.Boundary == spec.Boundary &&
        envelope.AuditClassification == spec.AuditClassification &&
        envelope.DataClassification == spec.DataClassification;
}
