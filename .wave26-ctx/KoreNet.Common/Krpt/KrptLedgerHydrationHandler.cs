using System.Text.Json;

namespace KoreNet.Common.Krpt;

public sealed record KrptLedgerHydrationAudit(
    string EventType, string CorrelationId, string? CausationId, string TriggerId,
    string OrganizationId, string HydrationSubject, string SourceSystem,
    string VerificationStatus, DateTimeOffset TimestampUtc, string Status);

public interface IKrptLedgerHydrationAuditSink
{
    Task PublishAsync(KrptLedgerHydrationAudit audit, CancellationToken ct);
}

/// <summary>
/// Guards LEDGER_HYDRATION observations against presenting imported history as settled truth.
///
/// Imported ledger state is an outside party's claim about its own books. The catalog says so:
/// "Imported data is never independently-verified settlement until evidence exists", and
/// "verificationStatus defaults to EXTERNAL_UNVERIFIED_CLAIM". A KRPT handler cannot upgrade
/// that - KoreNet.Common is a leaf project with no ledger, no bank connection and no
/// reconciliation engine - so the rule enforced here is naming and non-assertion.
/// </summary>
public static class KrptLedgerHydrationEvidence
{
    /// <summary>The only verification tier a handler that verified nothing may report.</summary>
    public const string UnverifiedClaim = "EXTERNAL_UNVERIFIED_CLAIM";

    /// <summary>Field names that assert an imported figure is settled or reconciled truth.</summary>
    private static readonly string[] SettledStateClaimingNames =
    [
        "reconciledbalance", "reconciled_balance",
        "verifiedbalance", "verified_balance",
        "confirmedbalance", "confirmed_balance",
        "settledamount", "settled_amount",
        "settledbalance", "settled_balance",
        "authoritativebalance", "authoritative_balance",
    ];

    /// <summary>
    /// Fail-closed: throws when a payload names a field that asserts an imported figure has been
    /// settled or reconciled. A handler that has verified nothing may not use that vocabulary.
    /// </summary>
    public static void AssertMakesNoSettledStateClaim(string? payload, string triggerId)
    {
        if (string.IsNullOrEmpty(payload))
        {
            return;
        }

        foreach (var name in SettledStateClaimingNames)
        {
            if (payload.Contains($"\"{name}\"", StringComparison.OrdinalIgnoreCase))
            {
                throw new InvalidOperationException(
                    $"Refusing to emit a ledger hydration observation for '{triggerId}': the payload " +
                    $"names '{name}', which asserts a settled figure this handler has not verified. " +
                    $"Publish 'hydrationSubject' with verificationStatus={UnverifiedClaim} instead.");
            }
        }
    }
}

