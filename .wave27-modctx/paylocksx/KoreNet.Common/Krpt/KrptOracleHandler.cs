using System.Text.Json;

namespace KoreNet.Common.Krpt;

public sealed record KrptOracleAudit(
    string EventType, string CorrelationId, string? CausationId, string TriggerId,
    string OrganizationId, string OracleReference, string ReferenceShape, string ReportedBy,
    DateTimeOffset TimestampUtc, string Status);

public interface IKrptOracleAuditSink
{
    Task PublishAsync(KrptOracleAudit audit, CancellationToken ct);
}

/// <summary>
/// Guards ORACLE observations against restating external market facts this process cannot check.
///
/// An oracle exists to assert facts that originate outside KoreNet - a price, an FX rate, how
/// many sources agreed, how old the last tick is. KoreNet.Common is a leaf project with no feed
/// client, so a handler here can verify none of them. The rule enforced is therefore naming and
/// non-assertion: no value-claiming field name, and no numeric token at all, because a number in
/// an oracle payload reads as a quoted figure whether or not anyone measured it.
/// </summary>
public static class KrptOracleEvidence
{
    /// <summary>Field names that assert a measured market fact. Refused in a payload.</summary>
    private static readonly string[] ValueClaimingNames =
    [
        "price", "prices", "priceValue", "rate", "fxRate", "exchangeRate", "spotRate", "midRate",
        "deviation", "deviationBps", "deviationPercent", "median", "mean", "confidence",
        "quorumSize", "quorumCount", "sourceCount", "staleness", "stalenessSeconds", "ageSeconds",
        "observedValue", "feedValue", "reportedPrice", "amount", "tolerance", "threshold",
    ];

    public static string DescribeShape(string? value) =>
        string.IsNullOrEmpty(value) ? "absent" : "oracle-subject-identifier-unverified";

    /// <summary>
    /// Fail-closed: throws when a payload names a measured market field, or carries any JSON
    /// number. A handler that has observed no feed may not publish a figure in either form.
    /// </summary>
    public static void AssertMakesNoMarketClaim(string? payload, string triggerId)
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
                    $"Refusing to emit an oracle observation for '{triggerId}': the payload names " +
                    $"'{name}', which asserts a market fact this handler has not observed. Publish " +
                    "'oracleReference' with priceVerifiedByHandler=false instead.");
            }
        }

        using var document = JsonDocument.Parse(payload);
        AssertNoNumber(document.RootElement, triggerId);
    }

    private static void AssertNoNumber(JsonElement element, string triggerId)
    {
        switch (element.ValueKind)
        {
            case JsonValueKind.Number:
                throw new InvalidOperationException(
                    $"Refusing to emit an oracle observation for '{triggerId}': the payload carries " +
                    $"the numeric value {element.GetRawText()}. A handler that has verified no feed " +
                    "may publish no price, rate, deviation, quorum count or age.");
            case JsonValueKind.Object:
                foreach (var property in element.EnumerateObject())
                {
                    AssertNoNumber(property.Value, triggerId);
                }

                break;
            case JsonValueKind.Array:
                foreach (var item in element.EnumerateArray())
                {
                    AssertNoNumber(item, triggerId);
                }

                break;
        }
    }
}

