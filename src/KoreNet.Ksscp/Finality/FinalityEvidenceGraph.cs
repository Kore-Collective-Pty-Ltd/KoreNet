using System.Collections.Concurrent;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using KoreNet.Ksscp.Domain;
using KoreNet.Ksscp.Events;

namespace KoreNet.Ksscp.Finality;

/// <summary>
/// Spec §36 — append-only evidence graph. Every record is hash-chained to its
/// predecessor per KoreId: PreviousEvidenceHash → EvidenceHash. Records are never
/// mutated or deleted; contradiction is expressed by appending new evidence, never
/// by rewriting history.
/// </summary>
public interface IFinalityEvidenceGraph
{
    Task<FinalityEvidence> AppendAsync(FinalityEvidence evidence, string correlationId, CancellationToken ct = default);
    Task<IReadOnlyList<FinalityEvidence>> GetChainAsync(string koreId, CancellationToken ct = default);

    /// <summary>All KoreIds with at least one evidence item — for status aggregation.</summary>
    Task<IReadOnlyList<string>> ListKoreIdsAsync(CancellationToken ct = default);
    /// <summary>Verifies hash-chain integrity for a KoreId. False if any link is broken.</summary>
    Task<bool> VerifyChainAsync(string koreId, CancellationToken ct = default);
}

public sealed class FinalityEvidenceGraph : IFinalityEvidenceGraph
{
    private readonly ConcurrentDictionary<string, List<FinalityEvidence>> _chains = new();
    private readonly IKsscpEventSink _events;
    private long _sequence;

    public FinalityEvidenceGraph(IKsscpEventSink events)
    {
        _events = events;
    }

    public async Task<FinalityEvidence> AppendAsync(
        FinalityEvidence evidence, string correlationId, CancellationToken ct = default)
    {
        var chain = _chains.GetOrAdd(evidence.KoreId, _ => new List<FinalityEvidence>());
        FinalityEvidence stored;
        lock (chain)
        {
            var previous = chain.Count > 0 ? chain[^1] : null;
            stored = evidence with
            {
                EvidenceId = evidence.EvidenceId ?? $"EV-{evidence.KoreId}-{chain.Count + 1:D6}",
                SequenceNumber = Interlocked.Increment(ref _sequence),
                PreviousEvidenceHash = previous?.EvidenceHash ?? "GENESIS"
            };
            stored.EvidenceHash = ComputeHash(stored);
            chain.Add(stored);
        }

        await _events.EmitAsync(new KsscpEvent
        {
            EventType = KrptEvents.TruthEvidenceAppended,
            CorrelationId = correlationId,
            TimestampUtc = DateTimeOffset.UtcNow,
            Attributes = new Dictionary<string, string>
            {
                ["koreId"] = stored.KoreId,
                ["dimension"] = stored.Dimension.ToString(),
                ["observedState"] = stored.ObservedState.ToString(),
                ["authorityClass"] = stored.AuthorityClass.ToString()
            }
        }, ct);

        // Return a copy: the mutable hash fields must not expose stored evidence.
        return stored with { };
    }

    public Task<IReadOnlyList<string>> ListKoreIdsAsync(CancellationToken ct = default)
        => Task.FromResult<IReadOnlyList<string>>(_chains.Keys.ToArray());

    public Task<IReadOnlyList<FinalityEvidence>> GetChainAsync(string koreId, CancellationToken ct = default)
    {
        if (!_chains.TryGetValue(koreId, out var chain))
            return Task.FromResult<IReadOnlyList<FinalityEvidence>>(Array.Empty<FinalityEvidence>());
        lock (chain) return Task.FromResult<IReadOnlyList<FinalityEvidence>>(
            chain.Select(e => e with { }).ToArray());
    }

    public Task<bool> VerifyChainAsync(string koreId, CancellationToken ct = default)
    {
        if (!_chains.TryGetValue(koreId, out var chain))
            return Task.FromResult(false);
        lock (chain)
        {
            for (var i = 0; i < chain.Count; i++)
            {
                var expectedPrev = i == 0 ? "GENESIS" : chain[i - 1].EvidenceHash;
                if (chain[i].PreviousEvidenceHash != expectedPrev) return Task.FromResult(false);
                if (chain[i].EvidenceHash != ComputeHash(chain[i])) return Task.FromResult(false);
            }
            return Task.FromResult(true);
        }
    }

    public static string ComputeHash(FinalityEvidence e)
    {
        var canonical = JsonSerializer.Serialize(new
        {
            e.EvidenceId, e.KoreId, e.Uetr, e.CorrelationId, e.ExternalReference,
            e.MandateId, e.DelegationId, e.InstitutionId, e.BankNodeId, e.EdgeNodeId,
            e.SourceSystem, Dimension = e.Dimension.ToString(),
            ObservedState = e.ObservedState.ToString(), AuthorityClass = e.AuthorityClass.ToString(),
            e.ObservedAt, e.EffectiveAt, e.Amount, e.Currency, e.Accounts,
            e.LedgerEntryId, e.PostingId, e.JournalId, e.SettlementId,
            e.MessageHash, e.PayloadHash, e.PreviousEvidenceHash,
            e.Signature, e.SignerIdentity, e.CertificateThumbprint,
            e.Jurisdiction, e.EvidencePointer, e.SequenceNumber
        });
        return Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(canonical)));
    }
}


