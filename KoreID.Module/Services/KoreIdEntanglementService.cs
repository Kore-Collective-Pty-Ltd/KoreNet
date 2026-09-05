using System.Collections.Concurrent;
using System.Security.Cryptography;
using System.Text;
using Common.Fabric.Audit;
using Common.Fabric.Logging;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace KoreID.Module.Services;

/// <summary>
/// Cryptographically binds two KoreIDs together ("entanglement" is a naming convention
/// for this pairing mechanism, not literal quantum entanglement). Uses HMAC-SHA256 keyed
/// with a Key Vault-sourced secret; fails closed if the key is not configured. Pairing
/// state is held in-memory for this instance; callers requiring durability across
/// restarts must back this with a real data store via a future migration of the same
/// interface.
/// </summary>
public sealed class KoreIdEntanglementService : IKoreIdEntanglementService
{
    private const string HmacKeyConfigKey = "KoreId:EntanglementHmacKey";
    private const string HmacKeyEnvVar = "KOREID_ENTANGLEMENT_HMAC_KEY";

    private readonly ILogger<KoreIdEntanglementService> _logger;
    private readonly IAuditTrail _auditTrail;
    private readonly IStructuredLogger _structuredLogger;
    private readonly byte[] _hmacKey;
    private readonly ConcurrentDictionary<string, KoreIdEntanglementRecord> _pairings = new();

    public KoreIdEntanglementService(
        ILogger<KoreIdEntanglementService> logger,
        IAuditTrail auditTrail,
        IStructuredLogger structuredLogger,
        IConfiguration configuration)
    {
        _logger = logger ?? throw new ArgumentNullException(nameof(logger));
        _auditTrail = auditTrail ?? throw new ArgumentNullException(nameof(auditTrail));
        _structuredLogger = structuredLogger ?? throw new ArgumentNullException(nameof(structuredLogger));

        var keyMaterial = configuration[HmacKeyConfigKey]
            ?? Environment.GetEnvironmentVariable(HmacKeyEnvVar);
        if (string.IsNullOrWhiteSpace(keyMaterial))
        {
            throw new InvalidOperationException(
                $"KoreID entanglement HMAC key is not configured. Set '{HmacKeyConfigKey}' " +
                $"(from Key Vault) or '{HmacKeyEnvVar}'. Refusing to operate with no key " +
                "rather than fall back to a default.");
        }

        _hmacKey = Encoding.UTF8.GetBytes(keyMaterial);
    }

    public async Task<KoreIdEntanglementRecord> EntangleAsync(
        string koreIdA, string koreIdB, string purpose, CancellationToken ct = default)
    {
        if (string.IsNullOrWhiteSpace(koreIdA)) throw new ArgumentException("koreIdA is required", nameof(koreIdA));
        if (string.IsNullOrWhiteSpace(koreIdB)) throw new ArgumentException("koreIdB is required", nameof(koreIdB));
        if (string.IsNullOrWhiteSpace(purpose)) throw new ArgumentException("purpose is required", nameof(purpose));
        if (string.Equals(koreIdA, koreIdB, StringComparison.Ordinal))
        {
            throw new InvalidOperationException("A KoreID cannot be entangled with itself.");
        }

        var pairingId = Guid.NewGuid().ToString("N");
        var nonce = Convert.ToHexString(RandomNumberGenerator.GetBytes(16));
        var createdAtUtc = DateTimeOffset.UtcNow;
        var token = ComputeToken(pairingId, koreIdA, koreIdB, purpose, nonce, createdAtUtc);

        var record = new KoreIdEntanglementRecord(
            pairingId, koreIdA, koreIdB, purpose, nonce, token, createdAtUtc, Revoked: false, null, null);

        if (!_pairings.TryAdd(pairingId, record))
        {
            throw new InvalidOperationException($"Pairing id collision for '{pairingId}'.");
        }

        await _structuredLogger.LogInformationAsync("KoreIdEntanglement.Entangle",
            new { pairingId, koreIdA, koreIdB, purpose });
        await _auditTrail.LogAsync("KoreIdEntanglement.Created",
            new { pairingId, koreIdA, koreIdB, purpose, createdAtUtc });

        return record;
    }

    public Task<bool> VerifyEntanglementAsync(
        string pairingId, string koreIdA, string koreIdB, string token, CancellationToken ct = default)
    {
        if (!_pairings.TryGetValue(pairingId, out var record))
        {
            return Task.FromResult(false);
        }

        if (record.Revoked)
        {
            return Task.FromResult(false);
        }

        var idsMatch =
            (record.KoreIdA == koreIdA && record.KoreIdB == koreIdB) ||
            (record.KoreIdA == koreIdB && record.KoreIdB == koreIdA);
        if (!idsMatch)
        {
            return Task.FromResult(false);
        }

        var expectedToken = ComputeToken(
            record.PairingId, record.KoreIdA, record.KoreIdB, record.Purpose, record.Nonce, record.CreatedAtUtc);

        var expectedBytes = Encoding.UTF8.GetBytes(expectedToken);
        var actualBytes = Encoding.UTF8.GetBytes(token ?? string.Empty);
        var isValid = expectedBytes.Length == actualBytes.Length
            && CryptographicOperations.FixedTimeEquals(expectedBytes, actualBytes);

        return Task.FromResult(isValid);
    }

    public async Task<bool> RevokeEntanglementAsync(string pairingId, string reason, CancellationToken ct = default)
    {
        if (!_pairings.TryGetValue(pairingId, out var existing))
        {
            return false;
        }

        var revoked = existing with
        {
            Revoked = true,
            RevokedAtUtc = DateTimeOffset.UtcNow,
            RevokedReason = reason,
        };

        _pairings[pairingId] = revoked;

        await _structuredLogger.LogInformationAsync("KoreIdEntanglement.Revoke", new { pairingId, reason });
        await _auditTrail.LogAsync("KoreIdEntanglement.Revoked", new { pairingId, reason, revokedAtUtc = revoked.RevokedAtUtc });

        return true;
    }

    public Task<KoreIdEntanglementRecord?> GetEntanglementAsync(string pairingId, CancellationToken ct = default)
    {
        _pairings.TryGetValue(pairingId, out var record);
        return Task.FromResult(record);
    }

    private string ComputeToken(
        string pairingId, string koreIdA, string koreIdB, string purpose, string nonce, DateTimeOffset createdAtUtc)
    {
        var payload = $"{pairingId}|{koreIdA}|{koreIdB}|{purpose}|{nonce}|{createdAtUtc:O}";
        var payloadBytes = Encoding.UTF8.GetBytes(payload);
        var hash = HMACSHA256.HashData(_hmacKey, payloadBytes);
        return Convert.ToHexString(hash);
    }
}
