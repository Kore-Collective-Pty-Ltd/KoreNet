using System.Collections.Concurrent;
using System.Security.Cryptography;
using System.Text;
using KoreNet.Ksscp.Events;
using KoreNet.Qgm.Domain;
using KoreNet.Qgm.Events;

namespace KoreNet.Qgm.Genesis;

/// <summary>
/// Spec §6 / §57 — provenance fabric. Every significant datum — including every
/// observation — gets an append-only GenesisRecord carrying original hash, current
/// hash, transformation chain, authority, mandate and evidence references.
/// History is never rewritten (§15).
/// </summary>
public interface IKoreInformationGenesisFabric
{
    Task<GenesisRecord> CreateGenesisAsync(
        string koreId, string sourceAuthority, string sourceInstitution, string sourceSystem,
        string createdBy, string contentHash, string correlationId,
        string? trustAnchorId = null, string? mandateId = null, string? jurisdiction = null,
        string? classification = null, string? retentionPolicy = null,
        IReadOnlyList<string>? evidenceRefs = null, CancellationToken ct = default);

    /// <summary>Append a transformation; produces a new current hash (hash-chained).</summary>
    Task<GenesisRecord> RecordTransformationAsync(
        string genesisId, string transformedBy, string policy, string description,
        string correlationId, CancellationToken ct = default);

    Task<GenesisRecord?> GetAsync(string genesisId, CancellationToken ct = default);
    Task<IReadOnlyList<GenesisRecord>> ForKoreIdAsync(string koreId, CancellationToken ct = default);
}

public sealed class KoreInformationGenesisFabric : IKoreInformationGenesisFabric
{
    private readonly IKsscpEventSink _events;
    private readonly ConcurrentDictionary<string, GenesisRecord> _records = new();
    private readonly ConcurrentDictionary<string, List<string>> _byKoreId = new();
    private readonly ConcurrentDictionary<string, string> _chainTip = new(); // koreId -> last record hash

    public KoreInformationGenesisFabric(IKsscpEventSink events) => _events = events;

    public async Task<GenesisRecord> CreateGenesisAsync(
        string koreId, string sourceAuthority, string sourceInstitution, string sourceSystem,
        string createdBy, string contentHash, string correlationId,
        string? trustAnchorId = null, string? mandateId = null, string? jurisdiction = null,
        string? classification = null, string? retentionPolicy = null,
        IReadOnlyList<string>? evidenceRefs = null, CancellationToken ct = default)
    {
        var genesisId = $"GEN-{Guid.NewGuid():N}"[..24].ToUpperInvariant();
        // Hash-chain to the KoreID's previous genesis record so provenance order
        // is tamper-evident.
        _chainTip.TryGetValue(koreId, out var prev);
        var originalHash = Hash($"{prev ?? "ROOT"}|{contentHash}");
        var record = new GenesisRecord
        {
            GenesisId = genesisId,
            KoreId = koreId,
            SourceAuthority = sourceAuthority,
            SourceInstitution = sourceInstitution,
            SourceSystem = sourceSystem,
            CreatedAt = DateTimeOffset.UtcNow,
            CreatedBy = createdBy,
            OriginalHash = originalHash,
            CurrentHash = originalHash,
            TrustAnchorId = trustAnchorId,
            MandateId = mandateId,
            Jurisdiction = jurisdiction,
            Classification = classification,
            RetentionPolicy = retentionPolicy,
            EvidenceReferences = evidenceRefs ?? Array.Empty<string>()
        };
        _records[genesisId] = record;
        _chainTip[koreId] = originalHash;
        _byKoreId.AddOrUpdate(koreId,
            _ => new List<string> { genesisId },
            (_, l) => { lock (l) l.Add(genesisId); return l; });

        await Emit(QgmKrptEvents.GenesisCreated, correlationId,
            ("genesisId", genesisId), ("koreId", koreId), ("sourceSystem", sourceSystem));
        return record;
    }

    public async Task<GenesisRecord> RecordTransformationAsync(
        string genesisId, string transformedBy, string policy, string description,
        string correlationId, CancellationToken ct = default)
    {
        if (!_records.TryGetValue(genesisId, out var prior))
            throw new InvalidOperationException($"Genesis record {genesisId} not found — fail closed");

        var step = new GenesisTransformation
        {
            TransformedBy = transformedBy,
            Policy = policy,
            At = DateTimeOffset.UtcNow,
            Description = description,
            ResultingHash = Hash($"{prior.CurrentHash}|{transformedBy}|{policy}|{description}")
        };
        var updated = prior with
        {
            CurrentHash = step.ResultingHash,
            TransformationChain = prior.TransformationChain.Append(step).ToArray()
        };
        _records[genesisId] = updated;
        _chainTip[prior.KoreId] = step.ResultingHash;

        await Emit(QgmKrptEvents.GenesisTransformationRecorded, correlationId,
            ("genesisId", genesisId), ("koreId", prior.KoreId), ("by", transformedBy));
        return updated;
    }

    public Task<GenesisRecord?> GetAsync(string genesisId, CancellationToken ct = default)
        => Task.FromResult(_records.TryGetValue(genesisId, out var r) ? r : null);

    public Task<IReadOnlyList<GenesisRecord>> ForKoreIdAsync(string koreId, CancellationToken ct = default)
    {
        var list = new List<GenesisRecord>();
        if (_byKoreId.TryGetValue(koreId, out var ids))
            lock (ids)
                foreach (var id in ids)
                    if (_records.TryGetValue(id, out var r))
                        list.Add(r);
        return Task.FromResult<IReadOnlyList<GenesisRecord>>(list);
    }

    private static string Hash(string input)
        => Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(input)));

    private ValueTask Emit(string type, string correlationId, params (string Key, string Value)[] attrs)
        => _events.EmitAsync(new KsscpEvent
        {
            EventType = type,
            CorrelationId = correlationId,
            TimestampUtc = DateTimeOffset.UtcNow,
            Attributes = attrs.ToDictionary(a => a.Key, a => a.Value)
        });
}
