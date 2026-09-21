using System.Security.Cryptography;
using System.Text;

namespace KoreID.Module.Services;

/// <summary>
/// A "pairing token" produced by binding two KoreIDs together. The name "entanglement"
/// used across this service is a naming convention only — the mechanism is standard
/// HMAC-SHA256 cryptographic binding, not quantum entanglement. Two KoreIDs are
/// "entangled" when a valid pairing record exists linking them for a stated purpose.
/// </summary>
public sealed record KoreIdEntanglementRecord(
    string PairingId,
    string KoreIdA,
    string KoreIdB,
    string Purpose,
    string Nonce,
    string Token,
    DateTimeOffset CreatedAtUtc,
    bool Revoked,
    DateTimeOffset? RevokedAtUtc,
    string? RevokedReason)
{
    public int TokenVersion { get; init; } = 1;
}

public interface IKoreIdEntanglementService
{
    /// <summary>Creates a new cryptographically bound pairing between two KoreIDs.</summary>
    Task<KoreIdEntanglementRecord> EntangleAsync(string koreIdA, string koreIdB, string purpose, CancellationToken ct = default);

    /// <summary>Verifies a pairing token still binds the two KoreIDs and has not been revoked.</summary>
    Task<bool> VerifyEntanglementAsync(string pairingId, string koreIdA, string koreIdB, string token, CancellationToken ct = default);

    /// <summary>Revokes an existing pairing. Revocation is permanent.</summary>
    Task<bool> RevokeEntanglementAsync(string pairingId, string reason, CancellationToken ct = default);

    /// <summary>Returns the pairing record, or null if it does not exist.</summary>
    Task<KoreIdEntanglementRecord?> GetEntanglementAsync(string pairingId, CancellationToken ct = default);
}
