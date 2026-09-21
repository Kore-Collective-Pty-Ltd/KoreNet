using System.Text.Json;

namespace KoreNet.Common.Krpt;

public sealed record KrptPairAudit(
    string EventType, string CorrelationId, string? CausationId, string TriggerId,
    string OrganizationId, string SubjectReference, string ReferenceShape,
    DateTimeOffset TimestampUtc, string Status);

public interface IKrptPairAuditSink
{
    Task PublishAsync(KrptPairAudit audit, CancellationToken ct);
}

/// <summary>
/// Shared behaviour for the PAIR domain - "private/public trading pair lifecycle. Market access is
/// policy-controlled." Abstract so it declares no canonical identity; each trigger gets a concrete
/// handler in KrptPairTriggerHandlers.
///
/// The catalog encodes "policy-controlled" in the authorizations rather than the prose. ACTIVATE is
/// the only CRITICAL trigger and the only one requiring HUMAN_APPROVAL, because activating a pair
/// is what opens market access. PAUSE, by contrast, is an EMERGENCY_STOP needing only an OPERATOR:
/// one person can halt trading on a pair.
///
/// That asymmetry runs the protective direction - cheap to stop a market, expensive to open one -
/// and it is asserted rather than assumed, so an edit that levelled the two would fail. (The same
/// structural shape appears in UBI's SUSPEND/RESTORE, where the cheap single-operator action is the
/// harmful one; the shape is not inherently safe, so each domain states its own.)
///
/// KoreNet.Common is a leaf project with no order book, no listing registry and no market gateway,
/// so nothing here creates a pair, validates one, activates it, pauses trading, deprecates a
/// listing or reconciles it. RECONCILE accepts RECONCILE and VALIDATE accepts VALIDATE - both are
/// read-only and both are the mode their trigger declares; the rest accept VALIDATE and refuse
/// what they declare.
///
/// The domain is dataClassification INTERNAL, so <see cref="KrptPii.AssertNoRawSubject"/> does not
/// engage and <see cref="AssertNoRawSubject"/> below carries the rule.
/// </summary>
public abstract class KrptPairHandlerBase(
    KrptTriggerRegistry registry, IKrptPairAuditSink auditSink) : IKrptTriggerHandler
{
    public const string Domain = "PAIR";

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
                "NOT_A_PAIR_TRIGGER");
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
            // Which venue's system reported the step is the whole weight of the record. An
            // unsourced ACTIVATE entry cannot be told apart from one this process invented, and
            // that entry is the one that reads as a market having been opened.
            : string.IsNullOrEmpty(envelope.SourceSystem) ? "SOURCE_SYSTEM_MISSING"
            : "PAIR_EVENT_RECORDED";
        var accepted = status == "PAIR_EVENT_RECORDED";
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
            venueReferenceShapes = envelope.ExternalSystemReferences
                .Select(KrptChainEvidence.DescribeShape).ToArray(),
            pairCreatedByHandler = false,
            pairValidatedByHandler = false,
            pairActivatedByHandler = false,
            tradingPausedByHandler = false,
            pairDeprecatedByHandler = false,
            reconciliationPerformedByHandler = false,
            humanApprovalVerified = false,
            operatorAuthorityVerified = false,
        });
        AssertNoRawSubject(detail, envelope);
        AssertOpensNoMarket(detail, triggerId);
        KrptPii.AssertNoRawSubject(detail, envelope);
        KrptChainEvidence.AssertMakesNoAnchorClaim(detail, triggerId);
        return KrptDispatchResult.Ran(triggerId, envelope.CorrelationId) with { Detail = detail };
    }

    private async Task PublishAsync(KrptEnvelope envelope, bool accepted, string status,
        string shape, CancellationToken ct)
    {
        var audit = new KrptPairAudit(
            EventName(accepted ? "completed" : "refused"), envelope.CorrelationId, envelope.CausationId,
            TriggerId, envelope.OrganizationId ?? string.Empty,
            KrptPii.Reference(envelope.EntityId), shape, DateTimeOffset.UtcNow, status);
        var serialized = JsonSerializer.Serialize(audit);
        AssertNoRawSubject(serialized, envelope);
        AssertOpensNoMarket(serialized, TriggerId);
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
            throw new OperationCanceledException("Trading pair observation cancelled.", ct);
        }
        catch (OperationCanceledException) when (KrptAuditDelivery.IsBoundExpiry(deadline.Token, ct))
        {
            throw KrptAuditDelivery.Timeout("Trading pair audit delivery");
        }
        catch (Exception)
        {
            throw new InvalidOperationException("Trading pair audit delivery unconfirmed.");
        }
    }

    /// <summary>
    /// Fail-closed: throws when a raw pair or venue identifier survives into a payload. Only the
    /// <see cref="KrptPii.Reference"/> pseudonym may be emitted.
    ///
    /// The domain is dataClassification INTERNAL rather than PII, so
    /// <see cref="KrptPii.AssertNoRawSubject"/> does not engage and this guard is what carries the
    /// rule.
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
                    $"Refusing to emit a trading pair audit for '{envelope.TriggerId}': the payload " +
                    $"contains the raw value of '{field}'. Publish KrptPii.Reference({field}) instead.");
            }
        }
    }

    /// <summary>
    /// Fail-closed: throws when a payload asserts a listing outcome this process did not decide, or
    /// carries any figure at all.
    ///
    /// In a trading-pair record a figure is a price, a size or a limit - the numbers a participant
    /// would act on. Nothing here observed a market, so none of them can be substantiated.
    /// </summary>
    public static void AssertOpensNoMarket(string? payload, string triggerId)
    {
        if (string.IsNullOrEmpty(payload))
        {
            return;
        }

        using var document = JsonDocument.Parse(payload);
        Inspect(document.RootElement, triggerId);
    }

    private static readonly HashSet<string> PairMeasurementNames = new(StringComparer.OrdinalIgnoreCase)
    {
        "price", "lastprice", "volume", "liquidity", "spread", "ticksize",
        "minorder", "maxorder", "notional", "depth", "quantity", "rate",
    };

    private static readonly HashSet<string> PairOutcomeNames = new(StringComparer.OrdinalIgnoreCase)
    {
        "created", "activated", "live", "listed", "paused", "halted",
        "suspended", "deprecated", "delisted", "retired", "approved", "rejected",
        "reconciled", "matched", "validated", "verified", "tradable",
    };

    private static void Inspect(JsonElement element, string triggerId)
    {
        switch (element.ValueKind)
        {
            case JsonValueKind.Number:
                throw new InvalidOperationException(
                    $"Refusing to emit a trading pair record for '{triggerId}': the payload carries " +
                    "a numeric value. In this domain a figure is a price, a size or a limit - the " +
                    "numbers a participant would act on - and nothing here observed a market.");
            case JsonValueKind.Object:
                foreach (var property in element.EnumerateObject())
                {
                    if (PairOutcomeNames.Contains(property.Name))
                    {
                        throw new InvalidOperationException(
                            $"Refusing to emit a trading pair record for '{triggerId}': the payload " +
                            $"names '{property.Name}', which asserts a listing outcome nothing in " +
                            "this path decided. KRPT.PAIR.ACTIVATE is CRITICAL under HUMAN_APPROVAL " +
                            "because activating a pair opens market access, and market access here " +
                            "is policy-controlled.");
                    }

                    if (PairMeasurementNames.Contains(property.Name))
                    {
                        throw new InvalidOperationException(
                            $"Refusing to emit a trading pair record for '{triggerId}': the payload " +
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

    /// <summary>`KRPT.PAIR.ACTIVATE` -> `krpt.pair.activate.completed`.</summary>
    private string EventName(string outcome) =>
        string.Concat("krpt.pair.", TriggerId.AsSpan("KRPT.PAIR.".Length), ".", outcome)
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
