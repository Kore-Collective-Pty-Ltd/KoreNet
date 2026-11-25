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