/// <summary>SQL-backed finality evidence chain. Registry versions serialize competing
/// appends, and registry history preserves prior snapshots. No in-process fallback.
/// Raw observations cannot establish external authority until verified ingress exists.</summary>
public sealed class MssqlFinalityEvidenceGraph : IFinalityEvidenceGraph
{
    public sealed record ChainSnapshot(string KoreId, FinalityEvidence[] Items);
    private readonly KoreNet.Ksscp.Persistence.MssqlKsscpRegistry<ChainSnapshot> _store;

    public MssqlFinalityEvidenceGraph(KoreNet.Ksscp.Persistence.MssqlKsscpRegistryFactory factory,
        IKsscpEventSink events)
    {
        _store = (KoreNet.Ksscp.Persistence.MssqlKsscpRegistry<ChainSnapshot>)
            factory.Create<ChainSnapshot>("finality-chain", events, KrptEvents.TruthEvidenceAppended);
    }

    private static FinalityEvidence Normalize(FinalityEvidence evidence) => evidence with
    {
        SequenceNumber = 0, PreviousEvidenceHash = null, EvidenceHash = null
    };

    private static void Validate(ChainSnapshot snapshot, string koreId)
    {
        if (snapshot.KoreId != koreId || snapshot.Items is null || snapshot.Items.Length == 0)
            throw new InvalidOperationException("Invalid stored finality evidence chain.");
        var ids = new HashSet<string>(StringComparer.Ordinal);
        string? previous = "GENESIS";
        for (var i = 0; i < snapshot.Items.Length; i++)
        {
            var item = snapshot.Items[i];
            if (item.KoreId != koreId || item.SequenceNumber != i + 1 ||
                string.IsNullOrWhiteSpace(item.EvidenceId) || !ids.Add(item.EvidenceId) ||
                item.PreviousEvidenceHash != previous ||
                item.EvidenceHash != FinalityEvidenceGraph.ComputeHash(item))
                throw new InvalidOperationException("Stored finality evidence chain failed integrity verification.");
            previous = item.EvidenceHash;
        }
    }

    public async Task<FinalityEvidence> AppendAsync(FinalityEvidence evidence, string correlationId,
        CancellationToken ct = default)
    {
        if (evidence.AuthorityClass != EvidenceClass.H)
            throw new InvalidOperationException("Verified institutional ingress is required for external evidence.");
        if (string.IsNullOrWhiteSpace(evidence.KoreId))
            throw new ArgumentException("KoreId is required.");
        var incoming = Normalize(evidence);
        incoming = incoming with { EvidenceId = incoming.EvidenceId ??
            "EV-" + FinalityEvidenceGraph.ComputeHash(incoming) };
        var snapshot = await _store.GetAsync(evidence.KoreId, ct);
        if (snapshot is not null) Validate(snapshot, evidence.KoreId);
        var items = snapshot?.Items ?? Array.Empty<FinalityEvidence>();
        var existing = items.FirstOrDefault(x => x.EvidenceId == incoming.EvidenceId);
        if (existing is not null)
        {
            if (Normalize(existing) != incoming)
                throw new InvalidOperationException("Evidence identifier reused with different content.");
            return existing with { };
        }
        var stored = incoming with
        {
            SequenceNumber = items.Length + 1L,
            PreviousEvidenceHash = items.LastOrDefault()?.EvidenceHash ?? "GENESIS"
        };
        stored.EvidenceHash = FinalityEvidenceGraph.ComputeHash(stored);
        var next = new ChainSnapshot(evidence.KoreId, items.Append(stored).ToArray());
        // A stale writer fails; the caller may re-read and retry evidence ingestion only.
        // Never retry an underlying payment on an evidence-store failure.
        if (snapshot is null)
            await _store.PutAsync(evidence.KoreId, next, correlationId, ct);
        else
            await _store.ReplaceAsync(evidence.KoreId, snapshot, next, correlationId, ct);
        return stored with { };
    }

    public async Task<IReadOnlyList<FinalityEvidence>> GetChainAsync(string koreId, CancellationToken ct = default)
    {
        var snapshot = await _store.GetAsync(koreId, ct);
        if (snapshot is null) return Array.Empty<FinalityEvidence>();
        Validate(snapshot, koreId);
        return snapshot.Items.Select(item => item with { }).ToArray();
    }

    public async Task<IReadOnlyList<string>> ListKoreIdsAsync(CancellationToken ct = default)
    {
        var snapshots = await _store.ListAsync(ct);
        foreach (var snapshot in snapshots) Validate(snapshot, snapshot.KoreId);
        return snapshots.Select(snapshot => snapshot.KoreId).ToArray();
    }

    public async Task<bool> VerifyChainAsync(string koreId, CancellationToken ct = default)
    {
        try { return (await GetChainAsync(koreId, ct)).Count > 0; }
        catch (InvalidOperationException) { return false; }
    }
}
