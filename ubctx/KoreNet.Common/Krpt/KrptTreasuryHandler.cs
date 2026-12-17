using System.Text.Json;
using System.Text.RegularExpressions;

namespace KoreNet.Common.Krpt;

public sealed record KrptTreasuryAudit(
    string EventType, string CorrelationId, string? CausationId, string TriggerId,
    string OrganizationId, string TreasuryReference, string ReferenceShape, string SourceSystem,
    DateTimeOffset TimestampUtc, string Status);

public interface IKrptTreasuryAuditSink
{
    Task PublishAsync(KrptTreasuryAudit audit, CancellationToken ct);
}

/// <summary>
/// Guards TREASURY records against presenting an unsubstantiated figure as a treasury fact.
///
/// KoreNet has carried seeded placeholder nostro balances that were displayed as real holdings.
/// A KRPT handler has no custody connector, no ledger and no reserve attestation client, so it
/// cannot establish that any balance, reserve or allocation figure is true. The rule enforced
/// here is therefore that no treasury payload names a value field or carries a number at all:
/// reporting the figure would republish the caller's claim in KoreNet's own voice.
/// </summary>
public static partial class KrptTreasuryEvidence
{
    /// <summary>Field names that assert a quantity of value. Refused in a payload.</summary>
    private static readonly string[] ValueClaimingNames =
    [
        "amount", "balance", "reserveamount", "reserve_amount", "reservebalance", "reserve_balance",
        "mintedamount", "minted_amount", "allocationamount", "allocation_amount", "availablebalance",
        "available_balance", "quantity", "supply", "totalsupply", "total_supply", "notional",
    ];

    /// <summary>
    /// A property whose value begins as a number. The closing quote of the property name is
    /// required so a colon inside a string - a timestamp's `T12:34:56` - is not read as a figure.
    /// </summary>
    [GeneratedRegex("\"\\s*:\\s*-?\\d")]
    private static partial Regex NumericJsonValue { get; }

    public static string DescribeShape(string? value) =>
        string.IsNullOrEmpty(value) ? "absent"
        : KrptChainEvidence.LooksLikeTransactionHash(value) ? "transaction-hash-shaped-unverified"
        : "other";

    /// <summary>
    /// Fail-closed: throws when a payload names a value field or carries a numeric value. Either
    /// would present an unverified figure as a treasury fact this handler has not established.
    /// </summary>
    public static void AssertMakesNoValueClaim(string? payload, string triggerId)
    {
        if (string.IsNullOrEmpty(payload))
        {
            return;
        }

        foreach (var name in ValueClaimingNames)
        {
            if (payload.Contains($"\"{name}\"", StringComparison.OrdinalIgnoreCase))
            {
                throw new InvalidOperationException(
                    $"Refusing to emit a treasury record for '{triggerId}': the payload names " +
                    $"'{name}', which asserts a quantity of value this handler has not verified. " +
                    "Record that a figure was reported and by which source system instead.");
            }
        }

        if (NumericJsonValue.IsMatch(payload))
        {
            throw new InvalidOperationException(
                $"Refusing to emit a treasury record for '{triggerId}': the payload carries a " +
                "numeric value. Nothing in the envelope substantiates a treasury figure, so no " +
                "balance, reserve or allocation amount may be republished as KoreNet's own.");
        }
    }
}

