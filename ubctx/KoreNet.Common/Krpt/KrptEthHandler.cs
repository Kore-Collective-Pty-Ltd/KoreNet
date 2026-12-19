using System.Text.Json;

namespace KoreNet.Common.Krpt;

public sealed record KrptEthAudit(
    string EventType, string CorrelationId, string? CausationId, string TriggerId,
    string OrganizationId, string ChainReference, string ReferenceShape,
    DateTimeOffset TimestampUtc, string Status);

public interface IKrptEthAuditSink
{
    Task PublishAsync(KrptEthAudit audit, CancellationToken ct);
}

/// <summary>
/// Shared behaviour for the ETH domain. Abstract so it declares no canonical identity; each
/// trigger gets a concrete handler in KrptEthTriggerHandlers.
///
/// The catalog is unusually blunt about what this domain is: "Ethereum / block-explorer
/// integration as a VERIFICATION ADAPTER only. Etherscan is evidence, never settlement authority."
/// The boundary is EXTERNAL_VERIFIED_FACT and the data is PUBLIC. Four triggers declare VALIDATE
/// and are answered in their declared mode; the four that declare OBSERVE refuse theirs.
///
/// Two deliberate departures from the other families, both because this one is an evidence
/// adapter rather than a record of somebody's business:
///
/// 1. The chain reference is emitted verbatim as <c>chainReference</c>, not pseudonymised. The
///    data is PUBLIC and a transaction hash IS the evidence - replacing it with a pseudonym would
///    leave an audit trail that cannot be checked against the chain, which defeats the adapter.
///    It is always paired with <c>onChainVerified = false</c> and its shape.
/// 2. The subject guard covers only <see cref="KrptEnvelope.ActorId"/>. An operator is a person
///    even when the chain data is not.
///
/// <see cref="KrptChainEvidence"/> carries the rest: KoreNet once stored a local HMAC digest in a
/// field called <c>tx_hash</c>, which is why settlement anchoring was believed to work for years
/// while nothing had reached the chain. A handler here has no RPC and verifies nothing, so it may
/// not use that vocabulary.
/// </summary>
public abstract class KrptEthHandlerBase(
    KrptTriggerRegistry registry, IKrptEthAuditSink auditSink) : IKrptTriggerHandler
{
    public const string Domain = "ETH";

    public abstract string TriggerId { get; }

    public async Task<KrptDispatchResult> HandleAsync(KrptEnvelope envelope, CancellationToken ct = default)
    {
        ArgumentNullException.ThrowIfNull(envelope);
        ct.ThrowIfCancellationRequested();
        var triggerId = TriggerId;

        if (!registry.TryGet(triggerId, out var spec) || spec.Domain != Domain)
            return KrptDispatchResult.Refuse(triggerId, string.Empty, KrptRefusalReason.UnknownTrigger,
                "NOT_AN_ETH_TRIGGER");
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

        var reference = envelope.EntityId;
        var status =
            string.IsNullOrEmpty(reference) ? "CHAIN_REFERENCE_MISSING"
            : string.IsNullOrEmpty(envelope.OrganizationId) ? "TENANT_MISSING"
            // An explorer reading is a claim about someone else's ledger. Unsourced, it cannot be
            // told apart from a local digest that merely looks like a transaction hash.
            : string.IsNullOrEmpty(envelope.SourceSystem) ? "SOURCE_SYSTEM_MISSING"
            : "CHAIN_OBSERVATION_RECORDED";
        var accepted = status == "CHAIN_OBSERVATION_RECORDED";
        var shape = KrptChainEvidence.DescribeShape(reference);

        await PublishAsync(envelope, accepted, status, shape, ct);

        if (!accepted)
            return KrptDispatchResult.Refuse(triggerId, envelope.CorrelationId,
                KrptRefusalReason.EvidenceMismatch, status);

        var detail = JsonSerializer.Serialize(new
        {
            status,
            domain = Domain,
            chainReference = reference,
            referenceShape = shape,
            sourceSystem = envelope.SourceSystem,
            externalReferenceShapes = envelope.ExternalSystemReferences
                .Select(KrptChainEvidence.DescribeShape).ToArray(),
            onChainVerified = false,
            chainQueriedByHandler = false,
            confirmationsCountedByHandler = false,
            contractVerifiedByHandler = false,
            settlementAuthorityClaimed = false,
            financialStateChanged = false,
            externalAuthorityVerified = false,
        });
        AssertNoRawActor(detail, envelope);
        AssertReportsNoMeasuredFigure(detail, triggerId);
        KrptPii.AssertNoRawSubject(detail, envelope);
        KrptChainEvidence.AssertMakesNoAnchorClaim(detail, triggerId);
        return KrptDispatchResult.Ran(triggerId, envelope.CorrelationId) with { Detail = detail };
    }

    private async Task PublishAsync(KrptEnvelope envelope, bool accepted, string status,
        string shape, CancellationToken ct)
    {
        var audit = new KrptEthAudit(
            EventName(accepted ? "completed" : "refused"), envelope.CorrelationId, envelope.CausationId,
            TriggerId, envelope.OrganizationId ?? string.Empty,
            envelope.EntityId ?? string.Empty, shape, DateTimeOffset.UtcNow, status);
        var serialized = JsonSerializer.Serialize(audit);
        AssertNoRawActor(serialized, envelope);
        AssertReportsNoMeasuredFigure(serialized, TriggerId);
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
            throw new OperationCanceledException("Chain observation cancelled.", ct);
        }
        catch (OperationCanceledException) when (KrptAuditDelivery.IsBoundExpiry(deadline.Token, ct))
        {
            throw KrptAuditDelivery.Timeout("Chain audit delivery");
        }
        catch (Exception)
        {
            throw new InvalidOperationException("Chain audit delivery unconfirmed.");
        }
    }

    /// <summary>
    /// Fail-closed: throws when a raw operator identifier survives into a payload. Unlike the other
    /// families this does NOT cover the entity - the chain reference is PUBLIC and is the evidence
    /// itself - but the person who triggered the lookup is not public.
    /// </summary>
    public static void AssertNoRawActor(string? payload, KrptEnvelope envelope)
    {
        ArgumentNullException.ThrowIfNull(envelope);
        if (string.IsNullOrEmpty(payload) || envelope.ActorId is not { } actor)
        {
            return;
        }

        if (actor.Length >= KrptPii.MinimumSubjectLength && payload.Contains(actor, StringComparison.Ordinal))
        {
            throw new InvalidOperationException(
                $"Refusing to emit a chain observation for '{envelope.TriggerId}': the payload " +
                "contains the raw value of 'ActorId'. Publish KrptPii.Reference(ActorId) instead.");
        }
    }

    /// <summary>
    /// Fail-closed: throws when a payload asserts settlement finality this adapter cannot confer,
    /// or a chain figure it did not read. Rejecting <see cref="JsonValueKind.Number"/> outright
    /// matters because a digit-matching regex also matches the digits inside a timestamp - and a
    /// block number is just a number.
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

    private static readonly HashSet<string> ChainMeasurementNames = new(StringComparer.OrdinalIgnoreCase)
    {
        "confirmations", "blocknumber", "blockheight", "gasused", "gasprice", "nonce",
        "value", "amount", "balance",
    };

    private static readonly HashSet<string> SettlementAuthorityNames = new(StringComparer.OrdinalIgnoreCase)
    {
        "settled", "settlementconfirmed", "finality", "final", "irreversible",
        "settlementauthority", "chainfinal", "confirmedbykorenet",
    };

    private static void Inspect(JsonElement element, string triggerId)
    {
        switch (element.ValueKind)
        {
            case JsonValueKind.Number:
                throw new InvalidOperationException(
                    $"Refusing to emit a chain observation for '{triggerId}': the payload carries a " +
                    "numeric value. This handler has no RPC and read no block, so a confirmation " +
                    "count, block number or value may not be republished as KoreNet's own.");
            case JsonValueKind.Object:
                foreach (var property in element.EnumerateObject())
                {
                    if (SettlementAuthorityNames.Contains(property.Name))
                    {
                        throw new InvalidOperationException(
                            $"Refusing to emit a chain observation for '{triggerId}': the payload names " +
                            $"'{property.Name}', which asserts settlement finality. The catalog scopes " +
                            "this domain to a verification adapter - an explorer is evidence, never " +
                            "settlement authority.");
                    }

                    if (ChainMeasurementNames.Contains(property.Name))
                    {
                        throw new InvalidOperationException(
                            $"Refusing to emit a chain observation for '{triggerId}': the payload names " +
                            $"'{property.Name}', which asserts a chain measurement this handler has not " +
                            "read. Record that a figure was reported, and by which source system.");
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

    /// <summary>`KRPT.ETH.TX.CONFIRMED` -> `krpt.eth.tx.confirmed.completed`.</summary>
    private string EventName(string outcome) =>
        string.Concat("krpt.eth.", TriggerId.AsSpan("KRPT.ETH.".Length), ".", outcome).ToLowerInvariant();

    private static bool MatchesSpec(KrptEnvelope envelope, KrptTriggerSpec spec) =>
        envelope.Domain == spec.Domain &&
        envelope.Kind == spec.Kind &&
        envelope.Risk == spec.Risk &&
        envelope.Authorization == spec.Authorization &&
        envelope.Boundary == spec.Boundary &&
        envelope.AuditClassification == spec.AuditClassification &&
        envelope.DataClassification == spec.DataClassification;
}
