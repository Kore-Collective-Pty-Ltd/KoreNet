using System.Text.Json;
using System.Text.RegularExpressions;

namespace KoreNet.Common.Krpt;

public sealed record KrptPaymentAudit(
    string EventType, string CorrelationId, string? CausationId, string TriggerId,
    string OrganizationId, string PaymentReference, string ReferenceShape, string SourceSystem,
    DateTimeOffset TimestampUtc, string Status);

public interface IKrptPaymentAuditSink
{
    Task PublishAsync(KrptPaymentAudit audit, CancellationToken ct);
}

/// <summary>
/// Guards PAYMENT records against asserting that money moved, that a bank confirmed anything, or
/// that a payment settled.
///
/// The governing repository instruction is NO FAKE BANK CONFIRMATIONS. A KRPT handler has no bank
/// connector, no rail client and no settlement feed - KoreNet.Common is a leaf project - so it can
/// establish only that something was <em>reported</em>, never that it happened. Two rules are
/// enforced: no payload carries a figure (republishing the caller's amount would put it in
/// KoreNet's own voice), and no verification or execution flag may ever read true.
/// </summary>
public static partial class KrptPaymentEvidence
{
    /// <summary>Field names that assert a monetary figure. Refused in a payload.</summary>
    private static readonly string[] AmountClaimingNames =
    [
        "amount", "amounts", "value", "amountincents", "amount_in_cents", "instructedamount",
        "instructed_amount", "settlementamount", "settlement_amount", "debitamount", "debit_amount",
        "creditamount", "credit_amount", "fee", "fees", "charges", "balance", "quantity",
        "notional", "principal", "total", "totalamount", "total_amount",
    ];

    /// <summary>
    /// Non-assertions every accepted payment payload must carry. Absent is as bad as true: a
    /// consumer reading a payload without them has no statement either way about execution.
    /// </summary>
    public static readonly string[] RequiredNonAssertions =
    [
        "paymentExecutedByHandler", "fundsMovedByHandler", "bankConfirmationVerified",
        "settlementVerified", "financialStateChanged", "externalAuthorityVerified",
    ];

    [GeneratedRegex("^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$")]
    private static partial Regex UetrShape { get; }

    /// <summary>
    /// True when the value has the SHAPE of a SWIFT UETR. Shape is not proof: a locally generated
    /// UUID is indistinguishable from one a rail actually issued.
    /// </summary>
    public static bool LooksLikeUetr(string? value) => value is not null && UetrShape.IsMatch(value);

    public static string DescribeShape(string? value) =>
        LooksLikeUetr(value) ? "uetr-shaped-unverified" : KrptChainEvidence.DescribeShape(value);

    /// <summary>
    /// Fail-closed: throws when a payload names a monetary field or carries any number at all.
    /// The payload is parsed rather than pattern-matched because a timestamp's own digits match
    /// every reasonable numeric regex, which would make the check unusable and then optional.
    /// </summary>
    public static void AssertMakesNoAmountClaim(string? payload, string triggerId)
    {
        if (string.IsNullOrEmpty(payload))
        {
            return;
        }

        foreach (var name in AmountClaimingNames)
        {
            if (payload.Contains($"\"{name}\"", StringComparison.OrdinalIgnoreCase))
            {
                throw new InvalidOperationException(
                    $"Refusing to emit a payment record for '{triggerId}': the payload names " +
                    $"'{name}', which asserts a monetary figure this handler has not verified. " +
                    "Record that a payment event was reported and by which source system instead.");
            }
        }

        using var document = Parse(payload, triggerId);
        if (ContainsNumber(document.RootElement))
        {
            throw new InvalidOperationException(
                $"Refusing to emit a payment record for '{triggerId}': the payload carries a " +
                "numeric value. Nothing in the envelope substantiates a payment figure, so no " +
                "amount, fee or balance may be republished as KoreNet's own.");
        }
    }

    /// <summary>
    /// Fail-closed: throws unless the payload states, explicitly and falsely, that this handler
    /// executed nothing and verified nothing. Any flag reading true anywhere in the payload is a
    /// fabricated confirmation regardless of which field carries it.
    /// </summary>
    public static void AssertDeclaresNoExecution(string? payload, string triggerId)
    {
        if (string.IsNullOrEmpty(payload))
        {
            return;
        }

        using var document = Parse(payload, triggerId);
        var root = document.RootElement;

        foreach (var name in RequiredNonAssertions)
        {
            if (!root.TryGetProperty(name, out var declared) || declared.ValueKind != JsonValueKind.False)
            {
                throw new InvalidOperationException(
                    $"Refusing to emit a payment record for '{triggerId}': '{name}' is missing or " +
                    "not false. A payment payload must state that this handler moved no funds and " +
                    "verified no confirmation, because it can do neither.");
            }
        }

        var asserted = FirstTrueClaim(root);
        if (asserted is not null)
        {
            throw new InvalidOperationException(
                $"Refusing to emit a payment record for '{triggerId}': '{asserted}' is true. " +
                "No handler here executes a payment, confirms a bank posting or verifies " +
                "settlement, so no such flag may be asserted.");
        }
    }

