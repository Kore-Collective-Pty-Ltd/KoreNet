using System.Text.Json;

namespace KoreNet.Common.Krpt;

public sealed record KrptDisasterRecoveryAudit(
    string EventType, string CorrelationId, string? CausationId, string TriggerId,
    string OrganizationId, string SubjectReference, string ReferenceShape,
    DateTimeOffset TimestampUtc, string Status);

public interface IKrptDisasterRecoveryAuditSink
{
    Task PublishAsync(KrptDisasterRecoveryAudit audit, CancellationToken ct);
}

/// <summary>
/// Shared behaviour for the five DR lifecycle triggers. Abstract so it declares no canonical
/// identity; each trigger gets a concrete handler in KrptDisasterRecoveryTriggerHandlers.
///
/// SNAPSHOT and BACKUP declare CONTROLLED_EXECUTION; FAILOVER, RESTORE and FAILBACK declare
/// APPROVAL_REQUIRED at CRITICAL under HUMAN_APPROVAL. None declares VALIDATE, so every one of
/// them refuses the mode it declares - accepting it would be the actuation this layer does not
/// perform. KRPT.DR.VERIFY and KRPT.DR.RECONCILE are handled separately in KrptRecoveryHandlers
/// and are the only DR triggers that accept their declared mode, because theirs are read-only.
///
/// The domain-specific hazard is a recovery claim. A disaster-recovery record asserting that a
/// site failed over, that data was restored, or that a backup completed is the artefact an
/// operator would later rely on to decide the estate is safe. Nothing in this path performs or
/// observes any of those things, so a payload naming them is refused outright - the same failure
/// this repository already survived once, when a locally computed digest sat in a field called
/// `tx_hash` and settlement anchoring was believed to work for months.
/// </summary>
public abstract class KrptDisasterRecoveryHandlerBase(
    KrptTriggerRegistry registry, IKrptDisasterRecoveryAuditSink auditSink) : IKrptTriggerHandler
{
    public const string Domain = "DR";

    public abstract string TriggerId { get; }

    public async Task<KrptDispatchResult> HandleAsync(KrptEnvelope envelope, CancellationToken ct = default)
    {
        ArgumentNullException.ThrowIfNull(envelope);
        ct.ThrowIfCancellationRequested();
        var triggerId = TriggerId;

        if (!registry.TryGet(triggerId, out var spec) || spec.Domain != Domain)
            return KrptDispatchResult.Refuse(triggerId, string.Empty, KrptRefusalReason.UnknownTrigger,
                "NOT_A_DR_TRIGGER");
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

        var subject = envelope.EntityId;
        var status =
            string.IsNullOrEmpty(subject) ? "SUBJECT_REFERENCE_MISSING"
            : string.IsNullOrEmpty(envelope.OrganizationId) ? "TENANT_MISSING"
            // Which system observed the recovery event is the whole of its weight; unsourced, a
            // failover record cannot be told apart from one this process invented.
            : string.IsNullOrEmpty(envelope.SourceSystem) ? "SOURCE_SYSTEM_MISSING"
            : "RECOVERY_EVENT_RECORDED";
        var accepted = status == "RECOVERY_EVENT_RECORDED";
        var shape = KrptChainEvidence.DescribeShape(subject);

        await PublishAsync(envelope, accepted, status, shape, ct);

        if (!accepted)
            return KrptDispatchResult.Refuse(triggerId, envelope.CorrelationId,
                KrptRefusalReason.EvidenceMismatch, status);

        var detail = JsonSerializer.Serialize(new
        {
            status,
            domain = Domain,
            subjectReference = KrptPii.Reference(subject),
            referenceShape = shape,
            sourceSystem = envelope.SourceSystem,
            externalReferenceShapes = envelope.ExternalSystemReferences
                .Select(KrptChainEvidence.DescribeShape).ToArray(),
            snapshotTakenByHandler = false,
            backupPerformedByHandler = false,
            failoverPerformedByHandler = false,
            restorePerformedByHandler = false,
            failbackPerformedByHandler = false,
            recoveryPointVerified = false,
            replicaIntegrityVerified = false,
            externalAuthorityVerified = false,
        });
        AssertNoRawSubject(detail, envelope);
        AssertReportsNoMeasuredFigure(detail, triggerId);
        KrptPii.AssertNoRawSubject(detail, envelope);
        KrptChainEvidence.AssertMakesNoAnchorClaim(detail, triggerId);
        return KrptDispatchResult.Ran(triggerId, envelope.CorrelationId) with { Detail = detail };
    }

    private async Task PublishAsync(KrptEnvelope envelope, bool accepted, string status,
        string shape, CancellationToken ct)
    {
        var audit = new KrptDisasterRecoveryAudit(
            EventName(accepted ? "completed" : "refused"), envelope.CorrelationId, envelope.CausationId,
            TriggerId, envelope.OrganizationId ?? string.Empty,
            KrptPii.Reference(envelope.EntityId), shape, DateTimeOffset.UtcNow, status);
        var serialized = JsonSerializer.Serialize(audit);
        AssertNoRawSubject(serialized, envelope);
        AssertReportsNoMeasuredFigure(serialized, TriggerId);
        KrptPii.AssertNoRawSubject(serialized, envelope);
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
            throw new OperationCanceledException("Disaster-recovery observation cancelled.", ct);
        }
        catch (OperationCanceledException) when (KrptAuditDelivery.IsBoundExpiry(deadline.Token, ct))
        {
            throw KrptAuditDelivery.Timeout("Disaster-recovery audit delivery");
        }
        catch (Exception)
        {
            throw new InvalidOperationException("Disaster-recovery audit delivery unconfirmed.");
        }
    }

    /// <summary>
    /// Fail-closed: throws when a raw site, replica or operator identifier survives into a payload.
    /// Only the <see cref="KrptPii.Reference"/> pseudonym may be emitted.
    ///
    /// Separate from <see cref="KrptPii.AssertNoRawSubject"/>, which engages only for
    /// dataClassification PII; this domain is RESTRICTED, yet which host holds the surviving copy
    /// of an estate is precisely what a recovery record should not casually disclose.
    /// </summary>
    public static void AssertNoRawSubject(string? payload, KrptEnvelope envelope)
    {
        ArgumentNullException.ThrowIfNull(envelope);
        if (string.IsNullOrEmpty(payload))
        {
            return;
        }

        foreach (var (field, value) in Subjects(envelope))
        {
            if (value is { } subject && subject.Length >= KrptPii.MinimumSubjectLength &&
                payload.Contains(subject, StringComparison.Ordinal))
            {
                throw new InvalidOperationException(
                    $"Refusing to emit a disaster-recovery audit for '{envelope.TriggerId}': the payload " +
                    $"contains the raw value of '{field}'. Publish KrptPii.Reference({field}) instead.");
            }
        }
    }

    /// <summary>
    /// Fail-closed: throws when a payload asserts a recovery this process did not perform, or a
    /// figure it did not measure. Rejecting <see cref="JsonValueKind.Number"/> outright matters
    /// because a digit-matching regex also matches the digits inside a timestamp - and an RPO is
    /// just a number.
    /// </summary>
    public static void AssertReportsNoMeasuredFigure(string? payload, string triggerId)
    {
        if (string.IsNullOrEmpty(payload))
        {
            return;
        }

        using var document = JsonDocument.Parse(payload);
        Inspect(document.RootElement, triggerId);
    }

    private static readonly HashSet<string> RecoveryMeasurementNames = new(StringComparer.OrdinalIgnoreCase)
    {
        "rpo", "rto", "bytesrestored", "recordsrestored", "snapshotsize", "backupsize",
        "objectcount", "replicalag", "durationseconds", "recoverypointobjective",
        "recoverytimeobjective",
    };

    private static readonly HashSet<string> RecoveryClaimNames = new(StringComparer.OrdinalIgnoreCase)
    {
        "failedover", "failedback", "restored", "recovered", "backupcompleted", "snapshottaken",
        "siteactive", "datarestored", "servicerestored", "promoted", "demoted",
        "recoverypointachieved", "replicapromoted",
    };

    private static void Inspect(JsonElement element, string triggerId)
    {
        switch (element.ValueKind)
        {
            case JsonValueKind.Number:
                throw new InvalidOperationException(
                    $"Refusing to emit a disaster-recovery record for '{triggerId}': the payload carries " +
                    "a numeric value. Nothing in the envelope substantiates an RPO, an RTO or a restored " +
                    "byte count, so none may be republished as KoreNet's own.");
            case JsonValueKind.Object:
                foreach (var property in element.EnumerateObject())
                {
                    if (RecoveryClaimNames.Contains(property.Name))
                    {
                        throw new InvalidOperationException(
                            $"Refusing to emit a disaster-recovery record for '{triggerId}': the payload " +
                            $"names '{property.Name}', which asserts a recovery nothing in this path " +
                            "performed or observed. An operator reading that an estate failed over will " +
                            "act on it, and this handler has no basis for the claim.");
                    }

                    if (RecoveryMeasurementNames.Contains(property.Name))
                    {
                        throw new InvalidOperationException(
                            $"Refusing to emit a disaster-recovery record for '{triggerId}': the payload " +
                            $"names '{property.Name}', which asserts a figure this handler has not " +
                            "measured. Record that a figure was reported, and by which source system.");
                    }

                    Inspect(property.Value, triggerId);
                }

                break;
            case JsonValueKind.Array:
                foreach (var item in element.EnumerateArray())
                {
                    Inspect(item, triggerId);
                }

                break;
        }
    }

    private static IEnumerable<(string Field, string? Value)> Subjects(KrptEnvelope envelope) =>
    [
        (nameof(envelope.EntityId), envelope.EntityId),
        (nameof(envelope.ActorId), envelope.ActorId),
    ];

    /// <summary>`KRPT.DR.FAILOVER` -> `krpt.dr.failover.completed`.</summary>
    private string EventName(string outcome) =>
        string.Concat("krpt.dr.", TriggerId.AsSpan("KRPT.DR.".Length), ".", outcome).ToLowerInvariant();

    private static bool MatchesSpec(KrptEnvelope envelope, KrptTriggerSpec spec) =>
        envelope.Domain == spec.Domain &&
        envelope.Kind == spec.Kind &&
        envelope.Risk == spec.Risk &&
        envelope.Authorization == spec.Authorization &&
        envelope.Boundary == spec.Boundary &&
        envelope.AuditClassification == spec.AuditClassification &&
        envelope.DataClassification == spec.DataClassification;
}