/// <summary>
/// Shared behaviour for the LEDGER_HYDRATION domain. Abstract so it declares no canonical
/// identity of its own; each trigger gets a concrete handler in
/// KrptLedgerHydrationTriggerHandlers.cs, which is what keeps every identity visible to the
/// compiled-handler inventory.
///
/// These RECORD that an import step was reported elsewhere. No handler here hydrates: nothing
/// below reads a source ledger, writes a destination ledger, or moves a balance - not even the
/// trigger named COMMIT, whose catalog mode (CONTROLLED_EXECUTION) describes the operation the
/// platform performs under human approval, not anything this process does. Every accepted
/// result therefore carries ledgerMutatedByHandler=false and financialStateChanged=false.
/// </summary>
public abstract class KrptLedgerHydrationHandlerBase(
    KrptTriggerRegistry registry, IKrptLedgerHydrationAuditSink auditSink) : IKrptTriggerHandler
{
    public const string Domain = "LEDGER_HYDRATION";

    private const string Prefix = "KRPT.LEDGER.HYDRATION.";

    public abstract string TriggerId { get; }

    public async Task<KrptDispatchResult> HandleAsync(KrptEnvelope envelope, CancellationToken ct = default)
    {
        ArgumentNullException.ThrowIfNull(envelope);
        ct.ThrowIfCancellationRequested();
        var triggerId = TriggerId;

        if (!registry.TryGet(triggerId, out var spec) || spec.Domain != Domain)
            return KrptDispatchResult.Refuse(triggerId, string.Empty, KrptRefusalReason.UnknownTrigger,
                "NOT_A_LEDGER_HYDRATION_TRIGGER");
        if (envelope.TriggerId != triggerId)
            return KrptDispatchResult.Refuse(triggerId, string.Empty, KrptRefusalReason.EvidenceMismatch,
                "TRIGGER_MISMATCH");
        if (!MatchesSpec(envelope, spec))
            return KrptDispatchResult.Refuse(triggerId, envelope.CorrelationId, KrptRefusalReason.EvidenceMismatch,
                "INVALID_METADATA");
        // Validate is the only mode this handler implements. A caller asking for MIRROR,
        // RECONCILE or CONTROLLED_EXECUTION is asking for work that happens elsewhere.
        if (envelope.ExecutionMode != KrptExecutionMode.Validate)
            return KrptDispatchResult.Refuse(triggerId, envelope.CorrelationId,
                envelope.ExecutionMode == KrptExecutionMode.Observe
                    ? KrptRefusalReason.ObserveMode
                    : KrptRefusalReason.NotAuthorized,
                "UNSUPPORTED_MODE");

        var subject = envelope.EntityId;
        var status =
            string.IsNullOrEmpty(subject) ? "HYDRATION_SUBJECT_MISSING"
            : string.IsNullOrEmpty(envelope.OrganizationId) ? "TENANT_MISSING"
            // The catalog requires every imported record to carry its source. An import with no
            // named origin is indistinguishable from a balance this process invented.
            : string.IsNullOrEmpty(envelope.SourceSystem) ? "SOURCE_SYSTEM_MISSING"
            : "HYDRATION_OBSERVATION_RECORDED";
        var accepted = status == "HYDRATION_OBSERVATION_RECORDED";

        await PublishAsync(envelope, accepted, status, subject, ct);

        if (!accepted)
            return KrptDispatchResult.Refuse(triggerId, envelope.CorrelationId,
                KrptRefusalReason.EvidenceMismatch, status);

        var detail = JsonSerializer.Serialize(new
        {
            status,
            domain = Domain,
            hydrationSubject = subject,
            sourceSystem = envelope.SourceSystem,
            declaredMode = spec.Mode.ToString(),
            verificationStatus = KrptLedgerHydrationEvidence.UnverifiedClaim,
            ledgerMutatedByHandler = false,
            financialStateChanged = false,
            externalAuthorityVerified = false,
            importedRecordsVerifiedByHandler = false,
        });
        KrptLedgerHydrationEvidence.AssertMakesNoSettledStateClaim(detail, triggerId);
        return KrptDispatchResult.Ran(triggerId, envelope.CorrelationId) with { Detail = detail };
    }

    private async Task PublishAsync(
        KrptEnvelope envelope, bool accepted, string status, string? subject, CancellationToken ct)
    {
        var audit = new KrptLedgerHydrationAudit(
            EventName(accepted ? "completed" : "refused"), envelope.CorrelationId, envelope.CausationId,
            TriggerId, envelope.OrganizationId ?? string.Empty, subject ?? string.Empty,
            envelope.SourceSystem ?? string.Empty, KrptLedgerHydrationEvidence.UnverifiedClaim,
            DateTimeOffset.UtcNow, status);
        KrptLedgerHydrationEvidence.AssertMakesNoSettledStateClaim(JsonSerializer.Serialize(audit), TriggerId);

        using var deadline = CancellationTokenSource.CreateLinkedTokenSource(ct);
        deadline.CancelAfter(KrptAuditDelivery.Bound);
        try
        {
            await auditSink.PublishAsync(audit, deadline.Token).WaitAsync(deadline.Token);
            deadline.Token.ThrowIfCancellationRequested();
        }
        catch (OperationCanceledException) when (ct.IsCancellationRequested)
        {
            throw new OperationCanceledException("Ledger hydration observation cancelled.", ct);
        }
        catch (OperationCanceledException) when (KrptAuditDelivery.IsBoundExpiry(deadline.Token, ct))
        {
            throw KrptAuditDelivery.Timeout("Ledger hydration audit delivery");
        }
        catch (Exception)
        {
            throw new InvalidOperationException("Ledger hydration audit delivery unconfirmed.");
        }
    }

    /// <summary>`KRPT.LEDGER.HYDRATION.IMPORT` -> `krpt.ledger.hydration.import.completed`.</summary>
    private string EventName(string outcome) =>
        string.Concat("krpt.ledger.hydration.", TriggerId.AsSpan(Prefix.Length), ".", outcome).ToLowerInvariant();

    private static bool MatchesSpec(KrptEnvelope envelope, KrptTriggerSpec spec) =>
        envelope.Domain == spec.Domain &&
        envelope.Kind == spec.Kind &&
        envelope.Risk == spec.Risk &&
        envelope.Authorization == spec.Authorization &&
        envelope.Boundary == spec.Boundary &&
        envelope.AuditClassification == spec.AuditClassification &&
        envelope.DataClassification == spec.DataClassification;
}
