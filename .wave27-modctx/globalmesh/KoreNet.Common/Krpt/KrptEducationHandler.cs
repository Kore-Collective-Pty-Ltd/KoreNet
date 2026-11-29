using System.Text.Json;

namespace KoreNet.Common.Krpt;

public sealed record KrptEducationAudit(
    string EventType, string CorrelationId, string? CausationId, string TriggerId,
    string OrganizationId, string SubjectReference, string ReferenceShape,
    DateTimeOffset TimestampUtc, string Status);

public interface IKrptEducationAuditSink
{
    Task PublishAsync(KrptEducationAudit audit, CancellationToken ct);
}

/// <summary>
/// Shared behaviour for the EDUCATION domain - "L.I.F.E. education identity, enrolment, credentials
/// and grants". Abstract so it declares no canonical identity; each trigger gets a concrete handler
/// in KrptEducationTriggerHandlers.
///
/// Four of the six triggers declare VALIDATE and so accept the mode they declare; only GRANT
/// (APPROVAL_REQUIRED) and PAYMENT (CONTROLLED_EXECUTION at CRITICAL) refuse theirs. CREDENTIAL is
/// the one worth pausing on: its mode is VALIDATE, a read, yet its authorization is MAKER_CHECKER.
/// The catalog wants two people implicated in a credential step even though the step itself only
/// validates - because a credential record is what someone later presents as proof they hold a
/// qualification.
///
/// KoreNet.Common is a leaf project with no student register, no awarding body and no payment rail,
/// so nothing here verifies an identity, records an enrolment, issues a credential, approves a
/// grant or pays one.
///
/// <see cref="AssertAwardsNothing"/> refuses any payload naming an award outcome, any field
/// carrying academic content - a grade, a transcript, a qualification, an institution - and every
/// numeric value. The academic rule is the one specific to this domain: these events prove a
/// workflow step was reported, and carrying the record's substance would turn the event stream into
/// an academic transcript held outside the institution that issued it.
///
/// EDUCATION is dataClassification PII, so <see cref="KrptPii.AssertNoRawSubject"/> engages and
/// already covers KoreId, ActorId and EntityId. No family-local subject guard is defined; it would
/// duplicate the shared detector exactly.
/// </summary>
public abstract class KrptEducationHandlerBase(
    KrptTriggerRegistry registry, IKrptEducationAuditSink auditSink) : IKrptTriggerHandler
{
    public const string Domain = "EDUCATION";

    public abstract string TriggerId { get; }

    public async Task<KrptDispatchResult> HandleAsync(KrptEnvelope envelope, CancellationToken ct = default)
    {
        ArgumentNullException.ThrowIfNull(envelope);
        ct.ThrowIfCancellationRequested();
        var triggerId = TriggerId;

        if (!registry.TryGet(triggerId, out var spec) || spec.Domain != Domain)
            return KrptDispatchResult.Refuse(triggerId, string.Empty, KrptRefusalReason.UnknownTrigger,
                "NOT_AN_EDUCATION_TRIGGER");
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
            // Which institution's system reported the step is the whole weight of the record. An
            // unsourced CREDENTIAL entry cannot be told apart from one this process invented - and
            // that entry is what a graduate would later present as proof of a qualification.
            : string.IsNullOrEmpty(envelope.SourceSystem) ? "SOURCE_SYSTEM_MISSING"
            : "EDUCATION_EVENT_RECORDED";
        var accepted = status == "EDUCATION_EVENT_RECORDED";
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
            recordReferenceShapes = envelope.ExternalSystemReferences
                .Select(KrptChainEvidence.DescribeShape).ToArray(),
            identityVerifiedByHandler = false,
            enrolmentRecordedByHandler = false,
            credentialIssuedByHandler = false,
            verificationPerformedByHandler = false,
            grantApprovedByHandler = false,
            paymentExecutedByHandler = false,
            makerCheckerVerified = false,
        });
        AssertAwardsNothing(detail, triggerId);
        KrptPii.AssertNoRawSubject(detail, envelope);
        KrptChainEvidence.AssertMakesNoAnchorClaim(detail, triggerId);
        return KrptDispatchResult.Ran(triggerId, envelope.CorrelationId) with { Detail = detail };
    }

    private async Task PublishAsync(KrptEnvelope envelope, bool accepted, string status,
        string shape, CancellationToken ct)
    {
        var audit = new KrptEducationAudit(
            EventName(accepted ? "completed" : "refused"), envelope.CorrelationId, envelope.CausationId,
            TriggerId, envelope.OrganizationId ?? string.Empty,
            KrptPii.Reference(envelope.EntityId), shape, DateTimeOffset.UtcNow, status);
        var serialized = JsonSerializer.Serialize(audit);
        AssertAwardsNothing(serialized, TriggerId);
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
            throw new OperationCanceledException("Education observation cancelled.", ct);
        }
        catch (OperationCanceledException) when (KrptAuditDelivery.IsBoundExpiry(deadline.Token, ct))
        {
            throw KrptAuditDelivery.Timeout("Education audit delivery");
        }
        catch (Exception)
        {
            throw new InvalidOperationException("Education audit delivery unconfirmed.");
        }
    }

    /// <summary>
    /// Fail-closed: throws when a payload asserts an award outcome this process did not decide,
    /// carries academic content, or carries any figure at all.
    ///
    /// The academic rule is specific to this domain. A grade, a transcript line or a qualification
    /// is the substance of an educational record; publishing it here would put an academic record
    /// in a bus topic, outside the institution that issued it and beyond its correction.
    /// </summary>
    public static void AssertAwardsNothing(string? payload, string triggerId)
    {
        if (string.IsNullOrEmpty(payload))
        {
            return;
        }

        using var document = JsonDocument.Parse(payload);
        Inspect(document.RootElement, triggerId);
    }

    private static readonly HashSet<string> AcademicNames = new(StringComparer.OrdinalIgnoreCase)
    {
        "grade", "grades", "gpa", "transcript", "marks", "qualification", "degree",
        "diploma", "institution", "studentnumber", "coursecode", "modulecode",
        "dateofbirth", "fullname", "classification", "credits",
    };

    private static readonly HashSet<string> EducationOutcomeNames = new(StringComparer.OrdinalIgnoreCase)
    {
        "awarded", "conferred", "graduated", "enrolled", "credentialed", "granted",
        "approved", "rejected", "denied", "paid", "disbursed", "verified",
        "validated", "issued", "revoked", "withdrawn",
    };

    private static readonly HashSet<string> EducationMeasurementNames = new(StringComparer.OrdinalIgnoreCase)
    {
        "grantamount", "paymentamount", "amount", "balance", "fee", "tuition",
        "score", "percentage", "creditcount", "outstanding",
    };

    private static void Inspect(JsonElement element, string triggerId)
    {
        switch (element.ValueKind)
        {
            case JsonValueKind.Number:
                throw new InvalidOperationException(
                    $"Refusing to emit an education record for '{triggerId}': the payload carries " +
                    "a numeric value. Every figure in this domain is either a mark or a sum of " +
                    "money, and nothing in the envelope substantiates one.");
            case JsonValueKind.Object:
                foreach (var property in element.EnumerateObject())
                {
                    if (EducationOutcomeNames.Contains(property.Name))
                    {
                        throw new InvalidOperationException(
                            $"Refusing to emit an education record for '{triggerId}': the payload " +
                            $"names '{property.Name}', which asserts an outcome nothing in this " +
                            "path decided. KRPT.EDUCATION.CREDENTIAL carries MAKER_CHECKER even " +
                            "though its mode is a read, because a credential record is what someone " +
                            "later presents as proof of a qualification.");
                    }

                    if (AcademicNames.Contains(property.Name))
                    {
                        throw new InvalidOperationException(
                            $"Refusing to emit an education record for '{triggerId}': the payload " +
                            $"names '{property.Name}', which is academic content. These events " +
                            "prove a workflow step was reported; carrying a grade, transcript or " +
                            "qualification would put an academic record in a bus topic, outside " +
                            "the institution that issued it.");
                    }

                    if (EducationMeasurementNames.Contains(property.Name))
                    {
                        throw new InvalidOperationException(
                            $"Refusing to emit an education record for '{triggerId}': the payload " +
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

    /// <summary>`KRPT.EDUCATION.GRANT` -> `krpt.education.grant.completed`.</summary>
    private string EventName(string outcome) =>
        string.Concat("krpt.education.", TriggerId.AsSpan("KRPT.EDUCATION.".Length), ".", outcome)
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
