using System.Text.Json;
using System.Text.RegularExpressions;

namespace KoreNet.Common.Krpt;

public sealed record KrptLiquidityAudit(
    string EventType, string CorrelationId, string? CausationId, string TriggerId,
    string OrganizationId, string PoolReference, string ReferenceShape, string SourceSystem,
    DateTimeOffset TimestampUtc, string Status);

public interface IKrptLiquidityAuditSink
{
    Task PublishAsync(KrptLiquidityAudit audit, CancellationToken ct);
}

/// <summary>
/// Guards LIQUIDITY records against presenting an unmeasured figure as a liquidity fact.
///
/// This is the domain's highest-risk failure mode: a fabricated balance, buffer level, coverage
/// ratio or shortfall is indistinguishable downstream from a measured one. KoreNet has already
/// carried seeded placeholder nostro balances that were read as real holdings, and has stored a
/// local digest in a field named `tx_hash` - in both cases the naming, not the value, is what
/// made the fabrication invisible. A KRPT handler has no pool connector, no custody client and
/// no ledger, so it has measured nothing and may state nothing.
///
/// Two rules are enforced against the PARSED document rather than the raw text:
/// a property NAME that asserts a measured quantity is refused, and any numeric value anywhere
/// is refused. Name matching on the parsed document matters - a substring test over the raw JSON
/// would match this handler's own `"domain":"LIQUIDITY"` field and reject correct payloads - and
/// rejecting <see cref="JsonValueKind.Number"/> outright matters because a digit-matching regex
/// also matches the digits inside a timestamp.
/// </summary>
public static partial class KrptLiquidityEvidence
{
    /// <summary>
    /// Property names that assert a measured quantity: a balance, a level, a ratio or a
    /// threshold. Compared as whole normalized names, so this handler's own negative
    /// attestations (`balanceVerifiedByHandler`, `coverageVerifiedByHandler`) are not hits.
    /// </summary>
    private static readonly HashSet<string> MeasuredFactNames = new(StringComparer.Ordinal)
    {
        "amount", "balance", "poolbalance", "availablebalance", "clearedbalance", "ledgerbalance",
        "minimumbalance", "targetbalance", "reserveamount", "reservebalance", "seedamount",
        "withdrawalamount", "rebalanceamount", "buffer", "bufferlevel", "liquiditybuffer",
        "coverage", "coverageratio", "liquidityratio", "utilization", "utilisation", "ratio",
        "shortfall", "deficit", "surplus", "threshold", "depth", "pooldepth", "poolsize",
        "notional", "quantity", "supply", "totalsupply", "tvl", "totalvaluelocked", "price",
        "slippage", "lcr", "nsfr", "headroom", "exposure",
    };

    [GeneratedRegex("^[A-Z]{2}[0-9]{2}[A-Z0-9]{10,30}$")]
    private static partial Regex IbanShape { get; }

    [GeneratedRegex("^[0-9]{6,20}$")]
    private static partial Regex AccountNumberShape { get; }

    /// <summary>
    /// The SHAPE of a pool or nostro reference. Shape is not existence: a string that looks like
    /// an IBAN is still an unverified claim, and one that looks like nothing may still name a
    /// real pool. This exists so an audit can say what it received without disclosing it.
    /// </summary>
    public static string DescribeShape(string? value) =>
        string.IsNullOrEmpty(value) ? "absent"
        : KrptChainEvidence.LooksLikeTransactionHash(value) ? "transaction-hash-shaped-unverified"
        : IbanShape.IsMatch(value) ? "iban-shaped-unverified"
        : AccountNumberShape.IsMatch(value) ? "account-number-shaped-unverified"
        : "other";

    /// <summary>
    /// Fail-closed: throws when a payload names a measured-quantity field or carries any numeric
    /// value. Either would present a figure this handler has not measured as a liquidity fact.
    /// </summary>
    public static void AssertMakesNoLiquidityClaim(string? payload, string triggerId)
    {
        if (string.IsNullOrEmpty(payload))
        {
            return;
        }

        JsonDocument document;
        try
        {
            document = JsonDocument.Parse(payload);
        }
        catch (JsonException ex)
        {
            throw new InvalidOperationException(
                $"Refusing to emit a liquidity record for '{triggerId}': the payload is not valid " +
                $"JSON ({ex.Message}), so it cannot be checked for an unmeasured figure.");
        }

        using (document)
        {
            Inspect(document.RootElement, triggerId);
        }
    }

