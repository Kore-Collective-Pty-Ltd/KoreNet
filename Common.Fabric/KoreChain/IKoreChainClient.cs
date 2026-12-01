using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;

namespace Common.Fabric.KoreChain
{
    public record AnchorRequest(string Uetr, string Pid, string KoreId, IReadOnlyList<(string Type, string Uri, string Hash)> Artifacts);
    public record AnchorResult(
        string AnchorHash,
        string TxId,
        DateTimeOffset Timestamp,
        string Network,
        string? CertificateJson,
        string? AnchorType = null,
        bool? ExternallyAnchored = null,
        bool? Durable = null);

    public interface IKoreChainClient
    {
        Task<AnchorResult> AnchorTamperLockAsync(AnchorRequest request, CancellationToken ct = default);
        Task BroadcastAsync(string koreId, string uetr, string pid, string txHash, CancellationToken ct = default);
    }
}
