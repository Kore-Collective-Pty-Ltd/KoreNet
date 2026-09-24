using KoreAudit.Core.Models;

namespace KoreAudit.Core.Interfaces;

public interface IAuditStore
{
    Task<AuditEntry> AppendAsync(string streamId, string eventType, string payload, string payloadHash,
        string lickSignature, string lickKeyId, string? correlationId, CancellationToken ct = default);
    Task<AuditEntry?> GetEntryAsync(string eventId, CancellationToken ct = default);
    Task<IReadOnlyList<AuditEntry>> GetStreamAsync(string streamId, CancellationToken ct = default);
}

public interface IMerkleService
{
    Task<MerkleNode> BuildMerkleAsync(string windowId, DateTimeOffset windowStart, DateTimeOffset windowEnd, CancellationToken ct = default);
    Task<MerkleNode?> GetMerkleAsync(string windowId, CancellationToken ct = default);
    Task<AuditProof> GetProofAsync(string eventId, CancellationToken ct = default);
}

public interface IAnchorProvider
{
    Task<AnchorStatus> AnchorAsync(string merkleRoot, string windowId, CancellationToken ct = default);
    Task<AnchorStatus> GetStatusAsync(CancellationToken ct = default);
}
