using System.Text.Json;
using KoreNet.Common.Krpt;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Logging.Abstractions;

namespace KoreReconcile.Core.Validation;

/// <summary>
/// The five observational UETR lifecycle triggers. Each records that a caller supplied an
/// observation about a UETR's lifecycle; none asserts the UETR is real, that money moved, or
/// that settlement occurred. That distinction is the domain invariant - "Never fabricate a
/// UETR" - and it is load-bearing: settlement_transactions already carries rows whose uetr
/// column cannot be a UUID at all, so a lifecycle record must never be readable as proof the
/// identifier it names exists.
///
/// KRPT.UETR.CREATED and KRPT.UETR.SETTLEMENT_EVIDENCE are deliberately absent. CREATED would
/// assert a UETR came into existence, and SETTLEMENT_EVIDENCE is the only trigger in the domain
/// declaring EXTERNAL_VERIFIED_FACT. Neither declares an event source or required evidence, so
/// implementing them would mean inventing the contract that decides when the assertion is true.
/// </summary>
public abstract class KrptUetrLifecycleHandlerBase(
    KrptUetrObservation evidence,
    IKrptUetrAuditSink auditSink,
    ILogger<KrptUetrMatchedHandler> logger) : IKrptTriggerHandler
{
    public abstract string TriggerId { get; }

    protected abstract KrptKind DeclaredKind { get; }

    protected abstract KrptRisk DeclaredRisk { get; }

    /// <summary>
    /// The envelope mode this trigger is reachable under, which is NOT always the mode its
    /// catalog entry declares. KrptDispatcher refuses any envelope carrying Observe before a
    /// handler is reached, so KRPT.UETR.RECEIVED - declared OBSERVE - would be unreachable if it
    /// required its own declared mode. It is reachable under a caller-selected Validate, which is
    /// what KrptObserveOnlyContractTests asserts for OBSERVE-declared events and alerts.
    /// </summary>
    protected abstract KrptExecutionMode ReachableMode { get; }

    /// <summary>Status recorded when the supplied observation supports the assertion.</summary>
    protected abstract string SupportedStatus { get; }

    public async Task<KrptDispatchResult> HandleAsync(KrptEnvelope envelope, CancellationToken ct = default)
    {
        ArgumentNullException.ThrowIfNull(envelope);
        ct.ThrowIfCancellationRequested();
        var triggerId = TriggerId;
        try
        {
            if (envelope.TriggerId != triggerId || envelope.Domain != "UETR" ||
                envelope.Kind != DeclaredKind || envelope.Risk != DeclaredRisk ||
                envelope.Authorization != KrptAuthorization.Service ||
                envelope.Boundary != KrptBoundary.InternalTruth || envelope.Version != "1.0.0" ||
                envelope.AuditClassification != "FINANCIAL" || envelope.DataClassification != "RESTRICTED" ||
                !Token(envelope.CorrelationId) || !Token(envelope.KrptId) ||
                !Token(envelope.CausationId) || !Token(envelope.IdempotencyKey))
                return await RefuseAsync(envelope, triggerId, "INVALID_ENVELOPE",
                    KrptRefusalReason.EvidenceMismatch, ct);

            if (envelope.ExecutionMode != ReachableMode)
                return await RefuseAsync(envelope, triggerId, "UNSUPPORTED_MODE",
                    envelope.ExecutionMode == KrptExecutionMode.Observe
                        ? KrptRefusalReason.ObserveMode
                        : KrptRefusalReason.NotAuthorized, ct);

            if (!BoundEvidence(envelope))
                return await RefuseAsync(envelope, triggerId, "INVALID_EVIDENCE",
                    KrptRefusalReason.EvidenceMismatch, ct);

            await EmitAsync(envelope, "krpt.uetr.started", "VALIDATING_SUPPLIED_EVIDENCE", ct);
            ct.ThrowIfCancellationRequested();

            var validation = new UetrValidator(NullLogger<UetrValidator>.Instance).Validate(evidence.Value);
            var supported = validation.IsValid;
            await EmitAsync(envelope, supported ? "krpt.uetr.completed" : "krpt.uetr.refused",
                supported ? SupportedStatus : "ASSERTION_NOT_SUPPORTED", ct);
            ct.ThrowIfCancellationRequested();

            var detail = JsonSerializer.Serialize(new
            {
                scope = "supplied-uetr-lifecycle-observation",
                observation = SupportedStatus,
                assertionSupported = supported,
                errorCode = validation.ErrorCode.ToString(),
                provenance = "caller-supplied-unverified",
                settlementVerified = false,
                financialStateChanged = false,
                identifierExistenceVerified = false,
                normalization = "Trim surrounding whitespace; original value unchanged.",
            });
            return supported
                ? KrptDispatchResult.Ran(triggerId, envelope.CorrelationId) with { Detail = detail }
                : KrptDispatchResult.Refuse(triggerId, envelope.CorrelationId,
                    KrptRefusalReason.EvidenceMismatch, detail);
        }
        catch (OperationCanceledException) when (ct.IsCancellationRequested)
        {
            using var timeout = new CancellationTokenSource(TimeSpan.FromSeconds(5));
            try
            {
                await EmitAsync(envelope, "krpt.uetr.failed", "CANCELLED", timeout.Token);
            }
            catch (Exception)
            {
                throw new OperationCanceledException(
                    "UETR lifecycle observation cancelled; terminal audit delivery failed.", ct);
            }
            throw new OperationCanceledException("UETR lifecycle observation cancelled.", ct);
        }
    }

    private bool BoundEvidence(KrptEnvelope envelope) =>
        evidence is not null && Token(evidence.OrganizationId) && Token(evidence.EntityId) &&
        Token(evidence.SourceSystem) && Token(evidence.EvidenceReference) &&
        evidence.Value is { Length: > 0 and <= 128 } &&
        evidence.OrganizationId == envelope.OrganizationId &&
        evidence.EntityId == envelope.EntityId &&
        evidence.SourceSystem == envelope.SourceSystem &&
        envelope.SourceEventId == envelope.CausationId &&
        envelope.EvidenceReferences is { Count: 1 } &&
        envelope.EvidenceReferences[0] == evidence.EvidenceReference &&
        evidence.ObservedAtUtc != default && evidence.ObservedAtUtc.Offset == TimeSpan.Zero &&
        envelope.CreatedAt != default && envelope.CreatedAt.Offset == TimeSpan.Zero &&
        evidence.ObservedAtUtc <= envelope.CreatedAt && envelope.CreatedAt <= DateTimeOffset.UtcNow;

    private static bool Token(string? value) => !string.IsNullOrWhiteSpace(value) && value.Length <= 128;

    private async Task<KrptDispatchResult> RefuseAsync(KrptEnvelope envelope, string triggerId,
        string status, KrptRefusalReason reason, CancellationToken ct)
    {
        await EmitAsync(envelope, "krpt.uetr.refused", status, ct);
        return KrptDispatchResult.Refuse(triggerId, envelope.CorrelationId, reason, status);
    }

    private Task EmitAsync(KrptEnvelope envelope, string eventType, string status, CancellationToken ct) =>
        KrptUetrMatchedHandler.EmitAuditAsync(envelope, eventType, status, auditSink, logger, ct);
}

