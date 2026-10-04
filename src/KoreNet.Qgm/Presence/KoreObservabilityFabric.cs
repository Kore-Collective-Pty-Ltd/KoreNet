using System.Collections.Concurrent;
using KoreNet.Ksscp.Events;
using KoreNet.Qgm.Domain;
using KoreNet.Qgm.Entanglement;
using KoreNet.Qgm.Events;
using KoreNet.Qgm.Genesis;

namespace KoreNet.Qgm.Presence;

/// <summary>Spec §14 — the behaviour a subject presents under a given observation context.</summary>
public enum ObservationBehaviour
{
    /// <summary>Unobserved — passive state, no disclosure.</summary>
    Passive,
    /// <summary>Disclose authorised facets at normal assurance.</summary>
    DiscloseAuthorised,
    /// <summary>Disclose only public/minimum facets.</summary>
    MinimumDisclosure,
    /// <summary>Evidence facets permitted by an investigation mandate.</summary>
    EvidenceDisclosure,
    /// <summary>Require step-up attestation before any disclosure.</summary>
    ChallengeRequired
}

/// <summary>
/// Spec §13–§15 — the observability fabric: who is observing which KoreID, under
/// what context, and what behaviour projection applies. Implemented through
/// policy tables, not metaphysics; observation changes behaviour and disclosure —
/// never history (append-only observation store).
/// </summary>
public interface IKoreObservabilityFabric
{
    /// <summary>Registers/updates the observer's current observation of a subject.</summary>
    Task RecordObservationContextAsync(string subjectKoreId, ObservationContext context, string correlationId, CancellationToken ct = default);
    Task<IReadOnlyList<ObservationContext>> ObserversOfAsync(string subjectKoreId, CancellationToken ct = default);
    /// <summary>Spec §14 — the policy-projected behaviour for this observer on this subject.</summary>
    ObservationBehaviour ProjectBehaviour(ObservationContext context);
    /// <summary>Facet types an observer may see of the subject under this context.</summary>
    Task<IReadOnlySet<KoreIdFacetType>> ProjectFacetsAsync(
        string subjectKoreId, ObservationContext context, CancellationToken ct = default);
    Task<IReadOnlyList<ObservationRecord>> ObservationHistoryAsync(string subjectKoreId, CancellationToken ct = default);
}

public sealed class KoreObservabilityFabric : IKoreObservabilityFabric
{
    private readonly IKoreEntanglementFabric _entanglements;
    private readonly IKoreInformationGenesisFabric _genesis;
    private readonly IKsscpEventSink _events;
    private readonly ConcurrentDictionary<string, ConcurrentDictionary<string, ObservationContext>> _observers = new();

    /// <summary>Spec §14 — observer class → default facet families it may request.</summary>
    private static readonly IReadOnlyDictionary<ObserverClass, ISet<KoreIdFacetType>> ObserverFacetProfiles =
        new Dictionary<ObserverClass, ISet<KoreIdFacetType>>
        {
            [ObserverClass.BankNode] = new HashSet<KoreIdFacetType>
            {
                KoreIdFacetType.Bic, KoreIdFacetType.BankAccountNumber, KoreIdFacetType.Iban,
                KoreIdFacetType.ParticipantNumber, KoreIdFacetType.Uetr, KoreIdFacetType.EndToEndId,
                KoreIdFacetType.TransactionId, KoreIdFacetType.SettlementReference,
                KoreIdFacetType.PostingId, KoreIdFacetType.JournalId, KoreIdFacetType.CorrelationId
            },
            [ObserverClass.Treasury] = new HashSet<KoreIdFacetType>
            {
                KoreIdFacetType.BankAccountNumber, KoreIdFacetType.Iban, KoreIdFacetType.WalletAddress,
                KoreIdFacetType.SettlementReference, KoreIdFacetType.CsdReference,
                KoreIdFacetType.DltTransactionId, KoreIdFacetType.CorrelationId
            },
            [ObserverClass.SettlementSystem] = new HashSet<KoreIdFacetType>
            {
                KoreIdFacetType.SettlementReference, KoreIdFacetType.Uetr, KoreIdFacetType.TransactionId,
                KoreIdFacetType.RtgsParticipantId, KoreIdFacetType.ClearingMemberId,
                KoreIdFacetType.CsdReference, KoreIdFacetType.DltTransactionId
            },
            [ObserverClass.LedgerService] = new HashSet<KoreIdFacetType>
            {
                KoreIdFacetType.PostingId, KoreIdFacetType.JournalId, KoreIdFacetType.TransactionId,
                KoreIdFacetType.CorrelationId
            },
            [ObserverClass.Regulator] = new HashSet<KoreIdFacetType>
            {
                KoreIdFacetType.Lei, KoreIdFacetType.Bic, KoreIdFacetType.Uetr,
                KoreIdFacetType.TransactionId, KoreIdFacetType.SettlementReference
            },
            [ObserverClass.Audit] = new HashSet<KoreIdFacetType>
            {
                KoreIdFacetType.CorrelationId, KoreIdFacetType.Uetr, KoreIdFacetType.TransactionId,
                KoreIdFacetType.ServiceBusMessageId, KoreIdFacetType.EventGridEventId,
                KoreIdFacetType.EventHubOffset
            },
            [ObserverClass.Operations] = new HashSet<KoreIdFacetType>
            {
                KoreIdFacetType.CorrelationId, KoreIdFacetType.Uetr, KoreIdFacetType.TransactionId,
                KoreIdFacetType.NodeId, KoreIdFacetType.TenantId
            },
            [ObserverClass.SuperNode] = new HashSet<KoreIdFacetType>
            {
                KoreIdFacetType.NodeId, KoreIdFacetType.TenantId, KoreIdFacetType.CertificateId,
                KoreIdFacetType.CorrelationId
            },
            [ObserverClass.EdgeNode] = new HashSet<KoreIdFacetType>
            {
                KoreIdFacetType.ScopedAlias, KoreIdFacetType.CorrelationId, KoreIdFacetType.Uetr
            },
            [ObserverClass.TrustedApplication] = new HashSet<KoreIdFacetType>
            {
                KoreIdFacetType.CorrelationId, KoreIdFacetType.ScopedAlias
            },
            [ObserverClass.Unknown] = new HashSet<KoreIdFacetType>
            {
                KoreIdFacetType.Bic, KoreIdFacetType.Lei // public/minimum only
            }
        };

