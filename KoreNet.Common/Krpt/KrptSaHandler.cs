using System.Text.Json;

namespace KoreNet.Common.Krpt;

public sealed record KrptSaAudit(
    string EventType, string CorrelationId, string? CausationId, string TriggerId,
    string OrganizationId, string SubjectReference, string RunbookId, string SourceSystem,
    DateTimeOffset TimestampUtc, string Status);

public interface IKrptSaAuditSink
{
    Task PublishAsync(KrptSaAudit audit, CancellationToken ct);
}

/// <summary>
/// Guards SA records against presenting a requested remediation as a performed one.
///
/// Every SA trigger names a runbook in <c>SaRunbookDefinitions</c> — remediation runs, sweeps,
/// case management, a bank-posting escalation and a compliance-hold classification. KoreNet.Common
/// is a leaf project: it has no runbook executor, no approval service, no RBAC directory and no
/// bank channel. So it can confirm none of the things an SA record is about. It cannot say that a
/// transaction was remediated, that a sweep ran, that a case exists in any system of record, that
/// an approval was granted, that the caller holds <c>sa-admin</c>, or that a bank was told
/// anything.
///
/// Two of these are worse than the rest. <c>KRPT.SA.CASE.ESCALATE_BANK_POSTING</c> is declared
/// <c>EXTERNAL_VERIFIED_FACT</c> — it leaves the trust boundary — so a record implying the bank
/// received or accepted an escalation asserts an external fact this process never observed.
/// <c>KRPT.SA.HOLD.CLASSIFY_COMPLIANCE</c> is <c>COMPLIANCE</c>-classified, and a classification
/// restated as settled fact is the shape that turns an unreviewed hold into an apparent
/// determination.
///
/// Three rules are enforced:
/// 1. No payload may name a field asserting execution, approval, RBAC satisfaction, or an external
///    bank or compliance outcome.
/// 2. No payload may carry a numeric value — a number in a remediation record reads as an amount
///    remediated or swept, and nothing in the envelope substantiates one.
/// 3. No raw subject identifier may be emitted.
///
/// Rule 1 matches PROPERTY NAMES in the parsed document, not substrings of the serialized text. A
/// substring test would hit the record's own <c>"domain":"SA"</c> and its status values (which
/// contain REMEDIATION), rejecting correct payloads while proving nothing.
/// </summary>
public static class KrptSaEvidence
{
    /// <summary>
    /// Property names that assert an execution, an approval, an RBAC decision or an external
    /// outcome. Compared as whole names, so the handler's own negative attestations
    /// (<c>remediatedByHandler</c>, <c>approvalGrantedByHandler</c>) are not false hits.
    /// </summary>
    private static readonly HashSet<string> SaClaimingNames = new(StringComparer.OrdinalIgnoreCase)
    {
        // Runbook execution outcomes.
        "executed", "execution", "executionresult", "execution_result", "ran", "run", "runresult",
        "run_result", "remediated", "remediation", "remediationcomplete", "remediation_complete",
        "remediationcompleted", "remediation_completed", "swept", "sweep", "sweepcomplete",
        "sweep_complete", "sweepcompleted", "sweep_completed", "repaired", "resolved",
        "resolution", "dispatched", "invoked", "runbookexecuted", "runbook_executed",
        "runbookresult", "runbook_result", "succeeded", "success", "completed", "applied",
        // Approval and authorization decisions.
        "approved", "approval", "approvalgranted", "approval_granted", "approvaldecision",
        "approval_decision", "approver", "approvedby", "approved_by", "authorized", "authorised",
        "authorization", "authorisation", "consent", "consented", "signoff", "sign_off",
        "signedoff", "signed_off", "maker", "checker", "makerchecker", "maker_checker",
        "quorum", "attested", "attestation",
        // RBAC determinations. The catalog names sa-ops, sa-admin, treasury and compliance; a
        // record claiming the caller holds one of them asserts a directory lookup never made.
        "rbacsatisfied", "rbac_satisfied", "rolegranted", "role_granted", "hasrole", "has_role",
        "permitted", "entitled", "entitlement", "membership", "principalroles", "principal_roles",
        // External bank and compliance outcomes. ESCALATE_BANK_POSTING leaves the trust boundary.
        "bankacknowledged", "bank_acknowledged", "bankaccepted", "bank_accepted", "bankresponse",
        "bank_response", "bankconfirmed", "bank_confirmed", "escalated", "escalation",
        "escalationsent", "escalation_sent", "postingcorrected", "posting_corrected", "posted",
        "posting", "settled", "cleared", "compliancedetermination", "compliance_determination",
        "complianceoutcome", "compliance_outcome", "holdclassified", "hold_classified",
        "holdreleased", "hold_released", "sanctionsdecision", "sanctions_decision",
        "caseopened", "case_opened", "casestatus", "case_status", "cacherefreshed", "cache_refreshed",
        // Figures. Named as well as banned by value, so an emitted string "1000" is still refused.
        "amount", "value", "total", "sum", "balance", "paymentamount", "payment_amount",
        "remediatedamount", "remediated_amount", "sweptamount", "swept_amount", "count",
        "transactioncount", "transaction_count", "affectedcount", "affected_count",
        // Payment and account identifiers. Referenced as a pseudonym instead.
        "accountnumber", "account_number", "iban", "bban", "sortcode", "sort_code",
        "routingnumber", "routing_number", "uetr", "paymentreference", "payment_reference",
    };

