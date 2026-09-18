using System.Text.Json;

namespace KoreNet.Common.Krpt;

public sealed record KrptDqsAudit(
    string EventType, string CorrelationId, string? CausationId, string TriggerId,
    string OrganizationId, string SubjectReference, string ReferenceShape,
    DateTimeOffset TimestampUtc, string Status);

public interface IKrptDqsAuditSink
{
    Task PublishAsync(KrptDqsAudit audit, CancellationToken ct);
}

/// <summary>
/// Shared behaviour for the DQS data-quality domain - "ingest, validate, deduplicate, reconcile,
/// alert, correct, seal". Abstract so it declares no canonical identity; each trigger gets a
/// concrete handler in KrptDqsTriggerHandlers.
///
/// KoreNet.Common is a leaf project with no dataset, no staging store and no writer, so nothing
/// here ingests a record, removes a duplicate, applies a correction or seals anything. These
/// handlers record that a data-quality event was reported and say so explicitly.
///
/// Two triggers carry most of the weight. CORRECT runs under MAKER_CHECKER at HIGH, so a record of
/// a correction could be read as the correction having been made and checked. SEAL is the other:
/// "sealed" is an immutability claim, and a record asserting it would be relied on as proof the
/// data can no longer change. Neither happens here.
///
/// Each handler accepts exactly one mode. Six accept VALIDATE; RECONCILE accepts RECONCILE,
/// because reconciling is a read-only comparison and refusing a trigger's own read-only mode would
/// make it unreachable - the same reasoning KrptRecoveryReconcileHandler already applies. CORRECT
/// declares APPROVAL_REQUIRED and refuses it: a handler that ran on that mode would be the
/// correction rather than a record of one.
/// </summary>
public abstract class KrptDqsHandlerBase(
    KrptTriggerRegistry registry, IKrptDqsAuditSink auditSink) : IKrptTriggerHandler
{
    public const string Domain = "DQS";

    public abstract string TriggerId { get; }

    /// <summary>Read-only by construction; RECONCILE overrides it for its own read-only mode.</summary>
    protected virtual KrptExecutionMode AcceptedMode => KrptExecutionMode.Validate;

    public async Task<KrptDispatchResult> HandleAsync(KrptEnvelope envelope, CancellationToken ct = default)
    {
        ArgumentNullException.ThrowIfNull(envelope);
        ct.ThrowIfCancellationRequested();
        var triggerId = TriggerId;

        if (!registry.TryGet(triggerId, out var spec) || spec.Domain != Domain)
            return KrptDispatchResult.Refuse(triggerId, string.Empty, KrptRefusalReason.UnknownTrigger,
                "NOT_A_DQS_TRIGGER");
        if (envelope.TriggerId != triggerId)
            return KrptDispatchResult.Refuse(triggerId, string.Empty, KrptRefusalReason.EvidenceMismatch,
                "TRIGGER_MISMATCH");
        if (!MatchesSpec(envelope, spec))
            return KrptDispatchResult.Refuse(triggerId, envelope.CorrelationId, KrptRefusalReason.EvidenceMismatch,
                "INVALID_METADATA");
        if (envelope.ExecutionMode != AcceptedMode)
            return KrptDispatchResult.Refuse(triggerId, envelope.CorrelationId,
                envelope.ExecutionMode == KrptExecutionMode.Observe
                    ? KrptRefusalReason.ObserveMode
                    : KrptRefusalReason.NotAuthorized,
                "UNSUPPORTED_MODE");

        var subject = envelope.EntityId;
        var status =
            string.IsNullOrEmpty(subject) ? "SUBJECT_REFERENCE_MISSING"
            : string.IsNullOrEmpty(envelope.OrganizationId) ? "TENANT_MISSING"
            // Which pipeline reported the event is the whole weight of the record. Unsourced, a
            // SEAL entry cannot be told apart from one this process invented - and that entry is
            // what a later reader would treat as proof the data can no longer change.
            : string.IsNullOrEmpty(envelope.SourceSystem) ? "SOURCE_SYSTEM_MISSING"
            : "DATA_QUALITY_EVENT_RECORDED";
        var accepted = status == "DATA_QUALITY_EVENT_RECORDED";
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
            datasetReferenceShapes = envelope.ExternalSystemReferences
                .Select(KrptChainEvidence.DescribeShape).ToArray(),
            dataIngestedByHandler = false,
            validationPerformedByHandler = false,
            duplicatesRemovedByHandler = false,
            reconciliationPerformedByHandler = false,
            correctionAppliedByHandler = false,
            dataSealedByHandler = false,
            makerCheckerVerified = false,
        });
        AssertNoRawSubject(detail, envelope);
        AssertProcessesNothing(detail, triggerId);
        KrptPii.AssertNoRawSubject(detail, envelope);
        KrptChainEvidence.AssertMakesNoAnchorClaim(detail, triggerId);
        return KrptDispatchResult.Ran(triggerId, envelope.CorrelationId) with { Detail = detail };
    }

    private async Task PublishAsync(KrptEnvelope envelope, bool accepted, string status,
        string shape, CancellationToken ct)
    {
        var audit = new KrptDqsAudit(
            EventName(accepted ? "completed" : "refused"), envelope.CorrelationId, envelope.CausationId,
            TriggerId, envelope.OrganizationId ?? string.Empty,
            KrptPii.Reference(envelope.EntityId), shape, DateTimeOffset.UtcNow, status);
        var serialized = JsonSerializer.Serialize(audit);
        AssertNoRawSubject(serialized, envelope);
        AssertProcessesNothing(serialized, TriggerId);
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
            throw new OperationCanceledException("Data-quality observation cancelled.", ct);
        }
        catch (OperationCanceledException) when (KrptAuditDelivery.IsBoundExpiry(deadline.Token, ct))
        {
            throw KrptAuditDelivery.Timeout("Data-quality audit delivery");
        }
        catch (Exception)
        {
            throw new InvalidOperationException("Data-quality audit delivery unconfirmed.");
        }
    }

    /// <summary>
    /// Fail-closed: throws when a raw dataset or record identifier survives into a payload. Only
    /// the <see cref="KrptPii.Reference"/> pseudonym may be emitted.
    ///
    /// Separate from <see cref="KrptPii.AssertNoRawSubject"/>, which engages only for
    /// dataClassification PII; this domain is INTERNAL, yet a data-quality record naming the row
    /// it failed on is a disclosure in itself.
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
                    $"Refusing to emit a data-quality audit for '{envelope.TriggerId}': the payload " +
                    $"contains the raw value of '{field}'. Publish KrptPii.Reference({field}) instead.");
            }
        }
    }

    /// <summary>
    /// Fail-closed: throws when a payload asserts processing this path did not perform, or a figure
    /// it did not measure. Rejecting <see cref="JsonValueKind.Number"/> outright matters because a
    /// row count and a quality score are both just numbers, and a name-based guard would also match
    /// the digits inside a timestamp.
    /// </summary>
    public static void AssertProcessesNothing(string? payload, string triggerId)
    {
        if (string.IsNullOrEmpty(payload))
        {
            return;
        }

        using var document = JsonDocument.Parse(payload);
        Inspect(document.RootElement, triggerId);
    }

    private static readonly HashSet<string> DqsMeasurementNames = new(StringComparer.OrdinalIgnoreCase)
    {
        "recordcount", "rowcount", "duplicatecount", "mismatchcount", "qualityscore",
        "errorrate", "bytesprocessed", "ingestms", "sealedcount", "correctedcount",
    };

    private static readonly HashSet<string> DqsProcessingNames = new(StringComparer.OrdinalIgnoreCase)
    {
        "ingested", "validated", "deduplicated", "reconciled", "matched", "corrected",
        "sealed", "immutable", "clean", "qualitypassed", "qualityfailed",
        "discrepancyresolved", "approved", "rejected",
    };

    private static void Inspect(JsonElement element, string triggerId)
    {
        switch (element.ValueKind)
        {
            case JsonValueKind.Number:
                throw new InvalidOperationException(
                    $"Refusing to emit a data-quality record for '{triggerId}': the payload carries a " +
                    "numeric value. Nothing in the envelope substantiates a row count, a duplicate " +
                    "tally or a quality score, so none may be republished as KoreNet's own.");
            case JsonValueKind.Object:
                foreach (var property in element.EnumerateObject())
                {
                    if (DqsProcessingNames.Contains(property.Name))
                    {
                        throw new InvalidOperationException(
                            $"Refusing to emit a data-quality record for '{triggerId}': the payload " +
                            $"names '{property.Name}', which asserts processing nothing in this path " +
                            "performed. KRPT.DQS.DATA.CORRECT runs under MAKER_CHECKER and " +
                            "KRPT.DQS.DATA.SEAL is an immutability claim; a recorded seal would later " +
                            "be read as proof the data can no longer change.");
                    }

                    if (DqsMeasurementNames.Contains(property.Name))
                    {
                        throw new InvalidOperationException(
                            $"Refusing to emit a data-quality record for '{triggerId}': the payload " +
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

    /// <summary>`KRPT.DQS.DATA.SEAL` -> `krpt.dqs.data.seal.completed`.</summary>
    private string EventName(string outcome) =>
        string.Concat("krpt.dqs.", TriggerId.AsSpan("KRPT.DQS.".Length), ".", outcome)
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