/// <summary>
/// Shared behaviour for the ORACLE domain. Abstract so it declares no canonical identity; each
/// trigger gets a concrete handler in KrptOracleTriggerHandlers.cs.
///
/// These RECORD that a feed event was reported by something else. Nothing here actuates: a
/// SUSPEND handler records that a suspension was reported, it never suspends an oracle, and a
/// RESTORE handler never restores one. Staleness and quorum are precisely the properties an
/// unverified observer cannot establish, so no result asserts a feed is fresh, within tolerance
/// or quorum-satisfied.
/// </summary>
public abstract class KrptOracleHandlerBase(
    KrptTriggerRegistry registry, IKrptOracleAuditSink auditSink) : IKrptTriggerHandler
{
    public const string Domain = "ORACLE";

    public abstract string TriggerId { get; }

    public async Task<KrptDispatchResult> HandleAsync(KrptEnvelope envelope, CancellationToken ct = default)
    {
        ArgumentNullException.ThrowIfNull(envelope);
        ct.ThrowIfCancellationRequested();
        var triggerId = TriggerId;

        if (!registry.TryGet(triggerId, out var spec) || spec.Domain != Domain)
            return KrptDispatchResult.Refuse(triggerId, string.Empty, KrptRefusalReason.UnknownTrigger,
                "NOT_AN_ORACLE_TRIGGER");
        if (envelope.TriggerId != triggerId)
            return KrptDispatchResult.Refuse(triggerId, string.Empty, KrptRefusalReason.EvidenceMismatch,
                "TRIGGER_MISMATCH");
        if (!MatchesSpec(envelope, spec))
            return KrptDispatchResult.Refuse(triggerId, envelope.CorrelationId, KrptRefusalReason.EvidenceMismatch,
                "INVALID_METADATA");
        // Validate only. EMERGENCY_STOP on SUSPEND and APPROVAL_REQUIRED on RESTORE are declared
        // by the catalog for the operation itself; this handler performs neither, so asking it to
        // run in an actuating mode is a request it must refuse rather than quietly downgrade.
        if (envelope.ExecutionMode != KrptExecutionMode.Validate)
            return KrptDispatchResult.Refuse(triggerId, envelope.CorrelationId,
                envelope.ExecutionMode == KrptExecutionMode.Observe
                    ? KrptRefusalReason.ObserveMode
                    : KrptRefusalReason.NotAuthorized,
                "UNSUPPORTED_MODE");

        var oracleReference = envelope.EntityId;
        var status =
            string.IsNullOrEmpty(oracleReference) ? "ORACLE_REFERENCE_MISSING"
            : string.IsNullOrEmpty(envelope.OrganizationId) ? "TENANT_MISSING"
            // The observation must name where it came from; an unsourced feed claim is
            // indistinguishable from one this process invented.
            : string.IsNullOrEmpty(envelope.SourceSystem) ? "SOURCE_SYSTEM_MISSING"
            : "ORACLE_FEED_EVENT_REPORTED";
        var accepted = status == "ORACLE_FEED_EVENT_REPORTED";
        var shape = KrptOracleEvidence.DescribeShape(oracleReference);

        await PublishAsync(envelope, accepted, status, oracleReference, shape, ct);

        if (!accepted)
            return KrptDispatchResult.Refuse(triggerId, envelope.CorrelationId,
                KrptRefusalReason.EvidenceMismatch, status);

        var detail = JsonSerializer.Serialize(new
        {
            status,
            domain = Domain,
            oracleReference,
            referenceShape = shape,
            reportedBy = envelope.SourceSystem,
            priceVerifiedByHandler = false,
            quorumVerifiedByHandler = false,
            freshnessVerifiedByHandler = false,
            oracleSuspendedByHandler = false,
            financialStateChanged = false,
            externalAuthorityVerified = false,
        });
        KrptOracleEvidence.AssertMakesNoMarketClaim(detail, triggerId);
        return KrptDispatchResult.Ran(triggerId, envelope.CorrelationId) with { Detail = detail };
    }

    private async Task PublishAsync(KrptEnvelope envelope, bool accepted, string status,
        string? oracleReference, string shape, CancellationToken ct)
    {
        var audit = new KrptOracleAudit(
            EventName(accepted ? "completed" : "refused"), envelope.CorrelationId, envelope.CausationId,
            TriggerId, envelope.OrganizationId ?? string.Empty, oracleReference ?? string.Empty, shape,
            envelope.SourceSystem ?? string.Empty, DateTimeOffset.UtcNow, status);
        KrptOracleEvidence.AssertMakesNoMarketClaim(JsonSerializer.Serialize(audit), TriggerId);

        using var deadline = CancellationTokenSource.CreateLinkedTokenSource(ct);
        deadline.CancelAfter(KrptAuditDelivery.Bound);
        try
        {
            await auditSink.PublishAsync(audit, deadline.Token).WaitAsync(deadline.Token);
            deadline.Token.ThrowIfCancellationRequested();
        }
        catch (OperationCanceledException) when (ct.IsCancellationRequested)
        {
            throw new OperationCanceledException("Oracle observation cancelled.", ct);
        }
        catch (OperationCanceledException) when (KrptAuditDelivery.IsBoundExpiry(deadline.Token, ct))
        {
            throw KrptAuditDelivery.Timeout("Oracle audit delivery");
        }
        catch (Exception)
        {
            throw new InvalidOperationException("Oracle audit delivery unconfirmed.");
        }
    }

    /// <summary>`KRPT.ORACLE.QUORUM_FAILED` -> `krpt.oracle.quorum_failed.completed`.</summary>
    private string EventName(string outcome) =>
        string.Concat("krpt.oracle.", TriggerId.AsSpan("KRPT.ORACLE.".Length), ".", outcome).ToLowerInvariant();

    private static bool MatchesSpec(KrptEnvelope envelope, KrptTriggerSpec spec) =>
        envelope.Domain == spec.Domain &&
        envelope.Kind == spec.Kind &&
        envelope.Risk == spec.Risk &&
        envelope.Authorization == spec.Authorization &&
        envelope.Boundary == spec.Boundary &&
        envelope.AuditClassification == spec.AuditClassification &&
        envelope.DataClassification == spec.DataClassification;
}