    /// <summary>
    /// Refuses a payload that names an execution, approval, RBAC or external outcome, or that
    /// carries any number. Numbers are refused wholesale: this handler has no source for one, so
    /// any number it emitted would have been invented here.
    /// </summary>
    public static void AssertMakesNoRemediationClaim(string payload, string triggerId)
    {
        ArgumentNullException.ThrowIfNull(payload);
        using var document = JsonDocument.Parse(payload);
        Walk(document.RootElement, triggerId);
    }

    private static void Walk(JsonElement element, string triggerId)
    {
        switch (element.ValueKind)
        {
            case JsonValueKind.Object:
                foreach (var property in element.EnumerateObject())
                {
                    if (SaClaimingNames.Contains(property.Name))
                    {
                        throw new InvalidOperationException(
                            $"SA record for '{triggerId}' names '{property.Name}', which asserts an "
                            + "execution, approval, RBAC or external outcome this handler cannot establish.");
                    }

                    Walk(property.Value, triggerId);
                }

                break;
            case JsonValueKind.Array:
                foreach (var item in element.EnumerateArray())
                {
                    Walk(item, triggerId);
                }

                break;
            case JsonValueKind.Number:
                throw new InvalidOperationException(
                    $"SA record for '{triggerId}' carries a number, which reads as a remediated or "
                    + "swept figure; this handler has no source for one.");
        }
    }

    /// <summary>Refuses a payload that restates the envelope's subject in the clear.</summary>
    public static void AssertNoRawSubject(string payload, KrptEnvelope envelope)
    {
        ArgumentNullException.ThrowIfNull(payload);
        ArgumentNullException.ThrowIfNull(envelope);
        if (!string.IsNullOrEmpty(envelope.EntityId)
            && payload.Contains(envelope.EntityId, StringComparison.Ordinal))
        {
            throw new InvalidOperationException("SA record restates the raw subject identifier.");
        }
    }
}