public sealed class KrptUetrReceivedHandler(
    KrptUetrObservation evidence, IKrptUetrAuditSink auditSink, ILogger<KrptUetrMatchedHandler> logger)
    : KrptUetrLifecycleHandlerBase(evidence, auditSink, logger)
{
    public const string Id = "KRPT.UETR.RECEIVED";

    public override string TriggerId => Id;

    protected override KrptKind DeclaredKind => KrptKind.Event;

    protected override KrptRisk DeclaredRisk => KrptRisk.High;

    // Declared OBSERVE, reachable only under Validate - see ReachableMode on the base.
    protected override KrptExecutionMode ReachableMode => KrptExecutionMode.Validate;

    protected override string SupportedStatus => "UETR_OBSERVED_IN_SOURCE";
}

public sealed class KrptUetrStatusUpdatedHandler(
    KrptUetrObservation evidence, IKrptUetrAuditSink auditSink, ILogger<KrptUetrMatchedHandler> logger)
    : KrptUetrLifecycleHandlerBase(evidence, auditSink, logger)
{
    public const string Id = "KRPT.UETR.STATUS_UPDATED";

    public override string TriggerId => Id;

    protected override KrptKind DeclaredKind => KrptKind.Event;

    protected override KrptRisk DeclaredRisk => KrptRisk.High;

    protected override KrptExecutionMode ReachableMode => KrptExecutionMode.Validate;

    protected override string SupportedStatus => "UETR_STATUS_CHANGE_OBSERVED";
}

