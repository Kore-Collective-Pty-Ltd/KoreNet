using System.Text.Json;
using System.Text.RegularExpressions;

namespace KoreNet.Common.Krpt;

public sealed record KrptBankAudit(
    string EventType, string CorrelationId, string? CausationId, string TriggerId,
    string OrganizationId, string SubjectReference, string ReferenceShape, string SourceSystem,
    DateTimeOffset TimestampUtc, string Status);

public interface IKrptBankAuditSink
{
    Task PublishAsync(KrptBankAudit audit, CancellationToken ct);
}

/// <summary>
/// Guards BANK participant records against presenting an unsubstantiated claim as a bank fact.
///
/// The governing rule in this repository is literally "NO FAKE BANK CONFIRMATIONS". KoreNet has
/// carried seeded placeholder nostro balances that were displayed as real holdings, and the BANK
/// domain's own description warns that presence in configuration does NOT imply participation.
/// A KRPT handler has no bank connector, no statement feed and no core-banking client, so it
/// cannot establish that any bank confirmed, credited, debited or acknowledged anything, nor
/// that an account or a balance exists.
///
/// Two rules are enforced: no payload may name a confirmation, account or value field, and no
/// payload may carry a number at all - republishing the caller's figure would restate it in
/// KoreNet's own voice.
/// </summary>
public static partial class KrptBankEvidence
{
    /// <summary>
    /// Field names that assert a bank acted, an account exists, or value is held. Refused in a
    /// payload. Matching is on the quoted name, so the handler's own negative attestations
    /// (`bankConfirmationVerified`, `balanceVerifiedByHandler`) are not false hits.
    /// </summary>
    private static readonly string[] BankClaimingNames =
    [
        "confirmed", "confirmation", "bankconfirmation", "bank_confirmation", "confirmationreference",
        "confirmation_reference", "acknowledged", "acknowledgement", "credited", "debited", "settled",
        "cleared", "posted", "accountnumber", "account_number", "accountno", "account_no", "iban",
        "bban", "sortcode", "sort_code", "routingnumber", "routing_number", "balance", "accountbalance",
        "account_balance", "availablebalance", "available_balance", "clearedbalance", "cleared_balance",
        "ledgerbalance", "ledger_balance", "amount", "settledamount", "settled_amount", "creditamount",
        "credit_amount", "debitamount", "debit_amount", "mt103", "mt940", "swiftconfirmation",
        "swift_confirmation", "proofofpayment", "proof_of_payment", "statementline", "statement_line",
    ];

    [GeneratedRegex("^[A-Z]{2}[0-9]{2}[A-Z0-9]{10,30}$")]
    private static partial Regex IbanShape { get; }

    [GeneratedRegex("^[0-9]{6,20}$")]
    private static partial Regex AccountNumberShape { get; }

    [GeneratedRegex("^[A-Z]{6}[A-Z0-9]{2}([A-Z0-9]{3})?$")]
    private static partial Regex BicShape { get; }

    /// <summary>
    /// The SHAPE of a participant reference. Shape is not proof: a string that looks like an IBAN
    /// is still an unverified claim, and a value that looks like nothing may still be a real
    /// account. This exists so an audit can say what it received without disclosing it.
    /// </summary>
    public static string DescribeShape(string? value) =>
        string.IsNullOrEmpty(value) ? "absent"
        : IbanShape.IsMatch(value) ? "iban-shaped-unverified"
        : BicShape.IsMatch(value) ? "bic-shaped-unverified"
        : AccountNumberShape.IsMatch(value) ? "account-number-shaped-unverified"
        : "other";

    /// <summary>
    /// Fail-closed: throws when a payload names a bank-claiming field or carries any numeric
    /// value. Either would assert a bank fact this handler has not established.
    /// </summary>
    public static void AssertMakesNoBankClaim(string? payload, string triggerId)
    {
        if (string.IsNullOrEmpty(payload))
        {
            return;
        }

        foreach (var name in BankClaimingNames)
        {
            if (payload.Contains($"\"{name}\"", StringComparison.OrdinalIgnoreCase))
            {
                throw new InvalidOperationException(
                    $"Refusing to emit a bank participant record for '{triggerId}': the payload names " +
                    $"'{name}', which asserts a bank confirmation, account or balance this handler has " +
                    "not verified. Record that a participant event was reported and by which source " +
                    "system instead.");
            }
        }

        JsonDocument document;
        try
        {
            document = JsonDocument.Parse(payload);
        }
        catch (JsonException ex)
        {
            throw new InvalidOperationException(
                $"Refusing to emit a bank participant record for '{triggerId}': the payload is not " +
                $"valid JSON ({ex.Message}), so it cannot be checked for a value claim.");
        }

        using (document)
        {
            if (ContainsNumber(document.RootElement))
            {
                throw new InvalidOperationException(
                    $"Refusing to emit a bank participant record for '{triggerId}': the payload carries " +
                    "a numeric value. Nothing in the envelope substantiates a bank figure, so no " +
                    "balance or amount may be republished as KoreNet's own.");
            }
        }
    }