    public KoreObservabilityFabric(
        IKoreEntanglementFabric entanglements,
        IKoreInformationGenesisFabric genesis,
        IKsscpEventSink events)
    {
        _entanglements = entanglements;
        _genesis = genesis;
        _events = events;
    }

    public async Task RecordObservationContextAsync(
        string subjectKoreId, ObservationContext context, string correlationId, CancellationToken ct = default)
    {
        var map = _observers.GetOrAdd(subjectKoreId, _ => new ConcurrentDictionary<string, ObservationContext>());
        var isNew = !map.ContainsKey(context.ObserverKoreId);
        map[context.ObserverKoreId] = context;

        // Spec §57 — every observation becomes information genesis.
        await _genesis.CreateGenesisAsync(
            subjectKoreId, context.ObserverKoreId, context.ObserverType.ToString(),
            context.Node ?? "unknown-node", context.ObserverKoreId,
            $"obs|{subjectKoreId}|{context.ObserverKoreId}|{context.Timestamp:O}",
            correlationId, mandateId: context.ObserverMandate,
            jurisdiction: context.Jurisdiction, ct: ct);

        await _events.EmitAsync(new KsscpEvent
        {
            EventType = isNew ? QgmKrptEvents.ObservationStarted : QgmKrptEvents.ObservationCompleted,
            CorrelationId = correlationId,
            TimestampUtc = DateTimeOffset.UtcNow,
            Attributes = new Dictionary<string, string>
            {
                ["subject"] = subjectKoreId,
                ["observer"] = context.ObserverKoreId,
                ["observerType"] = context.ObserverType.ToString()
            }
        }, ct);
    }

    public Task<IReadOnlyList<ObservationContext>> ObserversOfAsync(string subjectKoreId, CancellationToken ct = default)
        => Task.FromResult<IReadOnlyList<ObservationContext>>(
            _observers.TryGetValue(subjectKoreId, out var m) ? m.Values.ToArray() : Array.Empty<ObservationContext>());

    public ObservationBehaviour ProjectBehaviour(ObservationContext context)
        => context.ObserverType switch
        {
            ObserverClass.Unknown => ObservationBehaviour.MinimumDisclosure,
            ObserverClass.Regulator or ObserverClass.Audit
                when context.ObserverMandate is not null => ObservationBehaviour.EvidenceDisclosure,
            _ when string.Equals(context.RiskState, "ELEVATED", StringComparison.OrdinalIgnoreCase)
                => ObservationBehaviour.ChallengeRequired,
            _ => ObservationBehaviour.DiscloseAuthorised
        };

    public async Task<IReadOnlySet<KoreIdFacetType>> ProjectFacetsAsync(
        string subjectKoreId, ObservationContext context, CancellationToken ct = default)
    {
        var profile = ObserverFacetProfiles.TryGetValue(context.ObserverType, out var p)
            ? p : ObserverFacetProfiles[ObserverClass.Unknown];
        var projected = new HashSet<KoreIdFacetType>(profile);

        // Entanglement grants widen the projection — but only inside what the
        // observer class profile could ever carry, and only for requested types.
        var ent = await _entanglements.FindBetweenAsync(context.ObserverKoreId, subjectKoreId, ct);
        if (ent is not null && ent.IsEffective(DateTimeOffset.UtcNow))
            projected.IntersectWith(ent.AllowedFacets.Count == 0 ? projected : ent.AllowedFacets);
        else
            projected.IntersectWith(ObserverFacetProfiles[ObserverClass.Unknown]);

        if (context.RequestedFacets.Count > 0)
            projected.IntersectWith(context.RequestedFacets);
        return projected;
    }

    public async Task<IReadOnlyList<ObservationRecord>> ObservationHistoryAsync(string subjectKoreId, CancellationToken ct = default)
        => await _entanglements.ObservationsForAsync(subjectKoreId, ct);
}
