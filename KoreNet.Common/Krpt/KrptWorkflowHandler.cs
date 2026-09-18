using System.Text.Json;

namespace KoreNet.Common.Krpt;

public sealed record KrptWorkflowAudit(
    string EventType, string CorrelationId, string? CausationId, string TriggerId,
    string OrganizationId, string SubjectReference, string ReferenceShape,
    DateTimeOffset TimestampUtc, string Status);

public interface IKrptWorkflowAuditSink
{
    Task PublishAsync(KrptWorkflowAudit audit, CancellationToken ct);
}

/// <summary>
/// Shared behaviour for the L.A.U.R.A. workflow orchestration domain. Abstract so it declares no
/// canonical identity; each trigger gets a concrete handler in KrptWorkflowTriggerHandlers.
///
/// Seven of the eight declare VALIDATE and accept it - the mode is read-only, so accepting it
/// asserts nothing. WORKFLOW_APPROVAL is the exception: it declares APPROVAL_REQUIRED at HIGH
/// under HUMAN_APPROVAL, and refuses that mode, because a handler that ran on it would be the
/// approval rather than a record of one. The single rule "accept VALIDATE" covers both cases.
///
/// The domain-specific hazard is a granted approval. A workflow record stating that an approval
/// was given, a step completed or a notification was delivered is the artefact a later reader
/// treats as the event itself - and nothing in this path approves, advances or delivers anything.
/// This is the same shape as the GOV authority claim, and it is refused the same way.
/// </summary>
public abstract class KrptWorkflowHandlerBase(
    KrptTriggerRegistry registry, IKrptWorkflowAuditSink auditSink) : IKrptTriggerHandler
{
    public const string Domain = "LAURA";

    public abstract string TriggerId { get; }

    public async Task<KrptDispatchResult> HandleAsync(KrptEnvelope envelope, CancellationToken ct = default)
    {
        ArgumentNullException.ThrowIfNull(envelope);
        ct.ThrowIfCancellationRequested();
        var triggerId = TriggerId;

        if (!registry.TryGet(triggerId, out var spec) || spec.Domain != Domain)
            return KrptDispatchResult.Refuse(triggerId, string.Empty, KrptRefusalReason.UnknownTrigger,
                "NOT_A_LAURA_TRIGGER");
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
            // Which orchestrator observed the step is the whole of its weight; unsourced, an
            // approval record cannot be told apart from one this process invented.
            : string.IsNullOrEmpty(envelope.SourceSystem) ? "SOURCE_SYSTEM_MISSING"
            : "WORKFLOW_EVENT_RECORDED";
        var accepted = status == "WORKFLOW_EVENT_RECORDED";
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
            workflowAdvancedByHandler = false,
            approvalGrantedByHandler = false,
            notificationDeliveredByHandler = false,
            escalationRaisedByHandler = false,
            humanApprovalVerified = false,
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
        var audit = new KrptWorkflowAudit(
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
            throw new OperationCanceledException("Workflow observation cancelled.", ct);
        }
        catch (OperationCanceledException) when (KrptAuditDelivery.IsBoundExpiry(deadline.Token, ct))
        {
            throw KrptAuditDelivery.Timeout("Workflow audit delivery");
        }
        catch (Exception)
        {
            throw new InvalidOperationException("Workflow audit delivery unconfirmed.");
        }
    }

    /// <summary>
    /// Fail-closed: throws when a raw approver or requester identifier survives into a payload.
    /// Only the <see cref="KrptPii.Reference"/> pseudonym may be emitted.
    ///
    /// Separate from <see cref="KrptPii.AssertNoRawSubject"/>, which engages only for
    /// dataClassification PII; this domain is INTERNAL, yet naming who approved a workflow step
    /// is exactly the detail an approval record should not casually disclose.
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
                    $"Refusing to emit a workflow audit for '{envelope.TriggerId}': the payload " +
                    $"contains the raw value of '{field}'. Publish KrptPii.Reference({field}) instead.");
            }
        }
    }

    /// <summary>
    /// Fail-closed: throws when a payload asserts an approval or delivery this process did not
    /// perform, or a figure it did not measure. Rejecting <see cref="JsonValueKind.Number"/>
    /// outright matters because a digit-matching regex also matches the digits inside a timestamp
    /// - and a step count is just a number.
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

    private static readonly HashSet<string> WorkflowMeasurementNames = new(StringComparer.OrdinalIgnoreCase)
    {
        "stepcount", "durationms", "retrycount", "elapsedseconds", "pendingcount",
        "recipientcount", "attemptcount", "waitseconds", "slaremaining",
    };

    private static readonly HashSet<string> WorkflowClaimNames = new(StringComparer.OrdinalIgnoreCase)
    {
        "approvalgranted", "approved", "rejected", "workflowcompleted", "stepcompleted",
        "notificationdelivered", "delivered", "escalated", "acknowledged", "workflowadvanced",
        "waitsatisfied", "approverdecision",
    };

    private static void Inspect(JsonElement element, string triggerId)
    {
        switch (element.ValueKind)
        {
            case JsonValueKind.Number:
                throw new InvalidOperationException(
                    $"Refusing to emit a workflow record for '{triggerId}': the payload carries a " +
                    "numeric value. Nothing in the envelope substantiates a step count, an elapsed " +
                    "duration or a retry tally, so none may be republished as KoreNet's own.");
            case JsonValueKind.Object:
                foreach (var property in element.EnumerateObject())
                {
                    if (WorkflowClaimNames.Contains(property.Name))
                    {
                        throw new InvalidOperationException(
                            $"Refusing to emit a workflow record for '{triggerId}': the payload names " +
                            $"'{property.Name}', which asserts an approval, an advance or a delivery " +
                            "nothing in this path performed. KRPT.LAURA.WORKFLOW_APPROVAL runs under " +
                            "HUMAN_APPROVAL, and a record of a granted approval could later be read " +
                            "as the approval itself.");
                    }

                    if (WorkflowMeasurementNames.Contains(property.Name))
                    {
                        throw new InvalidOperationException(
                            $"Refusing to emit a workflow record for '{triggerId}': the payload names " +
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

    /// <summary>`KRPT.LAURA.WORKFLOW_START` -> `krpt.laura.workflow_start.completed`.</summary>
    private string EventName(string outcome) =>
        string.Concat("krpt.laura.", TriggerId.AsSpan("KRPT.LAURA.".Length), ".", outcome)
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
