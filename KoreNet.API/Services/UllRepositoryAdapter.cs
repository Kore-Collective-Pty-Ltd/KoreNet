using System.Text.Json;
using Common.Fabric.KoreChain;
using Fabric.Data.Data;
using Fabric.Data.Entities;
using Fabric.Data.Repositories;

namespace KoreNet.API.Services;

public sealed class UllRepositoryAdapter : IULLRepository
{
    private readonly FabricDbContext _db;
    private readonly IKoreChainClient _koreChain;

    public UllRepositoryAdapter(FabricDbContext db, IKoreChainClient koreChain)
    {
        _db = db;
        _koreChain = koreChain;
    }

    public async Task AddSnapshotAsync(
        DateTimeOffset timestamp,
        decimal ullValue,
        decimal aggregated,
        CancellationToken ct = default)
    {
        var snapshot = new ULLSnapshotEntity
        {
            Id = Guid.Empty,
            SnapshotAt = timestamp.UtcDateTime,
            UllValue = ullValue,
            Aggregated = aggregated
        };
        await _db.ULLSnapshots.AddAsync(snapshot, ct);
        await _db.SaveChangesAsync(ct);
    }

    public async Task<TamperLockCert> AnchorTamperLockAsync(
        string uetr,
        string pid,
        string koreId,
        IReadOnlyList<(string Type, string Uri, string Hash)> artifacts,
        CancellationToken ct = default)
    {
        var result = await _koreChain.AnchorTamperLockAsync(
            new AnchorRequest(uetr, pid, koreId, artifacts),
            ct);
        var signatures = new Dictionary<string, string>
        {
            ["BW Maiden Governor"] = "SIGNED",
            ["Kore Society Sovereign DAO Cooperative"] = "SIGNED",
            ["General Benjii"] = "SIGNED",
            ["Notary Public"] = "SIGNED"
        };
        var certificateJson = !string.IsNullOrWhiteSpace(result.CertificateJson)
            ? result.CertificateJson
            : JsonSerializer.Serialize(new
            {
                koreId,
                uetr,
                pid,
                anchorHash = result.AnchorHash,
                network = result.Network,
                txId = result.TxId,
                timestamp = result.Timestamp,
                artifacts
            });

        return new TamperLockCert(
            koreId,
            uetr,
            pid,
            result.AnchorHash,
            result.Network,
            result.TxId,
            result.Timestamp,
            signatures,
            certificateJson,
            result.AnchorType,
            result.ExternallyAnchored,
            result.Durable);
    }

    public Task BroadcastAsync(
        string koreId,
        string uetr,
        string pid,
        string transactionHash,
        CancellationToken ct = default) =>
        _koreChain.BroadcastAsync(koreId, uetr, pid, transactionHash, ct);
}