/// <summary>
/// Shared behaviour for the TREASURY domain. Abstract so it declares no canonical identity; each
/// trigger gets a concrete handler below.
///
/// These RECORD that some system reported a treasury event. No handler here mints, allocates,
/// verifies a reserve or reconciles anything: KoreNet.Common is a leaf project with no custody
/// connector, no ledger and no oracle client. The domain's own invariant is that minting requires
/// reserve evidence, policy, authorization, supply limit, oracle quorum, risk checks, an audit
/// record and post-mint reconciliation - none of which this process can observe - so MINT.EXECUTE
/// and ALLOCATION.EXECUTE record only that an execution was <em>reported</em> by someone else.
/// Every accepted result carries mintedByHandler=false, allocatedByHandler=false,
/// reserveVerifiedByHandler=false, balanceVerifiedByHandler=false, reconciledByHandler=false,
/// financialStateChanged=false and externalAuthorityVerified=false, and
/// <see cref="KrptTreasuryEvidence.AssertMakesNoValueClaim"/> refuses any payload that names a
/// value field or carries a figure.
/// </summary>
public abstract class KrptTreasuryHandlerBase(
    KrptTriggerRegistry registry, IKrptTreasuryAuditSink auditSink) : IKrptTriggerHandler
{
    public const string Domain = "TREASURY";

    private const string IdPrefix = "KRPT.TREASURY.";

    public abstract string TriggerId { get; }

    public async Task<KrptDispatchResult> HandleAsync(KrptEnvelope envelope, CancellationToken ct = default)
    {
        ArgumentNullException.ThrowIfNull(envelope);
        ct.ThrowIfCancellationRequested();
        var triggerId = TriggerId;

        if (!registry.TryGet(triggerId, out var spec) || spec.Domain != Domain)
            return KrptDispatchResult.Refuse(triggerId, string.Empty, KrptRefusalReason.UnknownTrigger,
                "NOT_A_TREASURY_TRIGGER");
        if (envelope.TriggerId != triggerId)
            return KrptDispatchResult.Refuse(triggerId, string.Empty, KrptRefusalReason.EvidenceMismatch,
                "TRIGGER_MISMATCH");
        if (!MatchesSpec(envelope, spec))
            return KrptDispatchResult.Refuse(triggerId, envelope.CorrelationId, KrptRefusalReason.EvidenceMismatch,
                "INVALID_METADATA");
        // The catalog declares PROPOSE, APPROVAL_REQUIRED, CONTROLLED_EXECUTION and RECONCILE for
        // these triggers. No KRPT handler in this repository actuates, so the declared mode is
        // refused too: accepting it would let a caller believe treasury work had been performed.
        if (envelope.ExecutionMode != KrptExecutionMode.Validate)
            return KrptDispatchResult.Refuse(triggerId, envelope.CorrelationId,
                envelope.ExecutionMode == KrptExecutionMode.Observe
                    ? KrptRefusalReason.ObserveMode
                    : KrptRefusalReason.NotAuthorized,
                "UNSUPPORTED_MODE");

        var treasuryReference = envelope.EntityId;
        var status =
            string.IsNullOrEmpty(treasuryReference) ? "TREASURY_REFERENCE_MISSING"
            : string.IsNullOrEmpty(envelope.OrganizationId) ? "TENANT_MISSING"
            // An unsourced treasury claim is indistinguishable from one this process invented,
            // which is exactly the shape that turned seeded balances into reported holdings.
            : string.IsNullOrEmpty(envelope.SourceSystem) ? "SOURCE_SYSTEM_MISSING"
            : "TREASURY_EVENT_RECORDED";
        var accepted = status == "TREASURY_EVENT_RECORDED";
        var shape = KrptTreasuryEvidence.DescribeShape(treasuryReference);

        await PublishAsync(envelope, accepted, status, treasuryReference, shape, ct);

        if (!accepted)
            return KrptDispatchResult.Refuse(triggerId, envelope.CorrelationId,
                KrptRefusalReason.EvidenceMismatch, status);

        var detail = JsonSerializer.Serialize(new
        {
            status,
            domain = Domain,
            treasuryReference,
            referenceShape = shape,
            // The only fact established here is who said it, not that what they said is true.
            reportedBy = envelope.SourceSystem,
            mintedByHandler = false,
            allocatedByHandler = false,
            reserveVerifiedByHandler = false,
            balanceVerifiedByHandler = false,
            reconciledByHandler = false,
            financialStateChanged = false,
            externalAuthorityVerified = false,
            reserveBackingVerifiedByHandler = false,
            supplyLimitVerifiedByHandler = false,
            oracleQuorumVerifiedByHandler = false,
            approvalVerifiedByHandler = false,
            onChainVerified = false,
        });
        KrptTreasuryEvidence.AssertMakesNoValueClaim(detail, triggerId);
        KrptChainEvidence.AssertMakesNoAnchorClaim(detail, triggerId);
        return KrptDispatchResult.Ran(triggerId, envelope.CorrelationId) with { Detail = detail };
    }

    private async Task PublishAsync(KrptEnvelope envelope, bool accepted, string status,
        string? treasuryReference, string shape, CancellationToken ct)
    {
        var audit = new KrptTreasuryAudit(
            EventName(accepted ? "completed" : "refused"), envelope.CorrelationId, envelope.CausationId,
            TriggerId, envelope.OrganizationId ?? string.Empty, treasuryReference ?? string.Empty, shape,
            envelope.SourceSystem ?? string.Empty, DateTimeOffset.UtcNow, status);
        var serialized = JsonSerializer.Serialize(audit);
        KrptTreasuryEvidence.AssertMakesNoValueClaim(serialized, TriggerId);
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
            throw new OperationCanceledException("Treasury record cancelled.", ct);
        }
        catch (OperationCanceledException) when (KrptAuditDelivery.IsBoundExpiry(deadline.Token, ct))
        {
            throw KrptAuditDelivery.Timeout("Treasury audit delivery");
        }
        catch (Exception)
        {
            throw new InvalidOperationException("Treasury audit delivery unconfirmed.");
        }
    }

    /// <summary>`KRPT.TREASURY.MINT.EXECUTE` -> `krpt.treasury.mint.execute.completed`.</summary>
    private string EventName(string outcome) =>
        string.Concat("krpt.treasury.", TriggerId.AsSpan(IdPrefix.Length), ".", outcome).ToLowerInvariant();

    private static bool MatchesSpec(KrptEnvelope envelope, KrptTriggerSpec spec) =>
        envelope.Domain == spec.Domain &&
        envelope.Kind == spec.Kind &&
        envelope.Risk == spec.Risk &&
        envelope.Authorization == spec.Authorization &&
        envelope.Boundary == spec.Boundary &&
        envelope.AuditClassification == spec.AuditClassification &&
        envelope.DataClassification == spec.DataClassification;
}