    private static JsonDocument Parse(string payload, string triggerId)
    {
        try
        {
            return JsonDocument.Parse(payload);
        }
        catch (JsonException ex)
        {
            throw new InvalidOperationException(
                $"Refusing to emit a payment record for '{triggerId}': the payload is not valid " +
                $"JSON and cannot be checked for fabricated confirmations ({ex.Message}).");
        }
    }

    private static bool ContainsNumber(JsonElement element) => element.ValueKind switch
    {
        JsonValueKind.Number => true,
        JsonValueKind.Object => element.EnumerateObject().Any(p => ContainsNumber(p.Value)),
        JsonValueKind.Array => element.EnumerateArray().Any(ContainsNumber),
        _ => false,
    };

    /// <summary>Name of the first verification or execution flag reading true, or null.</summary>
    private static string? FirstTrueClaim(JsonElement element)
    {
        switch (element.ValueKind)
        {
            case JsonValueKind.Object:
                foreach (var property in element.EnumerateObject())
                {
                    if (property.Value.ValueKind == JsonValueKind.True && IsClaimFlag(property.Name))
                    {
                        return property.Name;
                    }

                    var nested = FirstTrueClaim(property.Value);
                    if (nested is not null)
                    {
                        return nested;
                    }
                }

                return null;
            case JsonValueKind.Array:
                foreach (var item in element.EnumerateArray())
                {
                    var nested = FirstTrueClaim(item);
                    if (nested is not null)
                    {
                        return nested;
                    }
                }

                return null;
            default:
                return null;
        }
    }

    private static bool IsClaimFlag(string name) =>
        name.EndsWith("Verified", StringComparison.OrdinalIgnoreCase)
        || name.EndsWith("ByHandler", StringComparison.OrdinalIgnoreCase)
        || name.Equals("financialStateChanged", StringComparison.OrdinalIgnoreCase);
}

