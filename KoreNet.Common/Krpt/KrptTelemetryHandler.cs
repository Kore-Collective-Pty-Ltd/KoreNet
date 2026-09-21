using System.Text.Json;

namespace KoreNet.Common.Krpt;

public sealed record KrptTelemetryAudit(
    string EventType, string CorrelationId, string? CausationId, string TriggerId,
    string OrganizationId, string SubjectReference, string ReferenceShape,
    DateTimeOffset TimestampUtc, string Status);

public interface IKrptTelemetryAuditSink
{
    Task PublishAsync(KrptTelemetryAudit audit, CancellationToken ct);
}

/// <summary>
/// Shared behaviour for the four remaining OBSERVABILITY triggers. Abstract so it declares no
/// canonical identity; each trigger gets a concrete handler in KrptTelemetryTriggerHandlers.
///
/// All four declare OBSERVE. That does not make them unreachable: KrptDispatcher blocks a
/// caller-selected mode only for a COMMAND declared OBSERVE, and these are EVENT and ALERT, so a
/// dispatch under VALIDATE does reach the handler. Like every other family here they accept
/// VALIDATE and nothing else - including their own declared OBSERVE, which the dispatcher has
/// already refused before this code runs.
///
/// METRIC, SLO_BREACH, LATENCY_BREACH and ERROR_RATE are handled by their own evidence-bound
/// handlers, which carry a measurement supplied by a named source. These four do not: a log line,
/// a trace, an alert or a recovery notice arrives with nothing this process measured. So the
/// domain-specific hazard is a reported figure - a latency, an error rate, a duration - being
/// republished as though KoreNet had observed it.
/// </summary>
public abstract class KrptTelemetryHandlerBase(
    KrptTriggerRegistry registry, IKrptTelemetryAuditSink auditSink) : IKrptTriggerHandler
{
    public const string Domain = "OBSERVABILITY";

    public abstract string TriggerId { get; }

    public async Task<KrptDispatchResult> HandleAsync(KrptEnvelope envelope, CancellationToken ct = default)
    {
        ArgumentNullException.ThrowIfNull(envelope);
        ct.ThrowIfCancellationRequested();
        var triggerId = TriggerId;

        if (!registry.TryGet(triggerId, out var spec) || spec.Domain != Domain)
            return KrptDispatchResult.Refuse(triggerId, string.Empty, KrptRefusalReason.UnknownTrigger,
                "NOT_AN_OBSERVABILITY_TRIGGER");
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
            // An unsourced alert is the one an on-call engineer cannot act on and cannot dismiss.
            : string.IsNullOrEmpty(envelope.SourceSystem) ? "SOURCE_SYSTEM_MISSING"
            : "TELEMETRY_EVENT_RECORDED";
        var accepted = status == "TELEMETRY_EVENT_RECORDED";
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
            measurementTakenByHandler = false,
            recoveryConfirmedByHandler = false,
            alertRaisedByHandler = false,
            serviceHealthVerified = false,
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
        var audit = new KrptTelemetryAudit(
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
            throw new OperationCanceledException("Telemetry observation cancelled.", ct);
        }
        catch (OperationCanceledException) when (KrptAuditDelivery.IsBoundExpiry(deadline.Token, ct))
        {
            throw KrptAuditDelivery.Timeout("Telemetry audit delivery");
        }
        catch (Exception)
        {
            throw new InvalidOperationException("Telemetry audit delivery unconfirmed.");
        }
    }

    /// <summary>
    /// Fail-closed: throws when a raw service or host identifier survives into a payload. Only the
    /// <see cref="KrptPii.Reference"/> pseudonym may be emitted.
    ///
    /// Separate from <see cref="KrptPii.AssertNoRawSubject"/>, which engages only for
    /// dataClassification PII; this domain is INTERNAL, yet a log or trace record is exactly the
    /// artefact that tends to carry an identifier nobody intended to publish.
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
                    $"Refusing to emit a telemetry audit for '{envelope.TriggerId}': the payload " +
                    $"contains the raw value of '{field}'. Publish KrptPii.Reference({field}) instead.");
            }
        }
    }

    /// <summary>
    /// Fail-closed: throws when a payload reports a figure this process did not measure, or
    /// asserts a recovery it did not confirm. Rejecting <see cref="JsonValueKind.Number"/>
    /// outright matters because a digit-matching regex also matches the digits inside a timestamp
    /// - and a latency is just a number.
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

    private static readonly HashSet<string> TelemetryMeasurementNames = new(StringComparer.OrdinalIgnoreCase)
    {
        "latencyms", "latency", "errorrate", "errorcount", "p95", "p99", "throughput",
        "availability", "uptime", "durationms", "samplecount", "budgetremaining",
    };

    private static readonly HashSet<string> TelemetryClaimNames = new(StringComparer.OrdinalIgnoreCase)
    {
        "recovered", "healthy", "degraded", "sloBreached", "thresholdexceeded", "alertraised",
        "servicerestored", "incidentclosed", "rootcause",
    };

    private static void Inspect(JsonElement element, string triggerId)
    {
        switch (element.ValueKind)
        {
            case JsonValueKind.Number:
                throw new InvalidOperationException(
                    $"Refusing to emit a telemetry record for '{triggerId}': the payload carries a " +
                    "numeric value. Nothing in the envelope substantiates a latency, an error rate " +
                    "or an availability figure, so none may be republished as KoreNet's own.");
            case JsonValueKind.Object:
                foreach (var property in element.EnumerateObject())
                {
                    if (TelemetryClaimNames.Contains(property.Name))
                    {
                        throw new InvalidOperationException(
                            $"Refusing to emit a telemetry record for '{triggerId}': the payload names " +
                            $"'{property.Name}', which asserts a service state nothing in this path " +
                            "observed. An on-call engineer reading that a service recovered will stand " +
                            "down, and this handler has no basis for the claim.");
                    }

                    if (TelemetryMeasurementNames.Contains(property.Name))
                    {
                        throw new InvalidOperationException(
                            $"Refusing to emit a telemetry record for '{triggerId}': the payload names " +
                            $"'{property.Name}', which asserts a figure this handler has not measured. " +
                            "Record that a figure was reported, and by which source system.");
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

    /// <summary>`KRPT.OBSERVABILITY.TRACE` -> `krpt.observability.trace.completed`.</summary>
    private string EventName(string outcome) =>
        string.Concat("krpt.observability.", TriggerId.AsSpan("KRPT.OBSERVABILITY.".Length), ".", outcome)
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
