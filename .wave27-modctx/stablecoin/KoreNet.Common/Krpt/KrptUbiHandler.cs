using System.Text.Json;

namespace KoreNet.Common.Krpt;

public sealed record KrptUbiAudit(
    string EventType, string CorrelationId, string? CausationId, string TriggerId,
    string OrganizationId, string SubjectReference, string ReferenceShape,
    DateTimeOffset TimestampUtc, string Status);

public interface IKrptUbiAuditSink
{
    Task PublishAsync(KrptUbiAudit audit, CancellationToken ct);
}

/// <summary>
/// Shared behaviour for the UBI domain - "L.I.F.E. Universal Basic Income". Abstract so it declares
/// no canonical identity; each trigger gets a concrete handler in KrptUbiTriggerHandlers.
///
/// The domain's asymmetry is the thing worth noticing. SUSPEND and RESTORE are both COMMANDs at
/// HIGH risk, but SUSPEND is the ONLY trigger in the domain authorized OPERATOR while RESTORE
/// requires MAKER_CHECKER. One operator can stop a person's basic income; it takes two to start it
/// again. A recorded suspension is therefore the most consequential single-actor entry here, and
/// the one where "which system said so" matters most - which is why an unsourced envelope is
/// refused rather than recorded.
///
/// KoreNet.Common is a leaf project with no enrolment register, no entitlement store and no payment
/// rail, so nothing determines eligibility, approves an enrolment, pays anyone, suspends payments
/// or restores them. PAYMENT is CONTROLLED_EXECUTION at CRITICAL and refuses the mode it declares;
/// PAYMENT_RECONCILE accepts RECONCILE, its own read-only mode; the rest accept VALIDATE.
///
/// <see cref="AssertPaysNothing"/> refuses any payload naming a disbursement or entitlement
/// outcome, and every numeric value: in a basic-income record a figure is the recipient's income,
/// and nothing here measured one.
///
/// This domain is dataClassification PII, so <see cref="KrptPii.AssertNoRawSubject"/> engages and
/// already covers KoreId, ActorId and EntityId. No family-local subject guard is defined - it would
/// duplicate the shared detector exactly. Contrast MEDICAL, which is SENSITIVE_HEALTH and therefore
/// outside the shared detector's literal "PII" test.
/// </summary>
public abstract class KrptUbiHandlerBase(
    KrptTriggerRegistry registry, IKrptUbiAuditSink auditSink) : IKrptTriggerHandler
{
    public const string Domain = "UBI";

    public abstract string TriggerId { get; }

    /// <summary>Read-only by construction; PAYMENT_RECONCILE overrides it for its own read-only mode.</summary>
    protected virtual KrptExecutionMode AcceptedMode => KrptExecutionMode.Validate;

    public async Task<KrptDispatchResult> HandleAsync(KrptEnvelope envelope, CancellationToken ct = default)
    {
        ArgumentNullException.ThrowIfNull(envelope);
        ct.ThrowIfCancellationRequested();
        var triggerId = TriggerId;

        if (!registry.TryGet(triggerId, out var spec) || spec.Domain != Domain)
            return KrptDispatchResult.Refuse(triggerId, string.Empty, KrptRefusalReason.UnknownTrigger,
                "NOT_A_UBI_TRIGGER");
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
            // A SUSPEND entry that cannot say which system reported it is indistinguishable from
            // one this process invented - and a single operator is enough to produce it, while
            // undoing it needs two. Unsourced, it is refused.
            : string.IsNullOrEmpty(envelope.SourceSystem) ? "SOURCE_SYSTEM_MISSING"
            : "UBI_EVENT_RECORDED";
        var accepted = status == "UBI_EVENT_RECORDED";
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
            caseReferenceShapes = envelope.ExternalSystemReferences
                .Select(KrptChainEvidence.DescribeShape).ToArray(),
            eligibilityDeterminedByHandler = false,
            enrollmentApprovedByHandler = false,
            paymentExecutedByHandler = false,
            reconciliationPerformedByHandler = false,
            paymentsSuspendedByHandler = false,
            paymentsRestoredByHandler = false,
            makerCheckerVerified = false,
            operatorAuthorityVerified = false,
        });
        AssertPaysNothing(detail, triggerId);
        KrptPii.AssertNoRawSubject(detail, envelope);
        KrptChainEvidence.AssertMakesNoAnchorClaim(detail, triggerId);
        return KrptDispatchResult.Ran(triggerId, envelope.CorrelationId) with { Detail = detail };
    }

    private async Task PublishAsync(KrptEnvelope envelope, bool accepted, string status,
        string shape, CancellationToken ct)
    {
        var audit = new KrptUbiAudit(
            EventName(accepted ? "completed" : "refused"), envelope.CorrelationId, envelope.CausationId,
            TriggerId, envelope.OrganizationId ?? string.Empty,
            KrptPii.Reference(envelope.EntityId), shape, DateTimeOffset.UtcNow, status);
        var serialized = JsonSerializer.Serialize(audit);
        AssertPaysNothing(serialized, TriggerId);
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
            throw new OperationCanceledException("Basic income observation cancelled.", ct);
        }
        catch (OperationCanceledException) when (KrptAuditDelivery.IsBoundExpiry(deadline.Token, ct))
        {
            throw KrptAuditDelivery.Timeout("Basic income audit delivery");
        }
        catch (Exception)
        {
            throw new InvalidOperationException("Basic income audit delivery unconfirmed.");
        }
    }

    /// <summary>
    /// Fail-closed: throws when a payload asserts a disbursement or entitlement outcome this
    /// process did not decide, or carries any figure at all.
    ///
    /// The numeric rule is not incidental here. In a basic-income record a figure is the
    /// recipient's income - what they were paid, what they are owed, what was withheld - and
    /// publishing one this handler never measured would put a number on a person's livelihood that
    /// no system stands behind.
    /// </summary>
    public static void AssertPaysNothing(string? payload, string triggerId)
    {
        if (string.IsNullOrEmpty(payload))
        {
            return;
        }

        using var document = JsonDocument.Parse(payload);
        Inspect(document.RootElement, triggerId);
    }

    private static readonly HashSet<string> UbiMeasurementNames = new(StringComparer.OrdinalIgnoreCase)
    {
        "paymentamount", "grantamount", "amount", "balance", "stipend", "entitlement",
        "arrears", "installment", "instalment", "income", "shortfall", "withheldamount",
    };

    private static readonly HashSet<string> UbiOutcomeNames = new(StringComparer.OrdinalIgnoreCase)
    {
        "paid", "disbursed", "credited", "suspended", "restored", "reinstated",
        "enrolled", "approved", "rejected", "denied", "eligible", "ineligible",
        "reconciled", "matched", "settled", "withheld", "terminated",
    };

    private static void Inspect(JsonElement element, string triggerId)
    {
        switch (element.ValueKind)
        {
            case JsonValueKind.Number:
                throw new InvalidOperationException(
                    $"Refusing to emit a basic-income record for '{triggerId}': the payload carries " +
                    "a numeric value. In this domain a figure is the recipient's income, and " +
                    "nothing in the envelope substantiates an amount paid, owed or withheld.");
            case JsonValueKind.Object:
                foreach (var property in element.EnumerateObject())
                {
                    if (UbiOutcomeNames.Contains(property.Name))
                    {
                        throw new InvalidOperationException(
                            $"Refusing to emit a basic-income record for '{triggerId}': the payload " +
                            $"names '{property.Name}', which asserts an outcome nothing in this path " +
                            "decided. KRPT.UBI.SUSPEND is a COMMAND needing only OPERATOR authority " +
                            "- a recorded suspension is what stops payments to someone who depends " +
                            "on them, and RESTORE needs two people to undo it.");
                    }

                    if (UbiMeasurementNames.Contains(property.Name))
                    {
                        throw new InvalidOperationException(
                            $"Refusing to emit a basic-income record for '{triggerId}': the payload " +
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

    /// <summary>`KRPT.UBI.SUSPEND` -> `krpt.ubi.suspend.completed`.</summary>
    private string EventName(string outcome) =>
        string.Concat("krpt.ubi.", TriggerId.AsSpan("KRPT.UBI.".Length), ".", outcome)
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
