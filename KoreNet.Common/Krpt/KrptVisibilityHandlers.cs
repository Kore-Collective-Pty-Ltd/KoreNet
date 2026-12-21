using System.Text.Json;

namespace KoreNet.Common.Krpt;

public sealed record KrptVisibilityAudit(
    string EventType, string CorrelationId, string? CausationId, string TriggerId,
    string OrganizationId, string SweepReference, DateTimeOffset TimestampUtc, string Status);

public interface IKrptVisibilityAuditSink
{
    Task PublishAsync(KrptVisibilityAudit audit, CancellationToken ct);
}

/// <summary>
/// Shared behaviour for the VISIBILITY (Omega Ultra) sweep observations.
///
/// These RECORD a sweep that ran elsewhere; they do not run one. The catalog declares the
/// domain OBSERVE at INTERNAL_TRUTH, and the final sweep in
/// Common.Fabric.Services.OmegaUltraVisibilityService asserts positions are SPENDABLE with the
/// full balance available. Letting a trigger invoke that would turn an observation into a
/// generator of spendability evidence, so no handler here calls it.
/// </summary>
public abstract class KrptVisibilityHandlerBase(
    KrptTriggerRegistry registry, IKrptVisibilityAuditSink auditSink) : IKrptTriggerHandler
{
    public const string Domain = "VISIBILITY";

    public abstract string TriggerId { get; }

    public async Task<KrptDispatchResult> HandleAsync(KrptEnvelope envelope, CancellationToken ct = default)
    {
        ArgumentNullException.ThrowIfNull(envelope);
        ct.ThrowIfCancellationRequested();
        var triggerId = TriggerId;

        if (!registry.TryGet(triggerId, out var spec) || spec.Domain != Domain)
            return KrptDispatchResult.Refuse(triggerId, string.Empty, KrptRefusalReason.UnknownTrigger,
                "NOT_A_VISIBILITY_TRIGGER");
        if (envelope.TriggerId != triggerId)
            return KrptDispatchResult.Refuse(triggerId, string.Empty, KrptRefusalReason.EvidenceMismatch,
                "TRIGGER_MISMATCH");
        if (!MatchesSpec(envelope, spec))
            return KrptDispatchResult.Refuse(triggerId, envelope.CorrelationId, KrptRefusalReason.EvidenceMismatch,
                "INVALID_METADATA");
        if (envelope.ExecutionMode != KrptExecutionMode.Validate)
            return KrptDispatchResult.Refuse(triggerId, envelope.CorrelationId,
                envelope.ExecutionMode == KrptExecutionMode.Observe
                    ? KrptRefusalReason.ObserveMode
                    : KrptRefusalReason.NotAuthorized,
                "UNSUPPORTED_MODE");

        var sweepReference = envelope.EntityId;
        var status =
            string.IsNullOrEmpty(sweepReference) ? "SWEEP_REFERENCE_MISSING"
            : string.IsNullOrEmpty(envelope.OrganizationId) ? "TENANT_MISSING"
            // The catalog pins this domain to INTERNAL_TRUTH; a sweep report is not counterparty
            // evidence, so a caller claiming external verification is refused rather than trusted.
            : envelope.Boundary != KrptBoundary.InternalTruth ? "BOUNDARY_WIDENED"
            : "VISIBILITY_OBSERVATION_RECORDED";
        var accepted = status == "VISIBILITY_OBSERVATION_RECORDED";

        await PublishAsync(envelope, accepted, status, sweepReference, ct);

        if (!accepted)
            return KrptDispatchResult.Refuse(triggerId, envelope.CorrelationId,
                KrptRefusalReason.EvidenceMismatch, status);

        return KrptDispatchResult.Ran(triggerId, envelope.CorrelationId) with
        {
            Detail = JsonSerializer.Serialize(new
            {
                status,
                domain = Domain,
                sweepReference,
                boundary = spec.Boundary.ToString(),
                sweepInvokedByHandler = false,
                positionsAssertedSpendable = false,
                externalAuthorityVerified = false,
            }),
        };
    }

    private async Task PublishAsync(KrptEnvelope envelope, bool accepted, string status,
        string? sweepReference, CancellationToken ct)
    {
        var audit = new KrptVisibilityAudit(
            EventName(accepted ? "completed" : "refused"), envelope.CorrelationId, envelope.CausationId,
            TriggerId, envelope.OrganizationId ?? string.Empty, sweepReference ?? string.Empty,
            DateTimeOffset.UtcNow, status);

        using var deadline = CancellationTokenSource.CreateLinkedTokenSource(ct);
        deadline.CancelAfter(KrptAuditDelivery.Bound);
        try
        {
            await auditSink.PublishAsync(audit, deadline.Token).WaitAsync(deadline.Token);
            deadline.Token.ThrowIfCancellationRequested();
        }
        catch (OperationCanceledException) when (ct.IsCancellationRequested)
        {
            throw new OperationCanceledException("Visibility observation cancelled.", ct);
        }
        catch (OperationCanceledException) when (KrptAuditDelivery.IsBoundExpiry(deadline.Token, ct))
        {
            throw KrptAuditDelivery.Timeout("Visibility audit delivery");
        }
        catch (Exception)
        {
            throw new InvalidOperationException("Visibility audit delivery unconfirmed.");
        }
    }

    /// <summary>`KRPT.VISIBILITY.SWEEP.RUN` -> `krpt.visibility.sweep.run.completed`.</summary>
    private string EventName(string outcome) =>
        string.Concat("krpt.visibility.", TriggerId.AsSpan("KRPT.VISIBILITY.".Length), ".", outcome)
            .ToLowerInvariant();

    private static bool MatchesSpec(KrptEnvelope envelope, KrptTriggerSpec spec) =>
        envelope.Domain == spec.Domain &&
        envelope.Kind == spec.Kind &&
        envelope.Risk == spec.Risk &&
        envelope.Authorization == spec.Authorization &&
        envelope.Boundary == spec.Boundary &&
        envelope.AuditClassification == spec.AuditClassification &&
        envelope.DataClassification == spec.DataClassification;
}

public sealed class KrptVisibilitySweepRunHandler(KrptTriggerRegistry registry, IKrptVisibilityAuditSink sink)
    : KrptVisibilityHandlerBase(registry, sink)
{
    public const string Id = "KRPT.VISIBILITY.SWEEP.RUN";
    public override string TriggerId => Id;
}

public sealed class KrptVisibilitySweepFinalHandler(KrptTriggerRegistry registry, IKrptVisibilityAuditSink sink)
    : KrptVisibilityHandlerBase(registry, sink)
{
    public const string Id = "KRPT.VISIBILITY.SWEEP.FINAL";
    public override string TriggerId => Id;
}

public sealed class KrptVisibilityReportGeneratedHandler(KrptTriggerRegistry registry, IKrptVisibilityAuditSink sink)
    : KrptVisibilityHandlerBase(registry, sink)
{
    public const string Id = "KRPT.VISIBILITY.REPORT.GENERATED";
    public override string TriggerId => Id;
}

// Catalog: registered at INTERNAL_TRUTH deliberately. The generated artifacts assert
// authority=SOVEREIGN and status=SYNCHRONIZED, none of which is externally verified; the
// boundary must not be widened without counterparty evidence (section 66/67).
public sealed class KrptVisibilitySovereign12MonthHandler(KrptTriggerRegistry registry, IKrptVisibilityAuditSink sink)
    : KrptVisibilityHandlerBase(registry, sink)
{
    public const string Id = "KRPT.VISIBILITY.SOVEREIGN.12MONTH";
    public override string TriggerId => Id;
}
