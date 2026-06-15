using System;
using System.Collections.Generic;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Fabric.Data.Entities;
using Fabric.Data.Data;
using Common.Fabric.KoreChain;

namespace Fabric.Data.Repositories
{
    public class ULLRepository : IULLRepository
    {
        private readonly FabricDbContext _db;
        private readonly IKoreChainClient _koreChain;

        public ULLRepository(FabricDbContext db, IKoreChainClient koreChain)
        {
            _db = db;
            _koreChain = koreChain;
        }

        public async Task AddSnapshotAsync(DateTimeOffset ts, decimal ullValue, decimal aggregated, CancellationToken ct = default)
        {
            var e = new ULLSnapshotEntity
            {
                Id = Guid.Empty,
                SnapshotAt = ts.UtcDateTime,
                UllValue = ullValue,
                Aggregated = aggregated
            };
            await _db.ULLSnapshots.AddAsync(e, ct);
            await _db.SaveChangesAsync(ct);
        }

        public async Task<TamperLockCert> AnchorTamperLockAsync(string uetr, string pid, string koreId, IReadOnlyList<(string Type, string Uri, string Hash)> artifacts, CancellationToken ct = default)
        {
            var req = new AnchorRequest(uetr, pid, koreId, artifacts);
            var res = await _koreChain.AnchorTamperLockAsync(req, ct);
            var signatures = new Dictionary<string, string>
            {
                ["BW Maiden Governor"] = "SIGNED",
                ["Kore Society Sovereign DAO Cooperative"] = "SIGNED",
                ["General Benjii"] = "SIGNED",
                ["Notary Public"] = "SIGNED"
            };
            var certJson = !string.IsNullOrWhiteSpace(res.CertificateJson) ? res.CertificateJson! : JsonSerializer.Serialize(new
            {
                koreId,
                uetr,
                pid,
                anchorHash = res.AnchorHash,
                network = res.Network,
                txId = res.TxId,
                timestamp = res.Timestamp,
                artifacts
            });
            return new TamperLockCert(koreId, uetr, pid, res.AnchorHash, res.Network, res.TxId, res.Timestamp, signatures, certJson);
        }

        public Task BroadcastAsync(string koreId, string uetr, string pid, string txHash, CancellationToken ct = default)
        {
            return _koreChain.BroadcastAsync(koreId, uetr, pid, txHash, ct);
        }
    }
}