    /// <summary>
    /// Fail-closed: throws when a raw pool or nostro identifier survives into a payload. The
    /// LIQUIDITY domain is RESTRICTED-classified and its subject is a pool, account or nostro
    /// reference, so only the <see cref="KrptPii.Reference"/> pseudonym may be emitted.
    ///
    /// This is separate from <see cref="KrptPii.AssertNoRawSubject"/>, which engages only for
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
                    $"Refusing to emit a RESTRICTED liquidity audit for '{envelope.TriggerId}': the " +
                    $"payload contains the raw value of '{field}'. Publish " +
                    $"KrptPii.Reference({field}) instead.");
            }
        }
    }

    private static void Inspect(JsonElement element, string triggerId)
    {
        switch (element.ValueKind)
        {
            case JsonValueKind.Number:
                throw new InvalidOperationException(
                    $"Refusing to emit a liquidity record for '{triggerId}': the payload carries a " +
                    "numeric value. Nothing in the envelope substantiates a liquidity figure, so no " +
                    "balance, buffer, ratio or threshold may be republished as KoreNet's own.");
            case JsonValueKind.Object:
                foreach (var property in element.EnumerateObject())
                {
                    if (MeasuredFactNames.Contains(Normalize(property.Name)))
                    {
                        throw new InvalidOperationException(
                            $"Refusing to emit a liquidity record for '{triggerId}': the payload names " +
                            $"'{property.Name}', which asserts a balance, buffer, ratio or threshold " +
                            "this handler has not measured. Record that a figure was reported and by " +
                            "which source system instead.");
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

    private static string Normalize(string name) =>
        name.Replace("_", string.Empty, StringComparison.Ordinal)
            .Replace("-", string.Empty, StringComparison.Ordinal)
            .ToLowerInvariant();

    private static IEnumerable<(string Field, string? Value)> Subjects(KrptEnvelope envelope)
    {
        yield return (nameof(envelope.EntityId), envelope.EntityId);
        yield return (nameof(envelope.KoreId), envelope.KoreId);
        yield return (nameof(envelope.ActorId), envelope.ActorId);
    }
}

/// <summary>
/// Shared behaviour for the LIQUIDITY domain. Abstract so it declares no canonical identity; each
/// trigger gets a concrete handler below.
///
/// These RECORD that some system reported a pool lifecycle event. No handler here creates, seeds,
/// rebalances, pauses, resumes, withdraws from or reconciles a pool: KoreNet.Common is a leaf
/// project with no pool connector, no custody client and no ledger. So POOL.SEED, POOL.REBALANCE
/// and POOL.WITHDRAW - which the catalog declares CONTROLLED_EXECUTION - record only that an
/// execution was <em>reported</em> elsewhere; nothing moves and nothing is reserved.
///
/// Every accepted result carries rebalancedByHandler=false, balanceVerifiedByHandler=false,
/// financialStateChanged=false and externalAuthorityVerified=false, and
/// <see cref="KrptLiquidityEvidence.AssertMakesNoLiquidityClaim"/> refuses any payload naming a
/// measured quantity or carrying a number.
/// </summary>
public abstract class KrptLiquidityHandlerBase(
    KrptTriggerRegistry registry, IKrptLiquidityAuditSink auditSink) : IKrptTriggerHandler
{
    public const string Domain = "LIQUIDITY";

    private const string IdPrefix = "KRPT.LIQUIDITY.";

    public abstract string TriggerId { get; }

    public async Task<KrptDispatchResult> HandleAsync(KrptEnvelope envelope, CancellationToken ct = default)
    {
        ArgumentNullException.ThrowIfNull(envelope);
        ct.ThrowIfCancellationRequested();
        var triggerId = TriggerId;

        if (!registry.TryGet(triggerId, out var spec) || spec.Domain != Domain)
            return KrptDispatchResult.Refuse(triggerId, string.Empty, KrptRefusalReason.UnknownTrigger,
                "NOT_A_LIQUIDITY_TRIGGER");
        if (envelope.TriggerId != triggerId)
            return KrptDispatchResult.Refuse(triggerId, string.Empty, KrptRefusalReason.EvidenceMismatch,
                "TRIGGER_MISMATCH");
        if (!MatchesSpec(envelope, spec))
            return KrptDispatchResult.Refuse(triggerId, envelope.CorrelationId, KrptRefusalReason.EvidenceMismatch,
                "INVALID_METADATA");
        // The catalog declares VALIDATE, APPROVAL_REQUIRED, CONTROLLED_EXECUTION, EMERGENCY_STOP
        // and RECONCILE across this domain. No KRPT handler in this repository actuates, so the
        // trigger's own declared mode is refused too: accepting it would let a caller believe a
        // pool had been seeded, rebalanced, paused or drawn down.
        if (envelope.ExecutionMode != KrptExecutionMode.Validate)
            return KrptDispatchResult.Refuse(triggerId, envelope.CorrelationId,
                envelope.ExecutionMode == KrptExecutionMode.Observe
                    ? KrptRefusalReason.ObserveMode
                    : KrptRefusalReason.NotAuthorized,
                "UNSUPPORTED_MODE");

        var subject = envelope.EntityId;
        var status =
            string.IsNullOrEmpty(subject) ? "LIQUIDITY_POOL_MISSING"
            : string.IsNullOrEmpty(envelope.OrganizationId) ? "TENANT_MISSING"
            // An unsourced liquidity claim is indistinguishable from one this process invented,
            // which is exactly the shape that turned seeded balances into reported holdings.
            : string.IsNullOrEmpty(envelope.SourceSystem) ? "SOURCE_SYSTEM_MISSING"
            : "LIQUIDITY_EVENT_RECORDED";
        var accepted = status == "LIQUIDITY_EVENT_RECORDED";
        var shape = KrptLiquidityEvidence.DescribeShape(subject);

        await PublishAsync(envelope, accepted, status, subject, shape, ct);

        if (!accepted)
            return KrptDispatchResult.Refuse(triggerId, envelope.CorrelationId,
                KrptRefusalReason.EvidenceMismatch, status);

        var detail = JsonSerializer.Serialize(new
        {
            status,
            domain = Domain,
            poolReference = KrptPii.Reference(subject),
            referenceShape = shape,
            // The only fact established here is who said it, not that what they said is true.
            reportedBy = envelope.SourceSystem,
            rebalancedByHandler = false,
            balanceVerifiedByHandler = false,
            financialStateChanged = false,
            externalAuthorityVerified = false,
            seededByHandler = false,
            withdrawnByHandler = false,
            pausedByHandler = false,
            resumedByHandler = false,
            reconciledByHandler = false,
            poolStateChangedByHandler = false,
            fundsMovedByHandler = false,
            fundsReservedByHandler = false,
            coverageVerifiedByHandler = false,
            bufferVerifiedByHandler = false,
            approvalVerifiedByHandler = false,
            onChainVerified = false,
        });
        Guard(detail, envelope);
        return KrptDispatchResult.Ran(triggerId, envelope.CorrelationId) with { Detail = detail };
    }

    private async Task PublishAsync(KrptEnvelope envelope, bool accepted, string status,
        string? subject, string shape, CancellationToken ct)
    {
        var audit = new KrptLiquidityAudit(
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
            throw new OperationCanceledException("Liquidity record cancelled.", ct);
        }
        catch (OperationCanceledException) when (KrptAuditDelivery.IsBoundExpiry(deadline.Token, ct))
        {
            throw KrptAuditDelivery.Timeout("Liquidity audit delivery");
        }
        catch (Exception)
        {
            throw new InvalidOperationException("Liquidity audit delivery unconfirmed.");
        }
    }

    /// <summary>Applied to both payloads, so neither the result nor the bus can carry a claim.</summary>
    private void Guard(string payload, KrptEnvelope envelope)
    {
        KrptLiquidityEvidence.AssertMakesNoLiquidityClaim(payload, TriggerId);
        KrptLiquidityEvidence.AssertNoRawSubject(payload, envelope);
        KrptPii.AssertNoRawSubject(payload, envelope);
        KrptChainEvidence.AssertMakesNoAnchorClaim(payload, TriggerId);
    }

    /// <summary>`KRPT.LIQUIDITY.POOL.SEED` -> `krpt.liquidity.pool.seed.completed`.</summary>
    private string EventName(string outcome) =>
        string.Concat("krpt.liquidity.", TriggerId.AsSpan(IdPrefix.Length), ".", outcome).ToLowerInvariant();

    private static bool MatchesSpec(KrptEnvelope envelope, KrptTriggerSpec spec) =>
        envelope.Domain == spec.Domain &&
        envelope.Kind == spec.Kind &&
        envelope.Risk == spec.Risk &&
        envelope.Authorization == spec.Authorization &&
        envelope.Boundary == spec.Boundary &&
        envelope.AuditClassification == spec.AuditClassification &&
        envelope.DataClassification == spec.DataClassification;
}