/// <summary>
/// Records that an SA runbook was REQUESTED. It runs nothing: the catalog's own
/// <c>RequiresApproval</c> runbooks (RB-SA-004, RB-SA-005, RB-SA-006) are gated by an approval
/// service this project cannot reach, and the ungated ones (RB-SA-001..003) still need an executor
/// it does not have.
/// </summary>
public abstract class KrptSaHandlerBase(
    KrptTriggerRegistry registry, IKrptSaAuditSink auditSink) : IKrptTriggerHandler
{
    public const string Domain = "SA";

    private const string IdPrefix = "KRPT.SA.";

    public abstract string TriggerId { get; }

    public async Task<KrptDispatchResult> HandleAsync(KrptEnvelope envelope, CancellationToken ct = default)
    {
        ArgumentNullException.ThrowIfNull(envelope);
        ct.ThrowIfCancellationRequested();
        var triggerId = TriggerId;

        if (!registry.TryGet(triggerId, out var spec) || spec.Domain != Domain)
            return KrptDispatchResult.Refuse(triggerId, string.Empty, KrptRefusalReason.UnknownTrigger,
                "NOT_AN_SA_TRIGGER");
        if (envelope.TriggerId != triggerId)
            return KrptDispatchResult.Refuse(triggerId, string.Empty, KrptRefusalReason.EvidenceMismatch,
                "TRIGGER_MISMATCH");
        if (!MatchesSpec(envelope, spec))
            return KrptDispatchResult.Refuse(triggerId, envelope.CorrelationId, KrptRefusalReason.EvidenceMismatch,
                "INVALID_METADATA");
        // Every SA trigger names a runbook. A spec that lost it would let a record describe a
        // remediation with nothing identifying which one was asked for.
        if (string.IsNullOrEmpty(spec.RunbookId))
            return KrptDispatchResult.Refuse(triggerId, envelope.CorrelationId,
                KrptRefusalReason.EvidenceMismatch, "RUNBOOK_ID_MISSING");
        // The catalog declares OPERATOR and HUMAN_APPROVAL authorization across this domain. No
        // KRPT handler in this repository actuates, so the trigger's own declared mode is refused
        // too: honouring it would let a caller believe a sweep had run or a bank had been told.
        if (envelope.ExecutionMode != KrptExecutionMode.Validate)
            return KrptDispatchResult.Refuse(triggerId, envelope.CorrelationId,
                envelope.ExecutionMode == KrptExecutionMode.Observe
                    ? KrptRefusalReason.ObserveMode
                    : KrptRefusalReason.NotAuthorized,
                "UNSUPPORTED_MODE");

        var subject = envelope.EntityId;
        var status =
            string.IsNullOrEmpty(subject) ? "SA_SUBJECT_MISSING"
            : string.IsNullOrEmpty(envelope.OrganizationId) ? "TENANT_MISSING"
            // An unsourced remediation request is indistinguishable from one this process invented.
            : string.IsNullOrEmpty(envelope.SourceSystem) ? "SOURCE_SYSTEM_MISSING"
            : "SA_RUNBOOK_REQUEST_RECORDED";
        var accepted = status == "SA_RUNBOOK_REQUEST_RECORDED";

        await PublishAsync(envelope, accepted, status, subject, spec.RunbookId, ct);

        if (!accepted)
            return KrptDispatchResult.Refuse(triggerId, envelope.CorrelationId,
                KrptRefusalReason.EvidenceMismatch, status);

        var detail = JsonSerializer.Serialize(new
        {
            status,
            domain = Domain,
            subjectReference = KrptPii.Reference(subject),
            // Which runbook was asked for, never that it was started.
            requestedRunbookId = spec.RunbookId,
            // The only fact established here is who said it, not that what they said is true.
            reportedBy = envelope.SourceSystem,
            // The domain invariants, stated as negatives so they cannot be read the other way.
            runbookExecutedByHandler = false,
            remediatedByHandler = false,
            sweepPerformedByHandler = false,
            caseOpenedByHandler = false,
            approvalGrantedByHandler = false,
            approvalPolicyEvaluatedByHandler = false,
            rbacVerifiedByHandler = false,
            bankNotifiedByHandler = false,
            bankResponseObservedByHandler = false,
            complianceHoldClassifiedByHandler = false,
            channelCacheRefreshedByHandler = false,
            financialStateChanged = false,
            externalAuthorityVerified = false,
        });
        Guard(detail, envelope);
        return KrptDispatchResult.Ran(triggerId, envelope.CorrelationId) with { Detail = detail };
    }

    private async Task PublishAsync(KrptEnvelope envelope, bool accepted, string status,
        string? subject, string runbookId, CancellationToken ct)
    {
        var audit = new KrptSaAudit(
            EventName(accepted ? "completed" : "refused"), envelope.CorrelationId, envelope.CausationId,
            TriggerId, envelope.OrganizationId ?? string.Empty, KrptPii.Reference(subject), runbookId,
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
            throw new OperationCanceledException("SA runbook request record cancelled.", ct);
        }
        catch (OperationCanceledException) when (KrptAuditDelivery.IsBoundExpiry(deadline.Token, ct))
        {
            throw KrptAuditDelivery.Timeout("SA audit delivery");
        }
        catch (Exception)
        {
            throw new InvalidOperationException("SA audit delivery unconfirmed.");
        }
    }

    /// <summary>Applied to both payloads, so neither the result nor the bus can carry a claim.</summary>
    private void Guard(string payload, KrptEnvelope envelope)
    {
        KrptSaEvidence.AssertMakesNoRemediationClaim(payload, TriggerId);
        KrptSaEvidence.AssertNoRawSubject(payload, envelope);
        KrptPii.AssertNoRawSubject(payload, envelope);
        KrptChainEvidence.AssertMakesNoAnchorClaim(payload, TriggerId);
    }

    /// <summary>`KRPT.SA.CASE.OPEN` -> `krpt.sa.case.open.completed`.</summary>
    private string EventName(string outcome) =>
        string.Concat("krpt.sa.", TriggerId.AsSpan(IdPrefix.Length), ".", outcome).ToLowerInvariant();

    private static bool MatchesSpec(KrptEnvelope envelope, KrptTriggerSpec spec) =>
        envelope.Domain == spec.Domain &&
        envelope.Kind == spec.Kind &&
        envelope.Risk == spec.Risk &&
        envelope.Authorization == spec.Authorization &&
        envelope.Boundary == spec.Boundary &&
        envelope.AuditClassification == spec.AuditClassification &&
        envelope.DataClassification == spec.DataClassification;
}
