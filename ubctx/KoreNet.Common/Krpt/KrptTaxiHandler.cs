using System.Text.Json;

namespace KoreNet.Common.Krpt;

public sealed record KrptTaxiAudit(
    string EventType, string CorrelationId, string? CausationId, string TriggerId,
    string OrganizationId, string SubjectReference, string ReferenceShape,
    DateTimeOffset TimestampUtc, string Status);

public interface IKrptTaxiAuditSink
{
    Task PublishAsync(KrptTaxiAudit audit, CancellationToken ct);
}

/// <summary>
/// Shared behaviour for the TAXI domain. Abstract so it declares no canonical identity; each
/// trigger gets a concrete handler in KrptTaxiTriggerHandlers.
///
/// PAYMENT is CONTROLLED_EXECUTION at HIGH risk - a fare paid to a driver - and SETTLEMENT is a
/// RECONCILIATION over those fares. KoreNet.Common is a leaf project with no payment rail, no
/// driver register and no RPC, so a handler here pays nobody. Each accepts only
/// <see cref="KrptExecutionMode.Validate"/> and records that a taxi event was reported by
/// something else.
///
/// This domain carries a privacy risk the other financial domains do not: the ride triggers are
/// about where a named person was taken and when. A payload naming a pickup, dropoff, coordinate
/// or route would publish someone's movements out of an audit record, so those fields are refused
/// alongside the fare figures, and the driver or rider identifier is emitted only as a
/// <see cref="KrptPii.Reference"/> pseudonym.
/// </summary>
public abstract class KrptTaxiHandlerBase(
    KrptTriggerRegistry registry, IKrptTaxiAuditSink auditSink) : IKrptTriggerHandler
{
    public const string Domain = "TAXI";

    public abstract string TriggerId { get; }

    public async Task<KrptDispatchResult> HandleAsync(KrptEnvelope envelope, CancellationToken ct = default)
    {
        ArgumentNullException.ThrowIfNull(envelope);
        ct.ThrowIfCancellationRequested();
        var triggerId = TriggerId;

        if (!registry.TryGet(triggerId, out var spec) || spec.Domain != Domain)
            return KrptDispatchResult.Refuse(triggerId, string.Empty, KrptRefusalReason.UnknownTrigger,
                "NOT_A_TAXI_TRIGGER");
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
            // Reporting a fare paid or a driver verified is a claim about a named person's work
            // and earnings; an unsourced claim cannot be told apart from one this process invented.
            : string.IsNullOrEmpty(envelope.SourceSystem) ? "SOURCE_SYSTEM_MISSING"
            : "TAXI_EVENT_RECORDED";
        var accepted = status == "TAXI_EVENT_RECORDED";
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
            driverVerified = false,
            vehicleRegisteredByHandler = false,
            rideStateChangedByHandler = false,
            farePaidByHandler = false,
            settlementPerformedByHandler = false,
            locationRecorded = false,
            financialStateChanged = false,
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
        var audit = new KrptTaxiAudit(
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
            throw new OperationCanceledException("Taxi observation cancelled.", ct);
        }
        catch (OperationCanceledException) when (KrptAuditDelivery.IsBoundExpiry(deadline.Token, ct))
        {
            throw KrptAuditDelivery.Timeout("Taxi audit delivery");
        }
        catch (Exception)
        {
            throw new InvalidOperationException("Taxi audit delivery unconfirmed.");
        }
    }

    /// <summary>
    /// Fail-closed: throws when a raw driver, rider or vehicle identifier survives into a payload.
    /// Only the <see cref="KrptPii.Reference"/> pseudonym may be emitted.
    ///
    /// Separate from <see cref="KrptPii.AssertNoRawSubject"/>, which engages only for
    /// dataClassification PII; several triggers here are RESTRICTED rather than PII.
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
                    $"Refusing to emit a taxi audit for '{envelope.TriggerId}': the payload contains " +
                    $"the raw value of '{field}'. Publish KrptPii.Reference({field}) instead.");
            }
        }
    }

    /// <summary>
    /// Fail-closed: throws when a payload carries a fare figure this handler did not compute, or a
    /// location that would put someone's movements into an audit record. Rejecting
    /// <see cref="JsonValueKind.Number"/> outright matters because a digit-matching regex also
    /// matches the digits inside a timestamp - and a coordinate is just a number.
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

    private static readonly HashSet<string> FareFactNames = new(StringComparer.OrdinalIgnoreCase)
    {
        "fare", "fareamount", "surge", "commission", "driverearnings", "tip",
        "distance", "duration", "settlementamount",
    };

    private static readonly HashSet<string> LocationFieldNames = new(StringComparer.OrdinalIgnoreCase)
    {
        "latitude", "longitude", "lat", "lng", "coordinates", "pickup", "pickuplocation",
        "dropoff", "dropofflocation", "route", "waypoints", "geohash", "address",
    };

    private static void Inspect(JsonElement element, string triggerId)
    {
        switch (element.ValueKind)
        {
            case JsonValueKind.Number:
                throw new InvalidOperationException(
                    $"Refusing to emit a taxi record for '{triggerId}': the payload carries a numeric " +
                    "value. Nothing in the envelope substantiates a fare, distance or coordinate, so " +
                    "none may be republished as KoreNet's own.");
            case JsonValueKind.Object:
                foreach (var property in element.EnumerateObject())
                {
                    if (LocationFieldNames.Contains(property.Name))
                    {
                        throw new InvalidOperationException(
                            $"Refusing to emit a taxi record for '{triggerId}': the payload names " +
                            $"'{property.Name}', which would put a named person's movements into an " +
                            "audit record. Record that a ride event was reported, not where it happened.");
                    }

                    if (FareFactNames.Contains(property.Name))
                    {
                        throw new InvalidOperationException(
                            $"Refusing to emit a taxi record for '{triggerId}': the payload names " +
                            $"'{property.Name}', which asserts a fare or trip measurement this handler " +
                            "has not computed. Record that a figure was reported, and by which source " +
                            "system.");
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

    /// <summary>`KRPT.TAXI.RIDE.COMPLETE` -> `krpt.taxi.ride.complete.completed`.</summary>
    private string EventName(string outcome) =>
        string.Concat("krpt.taxi.", TriggerId.AsSpan("KRPT.TAXI.".Length), ".", outcome).ToLowerInvariant();

    private static bool MatchesSpec(KrptEnvelope envelope, KrptTriggerSpec spec) =>
        envelope.Domain == spec.Domain &&
        envelope.Kind == spec.Kind &&
        envelope.Risk == spec.Risk &&
        envelope.Authorization == spec.Authorization &&
        envelope.Boundary == spec.Boundary &&
        envelope.AuditClassification == spec.AuditClassification &&
        envelope.DataClassification == spec.DataClassification;
}
