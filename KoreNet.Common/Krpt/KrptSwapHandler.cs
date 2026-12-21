using System.Text.Json;

namespace KoreNet.Common.Krpt;

public sealed record KrptSwapAudit(
    string EventType, string CorrelationId, string? CausationId, string TriggerId,
    string OrganizationId, string SubjectReference, string ReferenceShape,
    DateTimeOffset TimestampUtc, string Status);

public interface IKrptSwapAuditSink
{
    Task PublishAsync(KrptSwapAudit audit, CancellationToken ct);
}

/// <summary>
/// Shared behaviour for the SWAP domain. Abstract so it declares no canonical identity; each
/// trigger gets a concrete handler in KrptSwapTriggerHandlers.
///
/// This is the most dangerous family in the catalog to get wrong. The domain is a SAGA at
/// CRITICAL risk under MAKER_CHECKER: EXECUTE and SETTLE are CONTROLLED_EXECUTION, AUTHORIZE and
/// REVERSE are HUMAN_APPROVAL, and REVERSE is a COMPENSATION that unwinds a swap already done.
/// KoreNet.Common is a leaf project with no venue, no liquidity pool, no custody and no RPC, so a
/// handler here swaps nothing and reverses nothing. Each accepts only
/// <see cref="KrptExecutionMode.Validate"/> and records that a swap event was reported elsewhere.
///
/// RISK_CHECK is the single trigger whose declared mode is already VALIDATE, and it is the only
/// one this handler answers in its own declared mode. The other seven refuse theirs.
///
/// The domain-specific hazard is a fabricated verdict. The catalog lists sanctions, jurisdiction
/// and counterparty checks as part of this domain, so a payload asserting one was cleared is the
/// exact shape of a compliance claim nothing here performed - refused outright, not pseudonymised.
/// </summary>
public abstract class KrptSwapHandlerBase(
    KrptTriggerRegistry registry, IKrptSwapAuditSink auditSink) : IKrptTriggerHandler
{
    public const string Domain = "SWAP";

    public abstract string TriggerId { get; }

    public async Task<KrptDispatchResult> HandleAsync(KrptEnvelope envelope, CancellationToken ct = default)
    {
        ArgumentNullException.ThrowIfNull(envelope);
        ct.ThrowIfCancellationRequested();
        var triggerId = TriggerId;

        if (!registry.TryGet(triggerId, out var spec) || spec.Domain != Domain)
            return KrptDispatchResult.Refuse(triggerId, string.Empty, KrptRefusalReason.UnknownTrigger,
                "NOT_A_SWAP_TRIGGER");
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
            // Reporting a swap authorized, executed or reversed is a claim that value moved between
            // counterparties; an unsourced claim cannot be told apart from one this process invented.
            : string.IsNullOrEmpty(envelope.SourceSystem) ? "SOURCE_SYSTEM_MISSING"
            : "SWAP_EVENT_RECORDED";
        var accepted = status == "SWAP_EVENT_RECORDED";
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
            quoteProducedByHandler = false,
            riskCheckPerformedByHandler = false,
            approvalGrantedByHandler = false,
            swapExecutedByHandler = false,
            settlementPerformedByHandler = false,
            reversalPerformedByHandler = false,
            sanctionsScreenedByHandler = false,
            jurisdictionVerifiedByHandler = false,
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
        var audit = new KrptSwapAudit(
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
            throw new OperationCanceledException("Swap observation cancelled.", ct);
        }
        catch (OperationCanceledException) when (KrptAuditDelivery.IsBoundExpiry(deadline.Token, ct))
        {
            throw KrptAuditDelivery.Timeout("Swap audit delivery");
        }
        catch (Exception)
        {
            throw new InvalidOperationException("Swap audit delivery unconfirmed.");
        }
    }

    /// <summary>
    /// Fail-closed: throws when a raw counterparty or approver identifier survives into a payload.
    /// Only the <see cref="KrptPii.Reference"/> pseudonym may be emitted. AUTHORIZE and REVERSE are
    /// HUMAN_APPROVAL triggers, so the actor is a named person.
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
                    $"Refusing to emit a swap audit for '{envelope.TriggerId}': the payload contains " +
                    $"the raw value of '{field}'. Publish KrptPii.Reference({field}) instead.");
            }
        }
    }

    /// <summary>
    /// Fail-closed: throws when a payload carries a swap figure this handler did not compute, or a
    /// compliance verdict nothing here reached. Rejecting <see cref="JsonValueKind.Number"/>
    /// outright matters because a digit-matching regex also matches the digits inside a timestamp -
    /// and a slippage tolerance is just a number.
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

    private static readonly HashSet<string> SwapMeasurementNames = new(StringComparer.OrdinalIgnoreCase)
    {
        "slippage", "fee", "rate", "price", "amount", "notional", "quantity",
        "limit", "liquidity", "spread", "settlementamount", "quotedamount",
    };

    private static readonly HashSet<string> ComplianceVerdictNames = new(StringComparer.OrdinalIgnoreCase)
    {
        "sanctionscleared", "sanctionsstatus", "sanctionsmatch", "jurisdictionapproved",
        "jurisdictionstatus", "screeningresult", "kycstatus", "amlstatus",
        "counterpartyapproved", "counterpartyrating", "marketstatus",
    };

    private static void Inspect(JsonElement element, string triggerId)
    {
        switch (element.ValueKind)
        {
            case JsonValueKind.Number:
                throw new InvalidOperationException(
                    $"Refusing to emit a swap record for '{triggerId}': the payload carries a numeric " +
                    "value. Nothing in the envelope substantiates a rate, a fee or a slippage " +
                    "tolerance, so none may be republished as KoreNet's own.");
            case JsonValueKind.Object:
                foreach (var property in element.EnumerateObject())
                {
                    if (ComplianceVerdictNames.Contains(property.Name))
                    {
                        throw new InvalidOperationException(
                            $"Refusing to emit a swap record for '{triggerId}': the payload names " +
                            $"'{property.Name}', which asserts a sanctions, jurisdiction or counterparty " +
                            "verdict nothing in this path reached. Record that a check was reported, and " +
                            "by which source system.");
                    }

                    if (SwapMeasurementNames.Contains(property.Name))
                    {
                        throw new InvalidOperationException(
                            $"Refusing to emit a swap record for '{triggerId}': the payload names " +
                            $"'{property.Name}', which asserts a swap measurement this handler has not " +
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

    /// <summary>`KRPT.SWAP.RISK_CHECK` -> `krpt.swap.risk_check.completed`.</summary>
    private string EventName(string outcome) =>
        string.Concat("krpt.swap.", TriggerId.AsSpan("KRPT.SWAP.".Length), ".", outcome).ToLowerInvariant();

    private static bool MatchesSpec(KrptEnvelope envelope, KrptTriggerSpec spec) =>
        envelope.Domain == spec.Domain &&
        envelope.Kind == spec.Kind &&
        envelope.Risk == spec.Risk &&
        envelope.Authorization == spec.Authorization &&
        envelope.Boundary == spec.Boundary &&
        envelope.AuditClassification == spec.AuditClassification &&
        envelope.DataClassification == spec.DataClassification;
}
