using System.Text.Json;

namespace KoreNet.Common.Krpt;

public sealed record KrptRailsAudit(
    string EventType, string CorrelationId, string? CausationId, string TriggerId,
    string OrganizationId, string SubjectReference, string ReferenceShape,
    DateTimeOffset TimestampUtc, string Status);

public interface IKrptRailsAuditSink
{
    Task PublishAsync(KrptRailsAudit audit, CancellationToken ct);
}

/// <summary>
/// Shared behaviour for the RAILS domain. Abstract so it declares no canonical identity; each
/// trigger gets a concrete handler in KrptRailsTriggerHandlers.
///
/// The catalog says adapters exist only for actually authorized integrations, and that is the
/// whole difficulty: REGISTER is MAKER_CHECKER at APPROVAL_REQUIRED, CONNECT and DISCONNECT are
/// OPERATOR acts against a live payment rail, and RECONCILE is a RECONCILIATION over rail traffic.
/// KoreNet.Common is a leaf project with no rail adapter, no socket and no credential store, so a
/// handler here connects to nothing. Each accepts only <see cref="KrptExecutionMode.Validate"/>
/// and records that a rail event was reported by something else - which means the three triggers
/// declaring APPROVAL_REQUIRED, OBSERVE and RECONCILE refuse their own declared mode.
///
/// The domain-specific hazard is not a figure but connection material. Adapter lifecycle events
/// are exactly where an endpoint, certificate or API key would appear, and an audit bus is the
/// wrong place for any of them, so those fields are refused outright rather than pseudonymised.
/// </summary>
public abstract class KrptRailsHandlerBase(
    KrptTriggerRegistry registry, IKrptRailsAuditSink auditSink) : IKrptTriggerHandler
{
    public const string Domain = "RAILS";

    public abstract string TriggerId { get; }

    public async Task<KrptDispatchResult> HandleAsync(KrptEnvelope envelope, CancellationToken ct = default)
    {
        ArgumentNullException.ThrowIfNull(envelope);
        ct.ThrowIfCancellationRequested();
        var triggerId = TriggerId;

        if (!registry.TryGet(triggerId, out var spec) || spec.Domain != Domain)
            return KrptDispatchResult.Refuse(triggerId, string.Empty, KrptRefusalReason.UnknownTrigger,
                "NOT_A_RAILS_TRIGGER");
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
            // Reporting a rail as connected, or a rail message as validated, is a claim about a
            // live financial integration; an unsourced claim cannot be told apart from one this
            // process invented, and the catalog forbids implying an adapter that is not authorized.
            : string.IsNullOrEmpty(envelope.SourceSystem) ? "SOURCE_SYSTEM_MISSING"
            : "RAIL_EVENT_RECORDED";
        var accepted = status == "RAIL_EVENT_RECORDED";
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
            adapterRegisteredByHandler = false,
            railConnectedByHandler = false,
            railDisconnectedByHandler = false,
            messageTransmittedByHandler = false,
            messageValidatedByHandler = false,
            reconciliationPerformedByHandler = false,
            adapterAuthorizationVerified = false,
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
        var audit = new KrptRailsAudit(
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
            throw new OperationCanceledException("Rail observation cancelled.", ct);
        }
        catch (OperationCanceledException) when (KrptAuditDelivery.IsBoundExpiry(deadline.Token, ct))
        {
            throw KrptAuditDelivery.Timeout("Rails audit delivery");
        }
        catch (Exception)
        {
            throw new InvalidOperationException("Rails audit delivery unconfirmed.");
        }
    }

    /// <summary>
    /// Fail-closed: throws when a raw adapter or operator identifier survives into a payload. Only
    /// the <see cref="KrptPii.Reference"/> pseudonym may be emitted. CONNECT and DISCONNECT are
    /// OPERATOR triggers, so the actor is a named person.
    ///
    /// Separate from <see cref="KrptPii.AssertNoRawSubject"/>, which engages only for
    /// dataClassification PII; every trigger here is RESTRICTED.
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
                    $"Refusing to emit a rails audit for '{envelope.TriggerId}': the payload contains " +
                    $"the raw value of '{field}'. Publish KrptPii.Reference({field}) instead.");
            }
        }
    }

    /// <summary>
    /// Fail-closed: throws when a payload carries a rail figure this handler did not compute, or
    /// connection material that would put an adapter's credentials onto the audit bus. Rejecting
    /// <see cref="JsonValueKind.Number"/> outright matters because a digit-matching regex also
    /// matches the digits inside a timestamp - and a port is just a number.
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

    private static readonly HashSet<string> RailMeasurementNames = new(StringComparer.OrdinalIgnoreCase)
    {
        "amount", "settlementamount", "balance", "fee", "value", "messagecount",
        "throughput", "latency", "queuedepth", "retrycount",
    };

    private static readonly HashSet<string> ConnectionSecretNames = new(StringComparer.OrdinalIgnoreCase)
    {
        "endpoint", "host", "hostname", "port", "url", "uri", "credential", "credentials",
        "apikey", "password", "secret", "token", "certificate", "privatekey", "connectionstring",
    };

    private static void Inspect(JsonElement element, string triggerId)
    {
        switch (element.ValueKind)
        {
            case JsonValueKind.Number:
                throw new InvalidOperationException(
                    $"Refusing to emit a rails record for '{triggerId}': the payload carries a numeric " +
                    "value. Nothing in the envelope substantiates an amount, a message count or a port, " +
                    "so none may be republished as KoreNet's own.");
            case JsonValueKind.Object:
                foreach (var property in element.EnumerateObject())
                {
                    if (ConnectionSecretNames.Contains(property.Name))
                    {
                        throw new InvalidOperationException(
                            $"Refusing to emit a rails record for '{triggerId}': the payload names " +
                            $"'{property.Name}', which would put a payment rail's connection material " +
                            "onto the audit bus. Record that an adapter event was reported, not how to " +
                            "reach the rail.");
                    }

                    if (RailMeasurementNames.Contains(property.Name))
                    {
                        throw new InvalidOperationException(
                            $"Refusing to emit a rails record for '{triggerId}': the payload names " +
                            $"'{property.Name}', which asserts a rail measurement this handler has not " +
                            "computed. Record that a figure was reported, and by which source system.");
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

    /// <summary>`KRPT.RAILS.MESSAGE_RECEIVED` -> `krpt.rails.message_received.completed`.</summary>
    private string EventName(string outcome) =>
        string.Concat("krpt.rails.", TriggerId.AsSpan("KRPT.RAILS.".Length), ".", outcome).ToLowerInvariant();

    private static bool MatchesSpec(KrptEnvelope envelope, KrptTriggerSpec spec) =>
        envelope.Domain == spec.Domain &&
        envelope.Kind == spec.Kind &&
        envelope.Risk == spec.Risk &&
        envelope.Authorization == spec.Authorization &&
        envelope.Boundary == spec.Boundary &&
        envelope.AuditClassification == spec.AuditClassification &&
        envelope.DataClassification == spec.DataClassification;
}