    /// <summary>
    /// Fail-closed: throws when a raw participant identifier survives into a payload. The BANK
    /// domain is RESTRICTED-classified and its subject is an account, IBAN or BIC, so only the
    /// <see cref="KrptPii.Reference"/> pseudonym may be emitted.
    ///
    /// This is separate from <see cref="KrptPii.AssertNoRawSubject"/>, which only engages for
    /// dataClassification PII; relying on that alone would leave RESTRICTED subjects unguarded.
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
                    $"Refusing to emit a RESTRICTED bank audit for '{envelope.TriggerId}': the payload " +
                    $"contains the raw value of '{field}'. Publish KrptPii.Reference({field}) instead.");
            }
        }
    }

    private static bool ContainsNumber(JsonElement element) => element.ValueKind switch
    {
        JsonValueKind.Number => true,
        JsonValueKind.Object => element.EnumerateObject().Any(p => ContainsNumber(p.Value)),
        JsonValueKind.Array => element.EnumerateArray().Any(ContainsNumber),
        _ => false,
    };

    private static IEnumerable<(string Field, string? Value)> Subjects(KrptEnvelope envelope)
    {
        yield return (nameof(envelope.EntityId), envelope.EntityId);
        yield return (nameof(envelope.KoreId), envelope.KoreId);
        yield return (nameof(envelope.ActorId), envelope.ActorId);
    }
}