public sealed class KrptUetrExpiredHandler(
    KrptUetrObservation evidence, IKrptUetrAuditSink auditSink, ILogger<KrptUetrMatchedHandler> logger)
    : KrptUetrLifecycleHandlerBase(evidence, auditSink, logger)
{
    public const string Id = "KRPT.UETR.EXPIRED";

    public override string TriggerId => Id;

    protected override KrptKind DeclaredKind => KrptKind.Alert;

    protected override KrptRisk DeclaredRisk => KrptRisk.High;

    protected override KrptExecutionMode ReachableMode => KrptExecutionMode.Validate;

    protected override string SupportedStatus => "UETR_EXPIRY_OBSERVED";
}

public sealed class KrptUetrDisputedHandler(
    KrptUetrObservation evidence, IKrptUetrAuditSink auditSink, ILogger<KrptUetrMatchedHandler> logger)
    : KrptUetrLifecycleHandlerBase(evidence, auditSink, logger)
{
    public const string Id = "KRPT.UETR.DISPUTED";

    public override string TriggerId => Id;

    protected override KrptKind DeclaredKind => KrptKind.Escalation;

    protected override KrptRisk DeclaredRisk => KrptRisk.Critical;

    protected override KrptExecutionMode ReachableMode => KrptExecutionMode.Validate;

    protected override string SupportedStatus => "UETR_DISPUTE_OBSERVED";
}

public sealed class KrptUetrReconciliationHandler(
    KrptUetrObservation evidence, IKrptUetrAuditSink auditSink, ILogger<KrptUetrMatchedHandler> logger)
    : KrptUetrLifecycleHandlerBase(evidence, auditSink, logger)
{
    public const string Id = "KRPT.UETR.RECONCILIATION";

    public override string TriggerId => Id;

    protected override KrptKind DeclaredKind => KrptKind.Reconciliation;

    protected override KrptRisk DeclaredRisk => KrptRisk.High;

    protected override KrptExecutionMode ReachableMode => KrptExecutionMode.Reconcile;

    protected override string SupportedStatus => "UETR_RECONCILIATION_OBSERVED";
}

/// <summary>
/// The one place that knows which mode each lifecycle trigger is reachable under. Callers and
/// tests both resolve through here so they cannot drift - dispatching RECEIVED under its declared
/// OBSERVE would be refused before the handler, and RECONCILIATION only moves under Reconcile.
/// </summary>
public static class KrptUetrLifecycle
{
    public static IReadOnlyList<string> TriggerIds { get; } =
    [
        KrptUetrReceivedHandler.Id, KrptUetrStatusUpdatedHandler.Id, KrptUetrExpiredHandler.Id,
        KrptUetrDisputedHandler.Id, KrptUetrReconciliationHandler.Id,
    ];

    public static KrptExecutionMode ReachableModeFor(string triggerId) =>
        triggerId == KrptUetrReconciliationHandler.Id
            ? KrptExecutionMode.Reconcile
            : KrptExecutionMode.Validate;

    public static IKrptTriggerHandler Create(
        string triggerId, KrptUetrObservation evidence, IKrptUetrAuditSink auditSink,
        ILogger<KrptUetrMatchedHandler> logger) => triggerId switch
        {
            KrptUetrReceivedHandler.Id => new KrptUetrReceivedHandler(evidence, auditSink, logger),
            KrptUetrStatusUpdatedHandler.Id => new KrptUetrStatusUpdatedHandler(evidence, auditSink, logger),
            KrptUetrExpiredHandler.Id => new KrptUetrExpiredHandler(evidence, auditSink, logger),
            KrptUetrDisputedHandler.Id => new KrptUetrDisputedHandler(evidence, auditSink, logger),
            KrptUetrReconciliationHandler.Id => new KrptUetrReconciliationHandler(evidence, auditSink, logger),
            _ => throw new ArgumentOutOfRangeException(
                nameof(triggerId), triggerId, "Not a UETR lifecycle trigger."),
        };
}
