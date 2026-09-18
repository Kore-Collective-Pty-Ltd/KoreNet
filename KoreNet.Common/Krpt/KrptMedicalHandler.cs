using System.Text.Json;

namespace KoreNet.Common.Krpt;

public sealed record KrptMedicalAudit(
    string EventType, string CorrelationId, string? CausationId, string TriggerId,
    string OrganizationId, string SubjectReference, string ReferenceShape,
    DateTimeOffset TimestampUtc, string Status);

public interface IKrptMedicalAuditSink
{
    Task PublishAsync(KrptMedicalAudit audit, CancellationToken ct);
}

/// <summary>
/// Shared behaviour for the MEDICAL domain - "L.I.F.E. medical coverage, authorization, claims and
/// payment". Abstract so it declares no canonical identity; each trigger gets a concrete handler in
/// KrptMedicalTriggerHandlers.
///
/// MEDICAL is the only domain in the catalog classified SENSITIVE_HEALTH, and all six of its
/// triggers carry it. That matters concretely rather than decoratively:
/// <see cref="KrptPii.IsPiiClassified"/> compares dataClassification to the literal "PII", so the
/// shared detector does NOT engage here - the strictest class in the catalog is the one the shared
/// guard is blind to. <see cref="AssertNoRawSubject"/> below is therefore the only thing standing
/// between a patient identifier and the event stream, and it is written to be exactly that.
///
/// The second rule is particular to health data. An audit trail for a medical payment must not
/// itself become a medical record: recording which procedure was authorized, or which condition a
/// claim was for, would put clinical detail into a bus topic that exists to prove a workflow ran.
/// <see cref="AssertRecordsNoClinicalDetail"/> refuses any payload naming clinical content, any
/// adjudication outcome, and every numeric value - a claim amount is as identifying as a diagnosis
/// once it is attached to a person, and nothing here measured one.
///
/// KoreNet.Common is a leaf project with no claims engine, no benefits store and no payment rail,
/// so nothing verifies coverage, grants an authorization, adjudicates a claim or pays a provider.
/// PAYMENT is a CONTROLLED_EXECUTION command under MAKER_CHECKER and refuses the mode it declares;
/// RECONCILIATION accepts RECONCILE, its own read-only mode; the rest accept VALIDATE.
/// </summary>
public abstract class KrptMedicalHandlerBase(
    KrptTriggerRegistry registry, IKrptMedicalAuditSink auditSink) : IKrptTriggerHandler
{
    public const string Domain = "MEDICAL";

    public abstract string TriggerId { get; }

    /// <summary>Read-only by construction; RECONCILIATION overrides it for its own read-only mode.</summary>
    protected virtual KrptExecutionMode AcceptedMode => KrptExecutionMode.Validate;

    public async Task<KrptDispatchResult> HandleAsync(KrptEnvelope envelope, CancellationToken ct = default)
    {
        ArgumentNullException.ThrowIfNull(envelope);
        ct.ThrowIfCancellationRequested();
        var triggerId = TriggerId;

        if (!registry.TryGet(triggerId, out var spec) || spec.Domain != Domain)
            return KrptDispatchResult.Refuse(triggerId, string.Empty, KrptRefusalReason.UnknownTrigger,
                "NOT_A_MEDICAL_TRIGGER");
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
            // Which scheme or claims system reported the step is the whole weight of the record.
            // Unsourced, an AUTHORIZATION entry cannot be told apart from one this process invented
            // - and a member later refused treatment would be arguing against that entry.
            : string.IsNullOrEmpty(envelope.SourceSystem) ? "SOURCE_SYSTEM_MISSING"
            : "MEDICAL_EVENT_RECORDED";
        var accepted = status == "MEDICAL_EVENT_RECORDED";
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
            identityVerifiedByHandler = false,
            coverageConfirmedByHandler = false,
            authorizationGrantedByHandler = false,
            claimAdjudicatedByHandler = false,
            paymentExecutedByHandler = false,
            reconciliationPerformedByHandler = false,
            clinicalDetailRecordedByHandler = false,
            makerCheckerVerified = false,
        });
        AssertNoRawSubject(detail, envelope);
        AssertRecordsNoClinicalDetail(detail, triggerId);
        KrptPii.AssertNoRawSubject(detail, envelope);
        KrptChainEvidence.AssertMakesNoAnchorClaim(detail, triggerId);
        return KrptDispatchResult.Ran(triggerId, envelope.CorrelationId) with { Detail = detail };
    }

    private async Task PublishAsync(KrptEnvelope envelope, bool accepted, string status,
        string shape, CancellationToken ct)
    {
        var audit = new KrptMedicalAudit(
            EventName(accepted ? "completed" : "refused"), envelope.CorrelationId, envelope.CausationId,
            TriggerId, envelope.OrganizationId ?? string.Empty,
            KrptPii.Reference(envelope.EntityId), shape, DateTimeOffset.UtcNow, status);
        var serialized = JsonSerializer.Serialize(audit);
        AssertNoRawSubject(serialized, envelope);
        AssertRecordsNoClinicalDetail(serialized, TriggerId);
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
            throw new OperationCanceledException("Medical observation cancelled.", ct);
        }
        catch (OperationCanceledException) when (KrptAuditDelivery.IsBoundExpiry(deadline.Token, ct))
        {
            throw KrptAuditDelivery.Timeout("Medical audit delivery");
        }
        catch (Exception)
        {
            throw new InvalidOperationException("Medical audit delivery unconfirmed.");
        }
    }

    /// <summary>
    /// Fail-closed: throws when a raw patient identifier survives into a payload. Only the
    /// <see cref="KrptPii.Reference"/> pseudonym may be emitted.
    ///
    /// This guard is load-bearing rather than belt-and-braces. Every MEDICAL trigger is
    /// dataClassification SENSITIVE_HEALTH, and <see cref="KrptPii.IsPiiClassified"/> tests for the
    /// literal "PII", so the shared detector returns without inspecting anything. KoreId is checked
    /// alongside EntityId and ActorId because in a health record the sovereign identity is the link
    /// that turns an event into a disclosure.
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
                    $"Refusing to emit a medical audit for '{envelope.TriggerId}': the payload " +
                    $"contains the raw value of '{field}'. Publish KrptPii.Reference({field}) instead.");
            }
        }
    }

    /// <summary>
    /// Fail-closed: throws when a payload carries clinical content, asserts an adjudication outcome
    /// this process did not decide, or carries any figure at all.
    ///
    /// The clinical rule is the one specific to this domain. These events exist to prove a workflow
    /// ran; naming the procedure authorized or the condition claimed for would turn the audit trail
    /// into a medical record held in a bus topic. The numeric rule follows from the same reasoning:
    /// attached to a person, a claim amount is itself disclosing, and nothing here measured one.
    /// </summary>
    public static void AssertRecordsNoClinicalDetail(string? payload, string triggerId)
    {
        if (string.IsNullOrEmpty(payload))
        {
            return;
        }

        using var document = JsonDocument.Parse(payload);
        Inspect(document.RootElement, triggerId);
    }

    private static readonly HashSet<string> ClinicalNames = new(StringComparer.OrdinalIgnoreCase)
    {
        "diagnosis", "diagnosiscode", "icd", "icd10", "cpt", "procedure", "procedurecode",
        "condition", "treatment", "medication", "prescription", "symptom", "allergy",
        "clinicalnotes", "providernotes", "labresult", "testresult", "bloodtype", "disability",
    };

    private static readonly HashSet<string> MedicalOutcomeNames = new(StringComparer.OrdinalIgnoreCase)
    {
        "approved", "denied", "rejected", "authorized", "authorised", "covered",
        "eligible", "ineligible", "adjudicated", "paid", "reimbursed", "settled",
        "reconciled", "matched", "verified", "validated",
    };

    private static readonly HashSet<string> MedicalMeasurementNames = new(StringComparer.OrdinalIgnoreCase)
    {
        "claimamount", "paidamount", "amount", "balance", "copay", "deductible",
        "coinsurance", "premium", "benefitlimit", "coveragelimit",
    };

    private static void Inspect(JsonElement element, string triggerId)
    {
        switch (element.ValueKind)
        {
            case JsonValueKind.Number:
                throw new InvalidOperationException(
                    $"Refusing to emit a medical record for '{triggerId}': the payload carries a " +
                    "numeric value. Attached to a patient a figure is itself disclosing, and " +
                    "nothing in the envelope substantiates a claim amount, a copay or a limit.");
            case JsonValueKind.Object:
                foreach (var property in element.EnumerateObject())
                {
                    if (ClinicalNames.Contains(property.Name))
                    {
                        throw new InvalidOperationException(
                            $"Refusing to emit a medical record for '{triggerId}': the payload " +
                            $"names '{property.Name}', which is clinical detail. These events prove " +
                            "a workflow ran; carrying a diagnosis, procedure or result would make " +
                            "the audit trail itself a medical record.");
                    }

                    if (MedicalOutcomeNames.Contains(property.Name))
                    {
                        throw new InvalidOperationException(
                            $"Refusing to emit a medical record for '{triggerId}': the payload " +
                            $"names '{property.Name}', which asserts an adjudication outcome " +
                            "nothing in this path decided. KRPT.MEDICAL.PAYMENT is a " +
                            "CONTROLLED_EXECUTION command under MAKER_CHECKER, and a recorded " +
                            "approval is what a member would later be refused treatment against.");
                    }

                    if (MedicalMeasurementNames.Contains(property.Name))
                    {
                        throw new InvalidOperationException(
                            $"Refusing to emit a medical record for '{triggerId}': the payload " +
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
        (nameof(envelope.KoreId), envelope.KoreId),
    ];

    /// <summary>`KRPT.MEDICAL.CLAIM` -> `krpt.medical.claim.completed`.</summary>
    private string EventName(string outcome) =>
        string.Concat("krpt.medical.", TriggerId.AsSpan("KRPT.MEDICAL.".Length), ".", outcome)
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
