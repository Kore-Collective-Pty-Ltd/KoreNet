using System.Text.Json;

namespace KoreNet.Common.Krpt;

public sealed record KrptNotifyAudit(
    string EventType, string CorrelationId, string? CausationId, string TriggerId,
    string OrganizationId, string RecipientReference, string ReferenceShape,
    DateTimeOffset TimestampUtc, string Status);

public interface IKrptNotifyAuditSink
{
    Task PublishAsync(KrptNotifyAudit audit, CancellationToken ct);
}

/// <summary>
/// Shared behaviour for the NOTIFY fan-out domain. Abstract so it declares no canonical identity;
/// each trigger gets a concrete handler in KrptNotifyTriggerHandlers.
///
/// KoreNet.Common is a leaf project with no mail transport, no SMS gateway, no push service and no
/// outbound HTTP, so nothing here can deliver a notification. These handlers record that a
/// notification event was reported and say so explicitly, because a record of a notification is
/// the artefact a later reader treats as the notification itself.
///
/// KRPT.NOTIFY.REGULATORY is where that matters most. It declares APPROVAL_REQUIRED at CRITICAL
/// under HUMAN_APPROVAL with auditClassification REGULATED, and it refuses that mode: a handler
/// that ran on APPROVAL_REQUIRED would be the regulatory notification rather than a record of one,
/// and a firm that believes it has notified its regulator when it has not is in a worse position
/// than one that knows it has not. The other six declare CONTROLLED_EXECUTION and refuse it for
/// the same reason. One rule, "accept VALIDATE", covers the whole domain.
///
/// The catalog says this domain "respects data classification", and the recipient is the reason.
/// Every trigger is declared INTERNAL, so <see cref="KrptPii.AssertNoRawSubject"/> - which engages
/// only for PII - never fires here, yet an email address, a telephone number and a push token are
/// personal data whatever the envelope calls them. The family-local guard below carries that
/// weight instead, and is not optional.
/// </summary>
public abstract class KrptNotifyHandlerBase(
    KrptTriggerRegistry registry, IKrptNotifyAuditSink auditSink) : IKrptTriggerHandler
{
    public const string Domain = "NOTIFY";

    public abstract string TriggerId { get; }

    public async Task<KrptDispatchResult> HandleAsync(KrptEnvelope envelope, CancellationToken ct = default)
    {
        ArgumentNullException.ThrowIfNull(envelope);
        ct.ThrowIfCancellationRequested();
        var triggerId = TriggerId;

        if (!registry.TryGet(triggerId, out var spec) || spec.Domain != Domain)
            return KrptDispatchResult.Refuse(triggerId, string.Empty, KrptRefusalReason.UnknownTrigger,
                "NOT_A_NOTIFY_TRIGGER");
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
            string.IsNullOrEmpty(subject) ? "RECIPIENT_REFERENCE_MISSING"
            : string.IsNullOrEmpty(envelope.OrganizationId) ? "TENANT_MISSING"
            // Which system reported the notification is the whole weight of the record. Unsourced,
            // a REGULATORY entry cannot be told apart from one this process invented - and that is
            // the entry a firm would later rely on to show it had notified its regulator.
            : string.IsNullOrEmpty(envelope.SourceSystem) ? "SOURCE_SYSTEM_MISSING"
            : "NOTIFICATION_EVENT_RECORDED";
        var accepted = status == "NOTIFICATION_EVENT_RECORDED";
        var shape = KrptChainEvidence.DescribeShape(subject);

        await PublishAsync(envelope, accepted, status, shape, ct);

        if (!accepted)
            return KrptDispatchResult.Refuse(triggerId, envelope.CorrelationId,
                KrptRefusalReason.EvidenceMismatch, status);

        var detail = JsonSerializer.Serialize(new
        {
            status,
            domain = Domain,
            recipientReference = KrptPii.Reference(subject),
            referenceShape = shape,
            sourceSystem = envelope.SourceSystem,
            channelReferenceShapes = envelope.ExternalSystemReferences
                .Select(KrptChainEvidence.DescribeShape).ToArray(),
            notificationSentByHandler = false,
            recipientContactedByHandler = false,
            deliveryConfirmedByHandler = false,
            regulatorNotifiedByHandler = false,
            escalationRaisedByHandler = false,
            humanApprovalVerified = false,
        });
        AssertNoRawRecipient(detail, envelope);
        AssertDeliversNothing(detail, triggerId);
        KrptPii.AssertNoRawSubject(detail, envelope);
        KrptChainEvidence.AssertMakesNoAnchorClaim(detail, triggerId);
        return KrptDispatchResult.Ran(triggerId, envelope.CorrelationId) with { Detail = detail };
    }

    private async Task PublishAsync(KrptEnvelope envelope, bool accepted, string status,
        string shape, CancellationToken ct)
    {
        var audit = new KrptNotifyAudit(
            EventName(accepted ? "completed" : "refused"), envelope.CorrelationId, envelope.CausationId,
            TriggerId, envelope.OrganizationId ?? string.Empty,
            KrptPii.Reference(envelope.EntityId), shape, DateTimeOffset.UtcNow, status);
        var serialized = JsonSerializer.Serialize(audit);
        AssertNoRawRecipient(serialized, envelope);
        AssertDeliversNothing(serialized, TriggerId);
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
            throw new OperationCanceledException("Notification observation cancelled.", ct);
        }
        catch (OperationCanceledException) when (KrptAuditDelivery.IsBoundExpiry(deadline.Token, ct))
        {
            throw KrptAuditDelivery.Timeout("Notification audit delivery");
        }
        catch (Exception)
        {
            throw new InvalidOperationException("Notification audit delivery unconfirmed.");
        }
    }

    /// <summary>
    /// Fail-closed: throws when a raw recipient identifier survives into a payload. Only the
    /// <see cref="KrptPii.Reference"/> pseudonym may be emitted.
    ///
    /// This is the guard that gives the catalog's "respects data classification" effect. Every
    /// NOTIFY trigger is declared INTERNAL, so the shared PII guard never engages - but an address,
    /// a number and a device token are personal data regardless of how the envelope is labelled.
    /// </summary>
    public static void AssertNoRawRecipient(string? payload, KrptEnvelope envelope)
    {
        ArgumentNullException.ThrowIfNull(envelope);
        if (string.IsNullOrEmpty(payload))
        {
            return;
        }

        foreach (var (field, value) in Recipients(envelope))
        {
            if (value is { } subject && subject.Length >= KrptPii.MinimumSubjectLength &&
                payload.Contains(subject, StringComparison.Ordinal))
            {
                throw new InvalidOperationException(
                    $"Refusing to emit a notification audit for '{envelope.TriggerId}': the payload " +
                    $"contains the raw value of '{field}'. Publish KrptPii.Reference({field}) instead.");
            }
        }
    }

    /// <summary>
    /// Fail-closed: throws when a payload asserts a delivery this process did not perform, or a
    /// figure it did not measure. Rejecting <see cref="JsonValueKind.Number"/> outright matters
    /// because a recipient count is just a number, and a name-based guard would also match the
    /// digits inside a timestamp.
    /// </summary>
    public static void AssertDeliversNothing(string? payload, string triggerId)
    {
        if (string.IsNullOrEmpty(payload))
        {
            return;
        }

        using var document = JsonDocument.Parse(payload);
        Inspect(document.RootElement, triggerId);
    }

    private static readonly HashSet<string> NotifyMeasurementNames = new(StringComparer.OrdinalIgnoreCase)
    {
        "recipientcount", "attemptcount", "deliveryms", "retrycount", "queuedepth",
        "batchsize", "bouncecount", "latencyms", "sentcount",
    };

    private static readonly HashSet<string> NotifyDeliveryNames = new(StringComparer.OrdinalIgnoreCase)
    {
        "sent", "delivered", "notified", "acknowledged", "received", "regulatornotified",
        "deliveryconfirmed", "bounced", "read", "opened", "dispatched", "transmitted",
        "recipientreached", "escalated",
    };

    private static void Inspect(JsonElement element, string triggerId)
    {
        switch (element.ValueKind)
        {
            case JsonValueKind.Number:
                throw new InvalidOperationException(
                    $"Refusing to emit a notification record for '{triggerId}': the payload carries a " +
                    "numeric value. Nothing in the envelope substantiates a recipient count, a " +
                    "delivery time or a retry tally, so none may be republished as KoreNet's own.");
            case JsonValueKind.Object:
                foreach (var property in element.EnumerateObject())
                {
                    if (NotifyDeliveryNames.Contains(property.Name))
                    {
                        throw new InvalidOperationException(
                            $"Refusing to emit a notification record for '{triggerId}': the payload " +
                            $"names '{property.Name}', which asserts a delivery nothing in this path " +
                            "performed. KRPT.NOTIFY.REGULATORY runs under HUMAN_APPROVAL, and a " +
                            "record of a regulator having been notified could later be relied on as " +
                            "the notification itself.");
                    }

                    if (NotifyMeasurementNames.Contains(property.Name))
                    {
                        throw new InvalidOperationException(
                            $"Refusing to emit a notification record for '{triggerId}': the payload " +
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

    private static IEnumerable<(string Field, string? Value)> Recipients(KrptEnvelope envelope) =>
    [
        (nameof(envelope.EntityId), envelope.EntityId),
        (nameof(envelope.ActorId), envelope.ActorId),
    ];

    /// <summary>`KRPT.NOTIFY.REGULATORY` -> `krpt.notify.regulatory.completed`.</summary>
    private string EventName(string outcome) =>
        string.Concat("krpt.notify.", TriggerId.AsSpan("KRPT.NOTIFY.".Length), ".", outcome)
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
