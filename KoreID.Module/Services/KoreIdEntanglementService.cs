using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Globalization;
using Common.Fabric.Audit;
using Common.Fabric.Logging;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace KoreID.Module.Services;

/// <summary>
/// Cryptographically binds two KoreIDs together ("entanglement" is a naming convention
/// for this pairing mechanism, not literal quantum entanglement). Uses HMAC-SHA256 keyed
/// with a Key Vault-sourced secret. Pairings and revocations use a durable store;
/// missing configuration or storage failures never fall back to in-memory state.
/// </summary>
public sealed class KoreIdEntanglementService : IKoreIdEntanglementService
{
    private const string HmacKeyConfigKey = "KoreId:EntanglementHmacKey";
    private const string HmacKeyEnvVar = "KOREID_ENTANGLEMENT_HMAC_KEY";

    private readonly ILogger<KoreIdEntanglementService> _logger;
    private readonly IAuditTrail _auditTrail;
    private readonly IStructuredLogger _structuredLogger;
    private readonly byte[] _hmacKey;
    private readonly IKoreIdEntanglementStore _store;

    public KoreIdEntanglementService(
        ILogger<KoreIdEntanglementService> logger,
        IAuditTrail auditTrail,
        IStructuredLogger structuredLogger,
        IConfiguration configuration,
        IKoreIdEntanglementStore store)
    {
        _logger = logger ?? throw new ArgumentNullException(nameof(logger));
        _auditTrail = auditTrail ?? throw new ArgumentNullException(nameof(auditTrail));
        _structuredLogger = structuredLogger ?? throw new ArgumentNullException(nameof(structuredLogger));
        _store = store ?? throw new ArgumentNullException(nameof(store));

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
        ct.ThrowIfCancellationRequested();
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
        var token = ComputeToken(pairingId, koreIdA, koreIdB, purpose, nonce, createdAtUtc, 2);

        var record = new KoreIdEntanglementRecord(
            pairingId, koreIdA, koreIdB, purpose, nonce, token, createdAtUtc, Revoked: false, null, null)
        {
            TokenVersion = 2,
        };

        await _store.CreateAsync(record, ct);

        await _structuredLogger.LogInformationAsync("KoreIdEntanglement.Entangle",
            new { pairingId, koreIdA, koreIdB, purpose });
        await _auditTrail.LogAsync("KoreIdEntanglement.Created",
            new { pairingId, koreIdA, koreIdB, purpose, createdAtUtc });

        return record;
    }

    public async Task<bool> VerifyEntanglementAsync(
        string pairingId, string koreIdA, string koreIdB, string token, CancellationToken ct = default)
    {
        ct.ThrowIfCancellationRequested();
        var record = await _store.GetAsync(pairingId, ct);
        if (record is null)
        {
            return false;
        }

        if (record.Revoked)
        {
            return false;
        }
        if (record.TokenVersion is not (1 or 2)) return false;

        var idsMatch =
            (record.KoreIdA == koreIdA && record.KoreIdB == koreIdB) ||
            (record.KoreIdA == koreIdB && record.KoreIdB == koreIdA);
        if (!idsMatch)
        {
            return false;
        }

        var expectedToken = ComputeToken(
            record.PairingId, record.KoreIdA, record.KoreIdB, record.Purpose, record.Nonce, record.CreatedAtUtc, record.TokenVersion);

        var expectedBytes = Encoding.UTF8.GetBytes(expectedToken);
        var actualBytes = Encoding.UTF8.GetBytes(token ?? string.Empty);
        var isValid = expectedBytes.Length == actualBytes.Length
            && CryptographicOperations.FixedTimeEquals(expectedBytes, actualBytes);

        return isValid;
    }

    public async Task<bool> RevokeEntanglementAsync(string pairingId, string reason, CancellationToken ct = default)
    {
        ct.ThrowIfCancellationRequested();
        if (string.IsNullOrWhiteSpace(reason)) throw new ArgumentException("reason is required", nameof(reason));
        var (revoked, changed) = await _store.RevokeAsync(pairingId, reason, ct);
        if (revoked is null) return false;
        if (!changed) return true;

        await _structuredLogger.LogInformationAsync("KoreIdEntanglement.Revoke", new { pairingId, reason });
        await _auditTrail.LogAsync("KoreIdEntanglement.Revoked", new { pairingId, reason, revokedAtUtc = revoked.RevokedAtUtc });

        return true;
    }

    public Task<KoreIdEntanglementRecord?> GetEntanglementAsync(string pairingId, CancellationToken ct = default)
    {
        return _store.GetAsync(pairingId, ct);
    }

    private string ComputeToken(
        string pairingId, string koreIdA, string koreIdB, string purpose, string nonce, DateTimeOffset createdAtUtc, int tokenVersion)
    {
        var payloadBytes = tokenVersion == 1
            ? Encoding.UTF8.GetBytes($"{pairingId}|{koreIdA}|{koreIdB}|{purpose}|{nonce}|{createdAtUtc:O}")
            : JsonSerializer.SerializeToUtf8Bytes(new[]
            {
                "koreid-pairing-v2", pairingId, koreIdA, koreIdB, purpose, nonce,
                createdAtUtc.ToString("O", CultureInfo.InvariantCulture),
            });
        var hash = HMACSHA256.HashData(_hmacKey, payloadBytes);
        return Convert.ToHexString(hash);
    }
}
