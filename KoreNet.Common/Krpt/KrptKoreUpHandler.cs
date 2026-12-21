using System.Text.Json;

namespace KoreNet.Common.Krpt;

public sealed record KrptKoreUpAudit(
    string EventType, string CorrelationId, string? CausationId, string TriggerId,
    string OrganizationId, string AccountReference, string ReferenceShape,
    DateTimeOffset TimestampUtc, string Status);

public interface IKrptKoreUpAuditSink
{
    Task PublishAsync(KrptKoreUpAudit audit, CancellationToken ct);
}

/// <summary>
/// Shared behaviour for the KOREUP domain. Abstract so it declares no canonical identity; each
/// trigger gets a concrete handler in KrptKoreUpTriggerHandlers.
///
/// KOREUP is a consumer-facing wallet: PAYMENT and PAYOUT are MAKER_CHECKER and APPROVAL_REQUIRED
/// at CRITICAL risk, REFUND is a COMPENSATION, and SUSPEND and RESTORE are commands over someone's
/// access to their own money. KoreNet.Common is a leaf project with no wallet ledger, no payment
/// rail and no RPC, so a handler here can neither pay, pay out, refund nor restore. Each accepts
/// only <see cref="KrptExecutionMode.Validate"/> and records that a wallet event was reported by
/// something else.
///
/// BALANCE_UPDATE is the sharpest edge in this domain. A payload carrying a figure would publish a
/// balance as KoreNet's own statement of what a person holds, which is a materially different claim
/// from "a balance was reported"; every numeric value is therefore refused outright.
/// </summary>
public abstract class KrptKoreUpHandlerBase(
    KrptTriggerRegistry registry, IKrptKoreUpAuditSink auditSink) : IKrptTriggerHandler
{
    public const string Domain = "KOREUP";

    public abstract string TriggerId { get; }

    public async Task<KrptDispatchResult> HandleAsync(KrptEnvelope envelope, CancellationToken ct = default)
    {
        ArgumentNullException.ThrowIfNull(envelope);
        ct.ThrowIfCancellationRequested();
        var triggerId = TriggerId;

        if (!registry.TryGet(triggerId, out var spec) || spec.Domain != Domain)
            return KrptDispatchResult.Refuse(triggerId, string.Empty, KrptRefusalReason.UnknownTrigger,
                "NOT_A_KOREUP_TRIGGER");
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

        var account = envelope.EntityId;
        var status =
            string.IsNullOrEmpty(account) ? "ACCOUNT_REFERENCE_MISSING"
            : string.IsNullOrEmpty(envelope.OrganizationId) ? "TENANT_MISSING"
            // Suspending a wallet or reporting a payout is a claim about a person's own money; an
            // unsourced claim cannot be told apart from one this process invented.
            : string.IsNullOrEmpty(envelope.SourceSystem) ? "SOURCE_SYSTEM_MISSING"
            : "KOREUP_EVENT_RECORDED";
        var accepted = status == "KOREUP_EVENT_RECORDED";
        var shape = KrptChainEvidence.DescribeShape(account);

        await PublishAsync(envelope, accepted, status, shape, ct);

        if (!accepted)
            return KrptDispatchResult.Refuse(triggerId, envelope.CorrelationId,
                KrptRefusalReason.EvidenceMismatch, status);

        var detail = JsonSerializer.Serialize(new
        {
            status,
            domain = Domain,
            accountReference = KrptPii.Reference(account),
            referenceShape = shape,
            sourceSystem = envelope.SourceSystem,
            externalReferenceShapes = envelope.ExternalSystemReferences
                .Select(KrptChainEvidence.DescribeShape).ToArray(),
            accountCreatedByHandler = false,
            identityBoundByHandler = false,
            balanceUpdatedByHandler = false,
            balanceVerified = false,
            paymentExecutedByHandler = false,
            payoutExecutedByHandler = false,
            refundIssuedByHandler = false,
            accountSuspendedByHandler = false,
            accountRestoredByHandler = false,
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
        var audit = new KrptKoreUpAudit(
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
            throw new OperationCanceledException("KoreUp observation cancelled.", ct);
        }
        catch (OperationCanceledException) when (KrptAuditDelivery.IsBoundExpiry(deadline.Token, ct))
        {
            throw KrptAuditDelivery.Timeout("KoreUp audit delivery");
        }
        catch (Exception)
        {
            throw new InvalidOperationException("KoreUp audit delivery unconfirmed.");
        }
    }

    /// <summary>
    /// Fail-closed: throws when a raw wallet-holder identifier survives into a payload. A KOREUP
    /// subject is a consumer, so only the <see cref="KrptPii.Reference"/> pseudonym may be emitted.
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
                    $"Refusing to emit a KoreUp audit for '{envelope.TriggerId}': the payload contains " +
                    $"the raw value of '{field}'. Publish KrptPii.Reference({field}) instead.");
            }
        }
    }

    /// <summary>
    /// Fail-closed: throws when a payload carries a figure this handler did not read. Rejecting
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

    private static readonly HashSet<string> LedgerFactNames = new(StringComparer.OrdinalIgnoreCase)
    {
        "balance", "availablebalance", "ledgerbalance", "amount", "payoutamount",
        "refundamount", "fee", "pendingamount", "settledamount",
    };

    private static void Inspect(JsonElement element, string triggerId)
    {
        switch (element.ValueKind)
        {
            case JsonValueKind.Number:
                throw new InvalidOperationException(
                    $"Refusing to emit a KoreUp record for '{triggerId}': the payload carries a numeric " +
                    "value. Nothing in the envelope substantiates a wallet figure, so no balance, " +
                    "amount or fee may be republished as KoreNet's own.");
            case JsonValueKind.Object:
                foreach (var property in element.EnumerateObject())
                {
                    if (LedgerFactNames.Contains(property.Name))
                    {
                        throw new InvalidOperationException(
                            $"Refusing to emit a KoreUp record for '{triggerId}': the payload names " +
                            $"'{property.Name}', which asserts a wallet figure this handler has not read. " +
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

    /// <summary>`KRPT.KOREUP.BALANCE_UPDATE` -> `krpt.koreup.balance_update.completed`.</summary>
    private string EventName(string outcome) =>
        string.Concat("krpt.koreup.", TriggerId.AsSpan("KRPT.KOREUP.".Length), ".", outcome)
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
