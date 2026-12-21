using System.Text.Json;

namespace KoreNet.Common.Krpt;

public sealed record KrptDebtAudit(
    string EventType, string CorrelationId, string? CausationId, string TriggerId,
    string OrganizationId, string DebtReference, string ReferenceShape,
    DateTimeOffset TimestampUtc, string Status);

public interface IKrptDebtAuditSink
{
    Task PublishAsync(KrptDebtAudit audit, CancellationToken ct);
}

/// <summary>
/// Shared behaviour for the DEBT domain. Abstract so it declares no canonical identity; each
/// trigger gets a concrete handler in KrptDebtTriggerHandlers.
///
/// A debt is an obligation between two parties, and this domain's strongest verbs move real money:
/// SETTLEMENT.EXECUTE is a CONTROLLED_EXECUTION command, SETTLEMENT.APPROVE is a HUMAN_APPROVAL
/// approval, and DISCHARGE extinguishes the obligation outright. KoreNet.Common is a leaf project
/// with no ledger, no creditor register and no RPC, so a handler here can neither settle a debt nor
/// discharge one. Each accepts only <see cref="KrptExecutionMode.Validate"/> and records that a
/// debt event was reported by something else.
///
/// VERIFY, CLASSIFY and MATCH are the misleading ones: all three read as findings this process
/// made. It made none, so results carry the corresponding verified flags false. Every figure is
/// refused outright - a debt payload that carried a principal, an interest figure or an
/// outstanding balance would republish somebody else's arithmetic as KoreNet's own.
/// </summary>
public abstract class KrptDebtHandlerBase(
    KrptTriggerRegistry registry, IKrptDebtAuditSink auditSink) : IKrptTriggerHandler
{
    public const string Domain = "DEBT";

    public abstract string TriggerId { get; }

    public async Task<KrptDispatchResult> HandleAsync(KrptEnvelope envelope, CancellationToken ct = default)
    {
        ArgumentNullException.ThrowIfNull(envelope);
        ct.ThrowIfCancellationRequested();
        var triggerId = TriggerId;

        if (!registry.TryGet(triggerId, out var spec) || spec.Domain != Domain)
            return KrptDispatchResult.Refuse(triggerId, string.Empty, KrptRefusalReason.UnknownTrigger,
                "NOT_A_DEBT_TRIGGER");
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

        var debt = envelope.EntityId;
        var status =
            string.IsNullOrEmpty(debt) ? "DEBT_REFERENCE_MISSING"
            : string.IsNullOrEmpty(envelope.OrganizationId) ? "TENANT_MISSING"
            // Recording a debt as settled or discharged is a claim about someone's liability; an
            // unsourced claim cannot be told apart from one this process invented.
            : string.IsNullOrEmpty(envelope.SourceSystem) ? "SOURCE_SYSTEM_MISSING"
            : "DEBT_EVENT_RECORDED";
        var accepted = status == "DEBT_EVENT_RECORDED";
        var shape = KrptChainEvidence.DescribeShape(debt);

        await PublishAsync(envelope, accepted, status, shape, ct);

        if (!accepted)
            return KrptDispatchResult.Refuse(triggerId, envelope.CorrelationId,
                KrptRefusalReason.EvidenceMismatch, status);

        var detail = JsonSerializer.Serialize(new
        {
            status,
            domain = Domain,
            debtReference = KrptPii.Reference(debt),
            referenceShape = shape,
            sourceSystem = envelope.SourceSystem,
            externalReferenceShapes = envelope.ExternalSystemReferences
                .Select(KrptChainEvidence.DescribeShape).ToArray(),
            debtVerified = false,
            debtClassifiedByHandler = false,
            counterpartyMatched = false,
            settlementProposedByHandler = false,
            settlementApprovedByHandler = false,
            settlementExecutedByHandler = false,
            debtDischargedByHandler = false,
            obligationExtinguished = false,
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
        var audit = new KrptDebtAudit(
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
            throw new OperationCanceledException("Debt observation cancelled.", ct);
        }
        catch (OperationCanceledException) when (KrptAuditDelivery.IsBoundExpiry(deadline.Token, ct))
        {
            throw KrptAuditDelivery.Timeout("Debt audit delivery");
        }
        catch (Exception)
        {
            throw new InvalidOperationException("Debt audit delivery unconfirmed.");
        }
    }

    /// <summary>
    /// Fail-closed: throws when a raw debtor or creditor identifier survives into a payload. A debt
    /// subject is a named party, so only the <see cref="KrptPii.Reference"/> pseudonym may be
    /// emitted.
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
                    $"Refusing to emit a debt audit for '{envelope.TriggerId}': the payload contains " +
                    $"the raw value of '{field}'. Publish KrptPii.Reference({field}) instead.");
            }
        }
    }

    /// <summary>
    /// Fail-closed: throws when a payload carries a figure this handler did not compute. Rejecting
    /// <see cref="JsonValueKind.Number"/> outright matters because a digit-matching regex also
    /// matches the digits inside a timestamp.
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

    private static readonly HashSet<string> ComputedFactNames = new(StringComparer.OrdinalIgnoreCase)
    {
        "principal", "interest", "outstandingbalance", "settlementamount", "writeoffamount",
        "arrears", "accruedinterest", "payoffamount", "instalment", "installment",
    };

    private static void Inspect(JsonElement element, string triggerId)
    {
        switch (element.ValueKind)
        {
            case JsonValueKind.Number:
                throw new InvalidOperationException(
                    $"Refusing to emit a debt record for '{triggerId}': the payload carries a numeric " +
                    "value. Nothing in the envelope substantiates a debt figure, so no principal, " +
                    "interest, balance or settlement amount may be republished as KoreNet's own.");
            case JsonValueKind.Object:
                foreach (var property in element.EnumerateObject())
                {
                    if (ComputedFactNames.Contains(property.Name))
                    {
                        throw new InvalidOperationException(
                            $"Refusing to emit a debt record for '{triggerId}': the payload names " +
                            $"'{property.Name}', which asserts an amount owed that this handler has not " +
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

    /// <summary>`KRPT.DEBT.SETTLEMENT.EXECUTE` -> `krpt.debt.settlement.execute.completed`.</summary>
    private string EventName(string outcome) =>
        string.Concat("krpt.debt.", TriggerId.AsSpan("KRPT.DEBT.".Length), ".", outcome).ToLowerInvariant();

    private static bool MatchesSpec(KrptEnvelope envelope, KrptTriggerSpec spec) =>
        envelope.Domain == spec.Domain &&
        envelope.Kind == spec.Kind &&
        envelope.Risk == spec.Risk &&
        envelope.Authorization == spec.Authorization &&
        envelope.Boundary == spec.Boundary &&
        envelope.AuditClassification == spec.AuditClassification &&
        envelope.DataClassification == spec.DataClassification;
}
