using System;
using System.Collections.Generic;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Fabric.Data.Entities;
using Fabric.Data.Data;

namespace Fabric.Data.Repositories
{
    public class ULLRepository : IULLRepository
    {
        private readonly FabricDbContext _db;

        public ULLRepository(FabricDbContext db)
        {
            _db = db;
        }

        public async Task AddSnapshotAsync(DateTimeOffset ts, decimal ullValue, decimal aggregated, CancellationToken ct = default)
        {
            var e = new ULLSnapshotEntity
            {
                Id = Guid.NewGuid(),
                Timestamp = ts,
                UllValue = ullValue,
                Aggregated = aggregated
            };
            await _db.ULLSnapshots.AddAsync(e, ct);
            await _db.SaveChangesAsync(ct);
        }

        public Task<TamperLockCert> AnchorTamperLockAsync(string uetr, string pid, string koreId, IReadOnlyList<(string Type, string Uri, string Hash)> artifacts, CancellationToken ct = default)
        {
            var now = DateTimeOffset.UtcNow;
            var anchorHash = $"ANCHOR-{Guid.NewGuid():N}";
            var txId = $"TX-{Guid.NewGuid():N}";
            var certObj = new
            {
                koreId,
                uetr,
                pid,
                anchorHash,
                network = "KoreChain",
                txId,
                timestamp = now,
                artifacts
            };
            var certJson = JsonSerializer.Serialize(certObj);
            var signatures = new Dictionary<string, string>
            {
                ["BW Maiden Governor"] = "SIGNED",
                ["Kore Society Sovereign DAO Cooperative"] = "SIGNED",
                ["General Benjii"] = "SIGNED",
                ["Notary Public"] = "SIGNED"
            };
            var cert = new TamperLockCert(koreId, uetr, pid, anchorHash, "KoreChain", txId, now, signatures, certJson);
            return Task.FromResult(cert);
        }

        public Task BroadcastAsync(string koreId, string uetr, string pid, string txHash, CancellationToken ct = default)
        {
            return Task.CompletedTask;
        }
    }
}
