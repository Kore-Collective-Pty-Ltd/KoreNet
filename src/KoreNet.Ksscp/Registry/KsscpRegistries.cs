using System.Collections.Concurrent;
using System.Text.Json;
using KoreNet.Ksscp.Domain;
using KoreNet.Ksscp.Events;

namespace KoreNet.Ksscp.Registry;

/// <summary>A registry record with no bespoke domain model yet — id + JSON payload.</summary>
public sealed record RegistryRecord
{
    public required string Id { get; init; }
    public required string Kind { get; init; }
    public required JsonDocument Payload { get; init; }
    public DateTimeOffset IssuedAt { get; init; } = DateTimeOffset.UtcNow;
    public bool Revoked { get; set; }
}

public sealed record TenantRecord
{
    public required string TenantId { get; init; }
    public required string InstitutionId { get; init; }
    public string? EntraTenantId { get; init; }
    public bool Active { get; init; } = true;
}

public sealed record CertificateRecord
{
    public required string Thumbprint { get; init; }
    public required string Subject { get; init; }
    public required string Issuer { get; init; }
    public required DateTimeOffset NotBefore { get; init; }
    public required DateTimeOffset NotAfter { get; init; }
    public bool Revoked { get; set; }
    public bool IsValidAt(DateTimeOffset now) => !Revoked && NotBefore <= now && now < NotAfter;
}

public sealed record ApNumberRecord
{
    public required string ApNumber { get; init; }
    public required string ParticipantId { get; init; }
    public string? Scheme { get; init; }
    public bool Active { get; init; } = true;
}

public sealed record WhitelistEntry
{
    public required string EntryId { get; init; }
    public required string TenantId { get; init; }
    public required string Principal { get; init; }
    public IReadOnlySet<string> Scopes { get; init; } = new HashSet<string>();
    public bool Active { get; set; } = true;
}

public sealed record RevocationRecord
{
    public required string RevocationId { get; init; }
    public required string TargetKind { get; init; }
    public required string TargetId { get; init; }
    public required DateTimeOffset RevokedAt { get; init; }
    public required string Reason { get; init; }
    public required string RevokedBy { get; init; }
}

/// <summary>A KSSCP registry: append, look up, list, revoke. Writes emit events.</summary>
public interface IKsscpRegistry<T>
{
    string Name { get; }
    Task<T?> GetAsync(string id, CancellationToken ct = default);
    Task<IReadOnlyList<T>> ListAsync(CancellationToken ct = default);
    Task PutAsync(string id, T record, string correlationId, CancellationToken ct = default);
    Task ReplaceAsync(string id, T original, T updated, string correlationId, CancellationToken ct = default)
        => PutAsync(id, updated, correlationId, ct);
}

public sealed class InMemoryKsscpRegistry<T> : IKsscpRegistry<T>
{
    private readonly ConcurrentDictionary<string, T> _records = new(StringComparer.OrdinalIgnoreCase);
    private readonly IKsscpEventSink _events;
    private readonly string _eventType;

    public string Name { get; }

    public InMemoryKsscpRegistry(string name, IKsscpEventSink events, string? eventType = null)
    {
        Name = name;
        _events = events;
        _eventType = eventType ?? $"KRPT.REGISTRY.{name.ToUpperInvariant()}_CHANGED";
    }

    public Task<T?> GetAsync(string id, CancellationToken ct = default)
        => Task.FromResult(_records.TryGetValue(id, out var r) ? r : default);

    public Task<IReadOnlyList<T>> ListAsync(CancellationToken ct = default)
        => Task.FromResult<IReadOnlyList<T>>(_records.Values.ToArray());

    public async Task PutAsync(string id, T record, string correlationId, CancellationToken ct = default)
    {
        _records[id] = record;
        await _events.EmitAsync(new KsscpEvent
        {
            EventType = _eventType,
            CorrelationId = correlationId,
            TimestampUtc = DateTimeOffset.UtcNow,
            Attributes = new Dictionary<string, string> { ["registry"] = Name, ["recordId"] = id }
        }, ct);
    }
}

/// <summary>
/// Spec §11 — the KSSCP registry set. Typed registries where a domain model exists,
/// generic registries otherwise. All fail-closed: absence of a record means absence
/// of authority.
/// </summary>
public sealed class KsscpRegistries
{
    private readonly IKsscpEventSink _events;
    private readonly ConcurrentDictionary<string, IKsscpRegistry<RegistryRecord>> _generic = new();