/// <summary>
/// Shared behaviour for the BANK domain. Abstract so it declares no canonical identity; each
/// trigger gets a concrete handler below.
///
/// These RECORD that some system reported a participant lifecycle event. No handler here
/// onboards, suspends, offboards or promotes a bank to LIVE: KoreNet.Common is a leaf project
/// with no bank connector. The domain's own invariant is that only independently verified
/// onboarding evidence permits LIVE and that a database record is never sufficient - so
/// KRPT.BANK.LIVE records only that a transition was <em>reported</em>, never that it happened.
///
/// Every accepted result carries bankConfirmationVerified=false, balanceVerifiedByHandler=false,
/// accountVerifiedByHandler=false, fundsMovedByHandler=false, financialStateChanged=false and
/// externalAuthorityVerified=false, and <see cref="KrptBankEvidence.AssertMakesNoBankClaim"/>
/// refuses any payload that names a confirmation, account or value field or carries a number.
/// </summary>
public abstract class KrptBankHandlerBase(
    KrptTriggerRegistry registry, IKrptBankAuditSink auditSink) : IKrptTriggerHandler
{
    public const string Domain = "BANK";

    private const string IdPrefix = "KRPT.BANK.";

    public abstract string TriggerId { get; }

    public async Task<KrptDispatchResult> HandleAsync(KrptEnvelope envelope, CancellationToken ct = default)
    {
        ArgumentNullException.ThrowIfNull(envelope);
        ct.ThrowIfCancellationRequested();
        var triggerId = TriggerId;

        if (!registry.TryGet(triggerId, out var spec) || spec.Domain != Domain)
            return KrptDispatchResult.Refuse(triggerId, string.Empty, KrptRefusalReason.UnknownTrigger,
                "NOT_A_BANK_TRIGGER");
        if (envelope.TriggerId != triggerId)
            return KrptDispatchResult.Refuse(triggerId, string.Empty, KrptRefusalReason.EvidenceMismatch,
                "TRIGGER_MISMATCH");
        if (!MatchesSpec(envelope, spec))
            return KrptDispatchResult.Refuse(triggerId, envelope.CorrelationId, KrptRefusalReason.EvidenceMismatch,
                "INVALID_METADATA");
        // The catalog declares OBSERVE, APPROVAL_REQUIRED, MIRROR, CONTROLLED_EXECUTION,
        // LIVE_EXECUTION and EMERGENCY_STOP across this domain. No KRPT handler in this
        // repository actuates, so the trigger's own declared mode is refused too: accepting it
        // would let a caller believe an onboarding or suspension had been carried out.
        if (envelope.ExecutionMode != KrptExecutionMode.Validate)
            return KrptDispatchResult.Refuse(triggerId, envelope.CorrelationId,
                envelope.ExecutionMode == KrptExecutionMode.Observe
                    ? KrptRefusalReason.ObserveMode
                    : KrptRefusalReason.NotAuthorized,
                "UNSUPPORTED_MODE");

        var subject = envelope.EntityId;
        var status =
            string.IsNullOrEmpty(subject) ? "BANK_PARTICIPANT_MISSING"
            : string.IsNullOrEmpty(envelope.OrganizationId) ? "TENANT_MISSING"
            // An unsourced participant claim is indistinguishable from one this process invented,
            // which is exactly the shape that turned placeholder bank data into reported fact.
            : string.IsNullOrEmpty(envelope.SourceSystem) ? "SOURCE_SYSTEM_MISSING"
            : "BANK_PARTICIPANT_EVENT_RECORDED";
        var accepted = status == "BANK_PARTICIPANT_EVENT_RECORDED";
        var shape = KrptBankEvidence.DescribeShape(subject);

        await PublishAsync(envelope, accepted, status, subject, shape, ct);

        if (!accepted)
            return KrptDispatchResult.Refuse(triggerId, envelope.CorrelationId,
                KrptRefusalReason.EvidenceMismatch, status);

        var detail = JsonSerializer.Serialize(new
        {
            status,
            domain = Domain,
            subjectReference = KrptPii.Reference(subject),
            referenceShape = shape,
            // The only fact established here is who said it, not that what they said is true.
            reportedBy = envelope.SourceSystem,
            bankConfirmationVerified = false,
            balanceVerifiedByHandler = false,
            accountVerifiedByHandler = false,
            fundsMovedByHandler = false,
            financialStateChanged = false,
            externalAuthorityVerified = false,
            // The domain invariant: a record is never evidence of participation.
            participantStateChangedByHandler = false,
            onboardingEvidenceVerifiedByHandler = false,
            liveParticipationVerifiedByHandler = false,
        });
        Guard(detail, envelope);
        return KrptDispatchResult.Ran(triggerId, envelope.CorrelationId) with { Detail = detail };
    }

    private async Task PublishAsync(KrptEnvelope envelope, bool accepted, string status,
        string? subject, string shape, CancellationToken ct)
    {
        var audit = new KrptBankAudit(
            EventName(accepted ? "completed" : "refused"), envelope.CorrelationId, envelope.CausationId,
            TriggerId, envelope.OrganizationId ?? string.Empty, KrptPii.Reference(subject), shape,
            envelope.SourceSystem ?? string.Empty, DateTimeOffset.UtcNow, status);
        Guard(JsonSerializer.Serialize(audit), envelope);

        using var deadline = CancellationTokenSource.CreateLinkedTokenSource(ct);
        deadline.CancelAfter(KrptAuditDelivery.Bound);
        try
        {
            await auditSink.PublishAsync(audit, deadline.Token).WaitAsync(deadline.Token);
            deadline.Token.ThrowIfCancellationRequested();
        }
        catch (OperationCanceledException) when (ct.IsCancellationRequested)
        {
            throw new OperationCanceledException("Bank participant record cancelled.", ct);
        }
        catch (OperationCanceledException) when (KrptAuditDelivery.IsBoundExpiry(deadline.Token, ct))
        {
            throw KrptAuditDelivery.Timeout("Bank audit delivery");
        }
        catch (Exception)
        {
            throw new InvalidOperationException("Bank audit delivery unconfirmed.");
        }
    }

    /// <summary>Applied to both payloads, so neither the result nor the bus can carry a claim.</summary>
    private void Guard(string payload, KrptEnvelope envelope)
    {
        KrptBankEvidence.AssertMakesNoBankClaim(payload, TriggerId);
        KrptBankEvidence.AssertNoRawSubject(payload, envelope);
        KrptPii.AssertNoRawSubject(payload, envelope);
        KrptChainEvidence.AssertMakesNoAnchorClaim(payload, TriggerId);
    }

    /// <summary>`KRPT.BANK.LEGAL_ONBOARDING` -> `krpt.bank.legal_onboarding.completed`.</summary>
    private string EventName(string outcome) =>
        string.Concat("krpt.bank.", TriggerId.AsSpan(IdPrefix.Length), ".", outcome).ToLowerInvariant();

    private static bool MatchesSpec(KrptEnvelope envelope, KrptTriggerSpec spec) =>
        envelope.Domain == spec.Domain &&
        envelope.Kind == spec.Kind &&
        envelope.Risk == spec.Risk &&
        envelope.Authorization == spec.Authorization &&
        envelope.Boundary == spec.Boundary &&
        envelope.AuditClassification == spec.AuditClassification &&
        envelope.DataClassification == spec.DataClassification;
}
