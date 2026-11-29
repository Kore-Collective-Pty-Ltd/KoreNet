using System.Text.Json;

namespace KoreNet.Common.Krpt;

public sealed record KrptCorridorAudit(
    string EventType, string CorrelationId, string? CausationId, string TriggerId,
    string OrganizationId, string CorridorReference, string ReferenceShape,
    DateTimeOffset TimestampUtc, string Status);

public interface IKrptCorridorAuditSink
{
    Task PublishAsync(KrptCorridorAudit audit, CancellationToken ct);
}

/// <summary>
/// Shared behaviour for the CORRIDOR domain. Abstract so it declares no canonical identity; each
/// trigger gets a concrete handler in KrptCorridorTriggerHandlers.
///
/// A corridor is a live payment route between jurisdictions, and the catalog declares this domain's
/// strongest verbs as real state changes: PILOT_START is CONTROLLED_EXECUTION, LIVE is
/// LIVE_EXECUTION at CRITICAL risk, and PILOT_PAUSE and SUSPEND are EMERGENCY_STOP commands.
/// KoreNet.Common is a leaf project with no route table, no participant registry and no RPC, so a
/// handler here can neither open a corridor nor close one. Every handler accepts only
/// <see cref="KrptExecutionMode.Validate"/> and records that a corridor lifecycle event was
/// reported by something else.
///
/// LIQUIDITY_CHECK and ROUTE_VALIDATE deserve particular care: both read as assertions that
/// KoreNet checked something. It did not. Results carry liquidityVerified=false and
/// routeVerified=false, and the payload guard below rejects any numeric value outright, so a
/// reported buffer or corridor limit cannot be republished as KoreNet's own finding.
/// </summary>
public abstract class KrptCorridorHandlerBase(
    KrptTriggerRegistry registry, IKrptCorridorAuditSink auditSink) : IKrptTriggerHandler
{
    public const string Domain = "CORRIDOR";

    public abstract string TriggerId { get; }

    public async Task<KrptDispatchResult> HandleAsync(KrptEnvelope envelope, CancellationToken ct = default)
    {
        ArgumentNullException.ThrowIfNull(envelope);
        ct.ThrowIfCancellationRequested();
        var triggerId = TriggerId;

        if (!registry.TryGet(triggerId, out var spec) || spec.Domain != Domain)
            return KrptDispatchResult.Refuse(triggerId, string.Empty, KrptRefusalReason.UnknownTrigger,
                "NOT_A_CORRIDOR_TRIGGER");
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

        var corridorReference = envelope.EntityId;
        var status =
            string.IsNullOrEmpty(corridorReference) ? "CORRIDOR_REFERENCE_MISSING"
            : string.IsNullOrEmpty(envelope.OrganizationId) ? "TENANT_MISSING"
            // An unsourced corridor claim is indistinguishable from one this process invented,
            // and admitting a participant or opening a route is somebody else's money moving.
            : string.IsNullOrEmpty(envelope.SourceSystem) ? "SOURCE_SYSTEM_MISSING"
            : "CORRIDOR_EVENT_RECORDED";
        var accepted = status == "CORRIDOR_EVENT_RECORDED";
        var shape = KrptChainEvidence.DescribeShape(corridorReference);

        await PublishAsync(envelope, accepted, status, shape, ct);

        if (!accepted)
            return KrptDispatchResult.Refuse(triggerId, envelope.CorrelationId,
                KrptRefusalReason.EvidenceMismatch, status);

        var detail = JsonSerializer.Serialize(new
        {
            status,
            domain = Domain,
            corridorReference = KrptPii.Reference(corridorReference),
            referenceShape = shape,
            sourceSystem = envelope.SourceSystem,
            externalReferenceShapes = envelope.ExternalSystemReferences
                .Select(KrptChainEvidence.DescribeShape).ToArray(),
            corridorOpenedByHandler = false,
            corridorSuspendedByHandler = false,
            participantAdmittedByHandler = false,
            participantVerified = false,
            routeVerified = false,
            liquidityVerified = false,
            reconciled = false,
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
        var audit = new KrptCorridorAudit(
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
            throw new OperationCanceledException("Corridor observation cancelled.", ct);
        }
        catch (OperationCanceledException) when (KrptAuditDelivery.IsBoundExpiry(deadline.Token, ct))
        {
            throw KrptAuditDelivery.Timeout("Corridor audit delivery");
        }
        catch (Exception)
        {
            throw new InvalidOperationException("Corridor audit delivery unconfirmed.");
        }
    }

    /// <summary>
    /// Fail-closed: throws when a raw corridor or participant identifier survives into a payload.
    /// CORRIDOR is RESTRICTED-classified and its subject is an institutional identifier, so only
    /// the <see cref="KrptPii.Reference"/> pseudonym may be emitted.
    ///
    /// Separate from <see cref="KrptPii.AssertNoRawSubject"/>, which engages only for
    /// dataClassification PII; relying on that alone would leave RESTRICTED subjects unguarded.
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
                    $"Refusing to emit a RESTRICTED corridor audit for '{envelope.TriggerId}': the " +
                    $"payload contains the raw value of '{field}'. Publish " +
                    $"KrptPii.Reference({field}) instead.");
            }
        }
    }

    /// <summary>
    /// Fail-closed: throws when a payload carries a figure this handler did not measure. Rejecting
    /// <see cref="JsonValueKind.Number"/> outright matters because a digit-matching regex also
    /// matches the digits inside a timestamp, so a looser check would either miss the figure or
    /// reject every audit.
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

    private static readonly HashSet<string> MeasuredFactNames = new(StringComparer.OrdinalIgnoreCase)
    {
        "corridorlimit", "availableliquidity", "liquidity", "buffer", "throughput",
        "volume", "settlementcapacity", "exposure", "utilisation", "utilization",
    };

    private static void Inspect(JsonElement element, string triggerId)
    {
        switch (element.ValueKind)
        {
            case JsonValueKind.Number:
                throw new InvalidOperationException(
                    $"Refusing to emit a corridor record for '{triggerId}': the payload carries a " +
                    "numeric value. Nothing in the envelope substantiates a corridor figure, so no " +
                    "limit, liquidity buffer, throughput or exposure may be republished as KoreNet's own.");
            case JsonValueKind.Object:
                foreach (var property in element.EnumerateObject())
                {
                    if (MeasuredFactNames.Contains(property.Name))
                    {
                        throw new InvalidOperationException(
                            $"Refusing to emit a corridor record for '{triggerId}': the payload names " +
                            $"'{property.Name}', which asserts a corridor capacity this handler has not " +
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

    /// <summary>`KRPT.CORRIDOR.ROUTE_VALIDATE` -> `krpt.corridor.route_validate.completed`.</summary>
    private string EventName(string outcome) =>
        string.Concat("krpt.corridor.", TriggerId.AsSpan("KRPT.CORRIDOR.".Length), ".", outcome).ToLowerInvariant();

    private static bool MatchesSpec(KrptEnvelope envelope, KrptTriggerSpec spec) =>
        envelope.Domain == spec.Domain &&
        envelope.Kind == spec.Kind &&
        envelope.Risk == spec.Risk &&
        envelope.Authorization == spec.Authorization &&
        envelope.Boundary == spec.Boundary &&
        envelope.AuditClassification == spec.AuditClassification &&
        envelope.DataClassification == spec.DataClassification;
}