    public IKsscpRegistry<Participant> Institution { get; }
    public IKsscpRegistry<CountrySovereigntyBoundary> Country { get; }
    public IKsscpRegistry<KingdomAuthorityBoundary> Kingdom { get; }
    public IKsscpRegistry<Participant> Community { get; }
    public IKsscpRegistry<TenantRecord> Tenant { get; }
    public IKsscpRegistry<NodeIdentity> Node { get; }
    public IKsscpRegistry<NodePairingIdentity> Trust { get; }
    public IKsscpRegistry<CertificateRecord> Certificate { get; }
    public IKsscpRegistry<Mandate> Mandate { get; }
    public IKsscpRegistry<DelegationRecord> Delegation { get; }
    public IKsscpRegistry<Participant> Participant { get; }
    public IKsscpRegistry<ApNumberRecord> ApNumber { get; }
    public IKsscpRegistry<WhitelistEntry> Whitelist { get; }
    public IKsscpRegistry<RevocationRecord> Revocation { get; }
    public IKsscpRegistry<StakeholderInterest> StakeholderInterest { get; }
    public IKsscpRegistry<FinalityEvidence> Evidence { get; }

    private readonly Persistence.IKsscpRegistryFactory _factory;

    public KsscpRegistries(IKsscpEventSink events, Persistence.IKsscpRegistryFactory? factory = null)
    {
        _events = events;
        _factory = factory ?? new Persistence.InMemoryKsscpRegistryFactory();
        Institution = _factory.Create<Participant>("institution", events);
        Country = _factory.Create<CountrySovereigntyBoundary>("country", events, KrptEvents.SovereigntyBoundaryValidated);
        Kingdom = _factory.Create<KingdomAuthorityBoundary>("kingdom", events, KrptEvents.SovereigntyBoundaryValidated);
        Community = _factory.Create<Participant>("community", events);
        Tenant = _factory.Create<TenantRecord>("tenant", events);
        Node = _factory.Create<NodeIdentity>("node", events, KrptEvents.TrustNodePaired);
        Trust = _factory.Create<NodePairingIdentity>("trust", events, KrptEvents.TrustNodePaired);
        Certificate = _factory.Create<CertificateRecord>("certificate", events, KrptEvents.TrustCertificateRevoked);
        Mandate = _factory.Create<Mandate>("mandate", events, KrptEvents.GovernanceMandateIssued);
        Delegation = _factory.Create<DelegationRecord>("delegation", events, KrptEvents.GovernanceDelegationIssued);
        Participant = _factory.Create<Participant>("participant", events);
        ApNumber = _factory.Create<ApNumberRecord>("apnumber", events);
        Whitelist = _factory.Create<WhitelistEntry>("whitelist", events, KrptEvents.TrustWhitelistChanged);
        Revocation = _factory.Create<RevocationRecord>("revocation", events);
        StakeholderInterest = _factory.Create<StakeholderInterest>("stakeholderinterest", events);
        Evidence = _factory.Create<FinalityEvidence>("evidence", events, KrptEvents.TruthEvidenceAppended);
    }

    /// <summary>Generic registries from spec §11 that have no bespoke model.</summary>
    public IKsscpRegistry<RegistryRecord> Generic(string name)
        => _generic.GetOrAdd(name, n => _factory.Create<RegistryRecord>(n, _events));

    public IKsscpRegistry<RegistryRecord> Treasury => Generic("treasury");
    public IKsscpRegistry<RegistryRecord> Settlement => Generic("settlement");
    public IKsscpRegistry<RegistryRecord> Ledger => Generic("ledger");
    public IKsscpRegistry<RegistryRecord> Endpoint => Generic("endpoint");
    public IKsscpRegistry<RegistryRecord> Capability => Generic("capability");
    public IKsscpRegistry<RegistryRecord> Jurisdiction => Generic("jurisdiction");
    public IKsscpRegistry<RegistryRecord> Policy => Generic("policy");
    public IKsscpRegistry<RegistryRecord> FinalityPolicy => Generic("finalitypolicy");
    public IKsscpRegistry<RegistryRecord> Communication => Generic("communication");
    public IKsscpRegistry<RegistryRecord> ConstitutionalPolicy => Generic("constitutionalpolicy");
}
