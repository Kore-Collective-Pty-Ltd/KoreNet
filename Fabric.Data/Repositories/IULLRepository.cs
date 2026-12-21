using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;

namespace Fabric.Data.Repositories
{
    public interface IULLRepository
    {
        Task AddSnapshotAsync(DateTimeOffset ts, decimal ullValue, decimal aggregated, CancellationToken ct = default);
        Task<TamperLockCert> AnchorTamperLockAsync(string uetr, string pid, string koreId, IReadOnlyList<(string Type, string Uri, string Hash)> artifacts, CancellationToken ct = default);
        Task BroadcastAsync(string koreId, string uetr, string pid, string txHash, CancellationToken ct = default);
    }

    public record TamperLockCert(
        string KoreId,
        string Uetr,
        string Pid,
        string AnchorHash,
        string Network,
        string TxId,
        DateTimeOffset Timestamp,
        IReadOnlyDictionary<string, string> Signatures,
        string CertificateJson,
        string? AnchorType = null,
        bool? ExternallyAnchored = null,
        bool? Durable = null);
}