/// <summary>
/// Shared behaviour for the PAYMENT domain. Abstract so it declares no canonical identity; each
/// trigger gets a concrete handler below.
///
/// These RECORD that some system reported a payment event. No handler here initiates, mirrors,
/// posts, confirms, settles or reconciles a payment: there is no bank connector, no rail client
/// and no settlement feed in this project. The domain's own description is that
/// INITIATED/SENT/RECEIVED/VISIBLE/POSTED/SETTLED/RECONCILED/AVAILABLE are never collapsed, and a
/// handler that cannot observe any of those transitions must not imply one occurred - so
/// POSTING_CONFIRMED and SETTLEMENT_EVIDENCE record only that a confirmation was <em>reported</em>
/// by an external system, never that KoreNet verified it.
/// </summary>
public abstract class KrptPaymentHandlerBase(
    KrptTriggerRegistry registry, IKrptPaymentAuditSink auditSink) : IKrptTriggerHandler
{
    public const string Domain = "PAYMENT";

    private const string IdPrefix = "KRPT.PAYMENT.";

    public abstract string TriggerId { get; }

    public async Task<KrptDispatchResult> HandleAsync(KrptEnvelope envelope, CancellationToken ct = default)
    {
        ArgumentNullException.ThrowIfNull(envelope);
        ct.ThrowIfCancellationRequested();
        var triggerId = TriggerId;

        if (!registry.TryGet(triggerId, out var spec) || spec.Domain != Domain)
            return KrptDispatchResult.Refuse(triggerId, string.Empty, KrptRefusalReason.UnknownTrigger,
                "NOT_A_PAYMENT_TRIGGER");
        if (envelope.TriggerId != triggerId)
            return KrptDispatchResult.Refuse(triggerId, string.Empty, KrptRefusalReason.EvidenceMismatch,
                "TRIGGER_MISMATCH");
        if (!MatchesSpec(envelope, spec))
            return KrptDispatchResult.Refuse(triggerId, envelope.CorrelationId, KrptRefusalReason.EvidenceMismatch,
                "INVALID_METADATA");
        // The catalog declares PROPOSE, MIRROR, APPROVAL_REQUIRED, OBSERVE, VALIDATE and RECONCILE
        // across these triggers. No KRPT handler in this repository actuates, so every mode other
        // than VALIDATE is refused - including a trigger's own declared mode. Accepting MIRROR
        // would let a caller believe the payment had been mirrored onto a second ledger.
        if (envelope.ExecutionMode != KrptExecutionMode.Validate)
            return KrptDispatchResult.Refuse(triggerId, envelope.CorrelationId,
                envelope.ExecutionMode == KrptExecutionMode.Observe
                    ? KrptRefusalReason.ObserveMode
                    : KrptRefusalReason.NotAuthorized,
                "UNSUPPORTED_MODE");

        var paymentReference = envelope.EntityId;
        var status =
            string.IsNullOrEmpty(paymentReference) ? "PAYMENT_REFERENCE_MISSING"
            : string.IsNullOrEmpty(envelope.OrganizationId) ? "TENANT_MISSING"
            // An unsourced payment claim is indistinguishable from one this process invented,
            // which is exactly the shape a fabricated bank confirmation takes.
            : string.IsNullOrEmpty(envelope.SourceSystem) ? "SOURCE_SYSTEM_MISSING"
            : "PAYMENT_EVENT_RECORDED";
        var accepted = status == "PAYMENT_EVENT_RECORDED";
        var shape = KrptPaymentEvidence.DescribeShape(paymentReference);

        await PublishAsync(envelope, accepted, status, paymentReference, shape, ct);

        if (!accepted)
            return KrptDispatchResult.Refuse(triggerId, envelope.CorrelationId,
                KrptRefusalReason.EvidenceMismatch, status);

        var detail = JsonSerializer.Serialize(new
        {
            status,
            domain = Domain,
            paymentReference,
            referenceShape = shape,
            // The only fact established here is who said it, not that what they said is true.
            reportedBy = envelope.SourceSystem,
            paymentExecutedByHandler = false,
            fundsMovedByHandler = false,
            bankConfirmationVerified = false,
            settlementVerified = false,
            financialStateChanged = false,
            externalAuthorityVerified = false,
            paymentInitiatedByHandler = false,
            mirroredByHandler = false,
            postingVerifiedByHandler = false,
            reconciledByHandler = false,
            onChainVerified = false,
            approvalVerifiedByHandler = false,
        });
        KrptPaymentEvidence.AssertMakesNoAmountClaim(detail, triggerId);
        KrptPaymentEvidence.AssertDeclaresNoExecution(detail, triggerId);
        KrptChainEvidence.AssertMakesNoAnchorClaim(detail, triggerId);
        return KrptDispatchResult.Ran(triggerId, envelope.CorrelationId) with { Detail = detail };
    }

    private async Task PublishAsync(KrptEnvelope envelope, bool accepted, string status,
        string? paymentReference, string shape, CancellationToken ct)
    {
        var audit = new KrptPaymentAudit(
            EventName(accepted ? "completed" : "refused"), envelope.CorrelationId, envelope.CausationId,
            TriggerId, envelope.OrganizationId ?? string.Empty, paymentReference ?? string.Empty, shape,
            envelope.SourceSystem ?? string.Empty, DateTimeOffset.UtcNow, status);
        var serialized = JsonSerializer.Serialize(audit);
        KrptPaymentEvidence.AssertMakesNoAmountClaim(serialized, TriggerId);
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
            throw new OperationCanceledException("Payment record cancelled.", ct);
        }
        catch (OperationCanceledException) when (KrptAuditDelivery.IsBoundExpiry(deadline.Token, ct))
        {
            throw KrptAuditDelivery.Timeout("Payment audit delivery");
        }
        catch (Exception)
        {
            throw new InvalidOperationException("Payment audit delivery unconfirmed.");
        }
    }

    /// <summary>`KRPT.PAYMENT.MIRROR_REQUEST` -> `krpt.payment.mirror_request.completed`.</summary>
    private string EventName(string outcome) =>
        string.Concat("krpt.payment.", TriggerId.AsSpan(IdPrefix.Length), ".", outcome).ToLowerInvariant();

    private static bool MatchesSpec(KrptEnvelope envelope, KrptTriggerSpec spec) =>
        envelope.Domain == spec.Domain &&
        envelope.Kind == spec.Kind &&
        envelope.Risk == spec.Risk &&
        envelope.Authorization == spec.Authorization &&
        envelope.Boundary == spec.Boundary &&
        envelope.AuditClassification == spec.AuditClassification &&
        envelope.DataClassification == spec.DataClassification;
}
