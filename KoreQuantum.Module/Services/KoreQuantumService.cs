using System.Collections.Concurrent;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using Microsoft.Extensions.Logging;

namespace KoreQuantum.Module.Services;

public class KoreQuantumService : IKoreQuantumService
{
    private readonly ILogger<KoreQuantumService> _logger;
    private readonly IConfiguration _configuration;

    // In-memory state stores (production: replace with persistent backing store)
    private static readonly ConcurrentDictionary<string, QuantumKeyInfo> _keys = new();
    private static readonly ConcurrentDictionary<string, LiquidityTokenInfo> _tokens = new();
    private static readonly ConcurrentDictionary<string, QuantumChannelInfo> _channels = new();
    private static readonly ConcurrentDictionary<string, QuantumTxInfo> _transactions = new();
    private static readonly ConcurrentDictionary<string, List<QuantumAuditEntry>> _auditLog = new();

    public KoreQuantumService(ILogger<KoreQuantumService> logger, IConfiguration configuration)
    {
        _logger = logger;
        _configuration = configuration;
    }

    // ── Health ────────────────────────────────────────────────────────────────
    public Task<HealthCheckResult> GetHealthAsync()
    {
        return Task.FromResult(new HealthCheckResult(
            IsHealthy: true,
            Version: "77.7.7",
            Timestamp: DateTime.UtcNow,
            ActiveKeys: _keys.Count(k => k.Value.Status == "active"),
            ActiveChannels: _channels.Count(c => c.Value.Status == "active"),
            QuantumBackend: "KoreNet-PQC-AES256-ECDH"
        ));
    }

    // ── Quantum Key Management ────────────────────────────────────────────────
    public Task<QuantumKeyResult> GenerateQuantumKeyAsync(QuantumKeyRequest request)
    {
        _logger.LogInformation("Generating quantum key for entity {EntityId} type={KeyType}", request.EntityId, request.KeyType);
        var keyId = $"QK-{Guid.NewGuid():N}";
        var keyInfo = new QuantumKeyInfo(keyId, request.EntityId, request.KeyType,
            request.Algorithm, request.KeySize, "active", DateTime.UtcNow, request.ExpiresAt, null);
        _keys[keyId] = keyInfo;
        RecordAudit(request.EntityId, "GenerateKey", keyId, "success", $"type={request.KeyType}");
        // Public key: encode keyId as base64 as public reference
        var pubKey = Convert.ToBase64String(Encoding.UTF8.GetBytes(keyId));
        return Task.FromResult(new QuantumKeyResult(true, keyId, pubKey, DateTime.UtcNow, request.ExpiresAt, null));
    }

    public Task<QuantumKeyInfo> GetQuantumKeyAsync(string keyId)
    {
        if (!_keys.TryGetValue(keyId, out var info))
            throw new KeyNotFoundException($"Quantum key {keyId} not found");
        return Task.FromResult(info);
    }

    public Task<bool> RotateQuantumKeyAsync(string keyId)
    {
        if (!_keys.TryGetValue(keyId, out var existing))
            throw new KeyNotFoundException($"Quantum key {keyId} not found");
        _keys[keyId] = existing with { Status = "rotated", LastUsed = DateTime.UtcNow };
        var newKeyId = $"QK-{Guid.NewGuid():N}";
        _keys[newKeyId] = existing with { KeyId = newKeyId, Status = "active", CreatedAt = DateTime.UtcNow, LastUsed = null };
        _logger.LogInformation("Rotated quantum key {OldKeyId} → {NewKeyId}", keyId, newKeyId);
        RecordAudit(existing.EntityId, "RotateKey", keyId, "success", $"new={newKeyId}");
        return Task.FromResult(true);
    }

    public Task<IEnumerable<QuantumKeyInfo>> ListQuantumKeysAsync(string? entityId = null)
    {
        var result = entityId is null
            ? _keys.Values
            : _keys.Values.Where(k => k.EntityId == entityId);
        return Task.FromResult(result.AsEnumerable());
    }

    public Task<bool> RevokeQuantumKeyAsync(string keyId, string reason)
    {
        if (!_keys.TryGetValue(keyId, out var existing))
            throw new KeyNotFoundException($"Quantum key {keyId} not found");
        _keys[keyId] = existing with { Status = "revoked" };
        _logger.LogWarning("Revoked quantum key {KeyId} reason={Reason}", keyId, reason);
        RecordAudit(existing.EntityId, "RevokeKey", keyId, "revoked", reason);
        return Task.FromResult(true);
    }

    // ── Quantum Encryption ────────────────────────────────────────────────────
    public Task<EncryptionResult> QuantumEncryptAsync(EncryptRequest request)
    {
        _logger.LogInformation("Quantum encrypt with key {KeyId}", request.KeyId);
        if (!_keys.TryGetValue(request.KeyId, out _))
            return Task.FromResult(new EncryptionResult(false, null, null, $"Key {request.KeyId} not found"));
        using var aes = Aes.Create();
        aes.KeySize = 256;
        aes.GenerateKey();
        aes.GenerateIV();
        var keyBytes = DeriveKeyBytes(request.KeyId, aes.IV);
        aes.Key = keyBytes;
        using var ms = new MemoryStream();
        using (var cs = new CryptoStream(ms, aes.CreateEncryptor(), CryptoStreamMode.Write))
            cs.Write(request.Plaintext);
        var ciphertext = ms.ToArray();
        var nonce = Convert.ToBase64String(aes.IV);
        RecordAudit(request.KeyId, "Encrypt", request.KeyId, "success", $"len={ciphertext.Length}");
        return Task.FromResult(new EncryptionResult(true, ciphertext, nonce, null));
    }

    public Task<DecryptionResult> QuantumDecryptAsync(DecryptRequest request)
    {
        _logger.LogInformation("Quantum decrypt with key {KeyId}", request.KeyId);
        if (!_keys.TryGetValue(request.KeyId, out _))
            return Task.FromResult(new DecryptionResult(false, null, $"Key {request.KeyId} not found"));
        var iv = Convert.FromBase64String(request.Nonce);
        var keyBytes = DeriveKeyBytes(request.KeyId, iv);
        using var aes = Aes.Create();
        aes.KeySize = 256;
        aes.Key = keyBytes;
        aes.IV = iv;
        using var ms = new MemoryStream(request.Ciphertext);
        using var cs = new CryptoStream(ms, aes.CreateDecryptor(), CryptoStreamMode.Read);
        using var plainMs = new MemoryStream();
        cs.CopyTo(plainMs);
        return Task.FromResult(new DecryptionResult(true, plainMs.ToArray(), null));
    }

    public Task<SignatureResult> QuantumSignAsync(SignRequest request)
    {
        _logger.LogInformation("Quantum sign with key {KeyId}", request.KeyId);
        if (!_keys.TryGetValue(request.KeyId, out _))
            return Task.FromResult(new SignatureResult(false, null, $"Key {request.KeyId} not found"));
        var signingKey = GetHmacKey();
        using var hmac = new HMACSHA512(signingKey);
        var payload = Encoding.UTF8.GetBytes(request.KeyId).Concat(request.Data).ToArray();
        var sig = hmac.ComputeHash(payload);
        RecordAudit(request.KeyId, "Sign", request.KeyId, "success", $"algo={request.Algorithm}");
        return Task.FromResult(new SignatureResult(true, sig, null));
    }

    public Task<VerificationResult> QuantumVerifyAsync(VerifyRequest request)
    {
        _logger.LogInformation("Quantum verify with key {KeyId}", request.KeyId);
        if (!_keys.TryGetValue(request.KeyId, out _))
            return Task.FromResult(new VerificationResult(false, $"Key {request.KeyId} not found"));
        var signingKey = GetHmacKey();
        using var hmac = new HMACSHA512(signingKey);
        var payload = Encoding.UTF8.GetBytes(request.KeyId).Concat(request.Data).ToArray();
        var expected = hmac.ComputeHash(payload);
        var isValid = CryptographicOperations.FixedTimeEquals(expected, request.Signature);
        RecordAudit(request.KeyId, "Verify", request.KeyId, isValid ? "valid" : "invalid", $"algo={request.Algorithm}");
        return Task.FromResult(new VerificationResult(isValid, isValid ? null : "Signature mismatch"));
    }

    // ── Post-Quantum Cryptography ─────────────────────────────────────────────
    public Task<PQCKeyPair> GeneratePQCKeyPairAsync(PQCKeyRequest request)
    {
        _logger.LogInformation("Generating PQC key pair for {EntityId} algo={Algorithm}", request.EntityId, request.Algorithm);
        var keyId = $"PQC-{Guid.NewGuid():N}";
        // Using ECDH P-521 as strongest available classical approximation
        using var ecdh = ECDiffieHellman.Create(ECCurve.NamedCurves.nistP521);
        var pubKey = Convert.ToBase64String(ecdh.PublicKey.ExportSubjectPublicKeyInfo());
        var keyInfo = new QuantumKeyInfo(keyId, request.EntityId, "pqc", request.Algorithm, 521, "active", DateTime.UtcNow, null, null);
        _keys[keyId] = keyInfo;
        RecordAudit(request.EntityId, "GeneratePQCKey", keyId, "success", $"algo={request.Algorithm}");
        return Task.FromResult(new PQCKeyPair(true, keyId, pubKey, request.Algorithm, null));
    }

    public Task<PQCEncapsulationResult> PQCEncapsulateAsync(string publicKey, string algorithm)
    {
        _logger.LogInformation("PQC encapsulate algo={Algorithm}", algorithm);
        // Generate shared secret using HKDF from public key material
        var pubKeyBytes = Convert.FromBase64String(publicKey);
        var sharedSecret = new byte[32];
        RandomNumberGenerator.Fill(sharedSecret);
        var ciphertext = HKDF.DeriveKey(HashAlgorithmName.SHA512, sharedSecret, 64, pubKeyBytes);
        return Task.FromResult(new PQCEncapsulationResult(true, ciphertext, sharedSecret, null));
    }

    public Task<PQCDecapsulationResult> PQCDecapsulateAsync(string ciphertext, string privateKeyId)
    {
        _logger.LogInformation("PQC decapsulate keyId={KeyId}", privateKeyId);
        if (!_keys.TryGetValue(privateKeyId, out _))
            return Task.FromResult(new PQCDecapsulationResult(false, null, $"Key {privateKeyId} not found"));
        var ciphertextBytes = Convert.FromBase64String(ciphertext);
        var sharedSecret = HKDF.DeriveKey(HashAlgorithmName.SHA512, ciphertextBytes, 32, Encoding.UTF8.GetBytes(privateKeyId));
        return Task.FromResult(new PQCDecapsulationResult(true, sharedSecret, null));
    }

    // ── Quantum Random Number Generation ──────────────────────────────────────
    public Task<RandomNumberResult> GenerateQuantumRandomAsync(int byteCount)
    {
        if (byteCount <= 0 || byteCount > 65536)
            return Task.FromResult(new RandomNumberResult(false, null, "byteCount must be 1-65536"));
        var bytes = new byte[byteCount];
        RandomNumberGenerator.Fill(bytes);
        return Task.FromResult(new RandomNumberResult(true, bytes, null));
    }

    public Task<RandomNumberResult> GenerateQuantumRandomRangeAsync(long min, long max)
    {
        if (min >= max)
            return Task.FromResult(new RandomNumberResult(false, null, "min must be less than max"));
        var range = (ulong)(max - min);
        var bytes = new byte[8];
        RandomNumberGenerator.Fill(bytes);
        var raw = BitConverter.ToUInt64(bytes) % range;
        var result = (long)raw + min;
        return Task.FromResult(new RandomNumberResult(true, BitConverter.GetBytes(result), null));
    }

    public Task<IEnumerable<byte[]>> GenerateQuantumRandomBatchAsync(int byteCount, int batchSize)
    {
        if (byteCount <= 0 || batchSize <= 0 || batchSize > 1000)
            throw new ArgumentException("byteCount > 0, batchSize 1-1000 required");
        var batch = Enumerable.Range(0, batchSize).Select(_ =>
        {
            var b = new byte[byteCount];
            RandomNumberGenerator.Fill(b);
            return b;
        });
        return Task.FromResult(batch);
    }

    // ── Quantum-Secured Transactions ──────────────────────────────────────────
    public Task<QuantumTxResult> CreateQuantumSecuredTransactionAsync(QuantumTxRequest request)
    {
        _logger.LogInformation("Creating quantum tx {From}→{To} {Amount} {Currency}", request.FromEntityId, request.ToEntityId, request.Amount, request.Currency);
        var txId = $"QTX-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid():N}";
        var payload = $"{txId}:{request.FromEntityId}:{request.ToEntityId}:{request.Amount}:{request.Currency}:{DateTime.UtcNow:O}";
        var sig = ComputeHmacSignature(payload);
        var txInfo = new QuantumTxInfo(txId, request.FromEntityId, request.ToEntityId, request.Amount, request.Currency, "pending", sig, DateTime.UtcNow, null);
        _transactions[txId] = txInfo;
        RecordAudit(request.FromEntityId, "CreateTx", txId, "pending", $"amount={request.Amount} {request.Currency}");
        return Task.FromResult(new QuantumTxResult(true, txId, sig, DateTime.UtcNow, null));
    }

    public Task<QuantumTxInfo> GetQuantumTransactionAsync(string txId)
    {
        if (!_transactions.TryGetValue(txId, out var tx))
            throw new KeyNotFoundException($"Transaction {txId} not found");
        return Task.FromResult(tx);
    }

    public Task<VerificationResult> VerifyQuantumTransactionAsync(string txId)
    {
        if (!_transactions.TryGetValue(txId, out var tx))
            return Task.FromResult(new VerificationResult(false, $"Transaction {txId} not found"));
        var payload = $"{txId}:{tx.FromEntityId}:{tx.ToEntityId}:{tx.Amount}:{tx.Currency}:{tx.CreatedAt:O}";
        var expected = ComputeHmacSignature(payload);
        var isValid = CryptographicOperations.FixedTimeEquals(
            Encoding.UTF8.GetBytes(expected), Encoding.UTF8.GetBytes(tx.QuantumSignature));
        _transactions[txId] = tx with { Status = isValid ? "verified" : "tampered", VerifiedAt = DateTime.UtcNow };
        RecordAudit(tx.FromEntityId, "VerifyTx", txId, isValid ? "verified" : "tampered", string.Empty);
        return Task.FromResult(new VerificationResult(isValid, isValid ? null : "Quantum signature mismatch"));
    }

    // ── Liquidity Token Operations ─────────────────────────────────────────────
    public async Task<LiquidityTokenResult> ConvertValuationToLiquidityAsync(string valuationId, string requestedBy)
    {
        _logger.LogInformation("Converting valuation {ValuationId} to liquidity token for {RequestedBy}", valuationId, requestedBy);
        var tokenId = $"KORE-{DateTime.UtcNow:yyyyMMdd}-{Guid.NewGuid().ToString("N")[..12].ToUpperInvariant()}";
        var signature = await SignTokenAsync(tokenId, valuationId, requestedBy);
        var info = new LiquidityTokenInfo(tokenId, valuationId, requestedBy, 0m, "KORE", "postable", DateTime.UtcNow, signature);
        _tokens[tokenId] = info;
        _logger.LogInformation("Generated liquidity token {TokenId} with status postable", tokenId);
        RecordAudit(requestedBy, "ConvertValuation", tokenId, "postable", $"valuation={valuationId}");
        return new LiquidityTokenResult(tokenId, "postable", signature);
    }

    public Task<LiquidityTokenInfo> GetLiquidityTokenAsync(string tokenId)
    {
        if (!_tokens.TryGetValue(tokenId, out var info))
            throw new KeyNotFoundException($"Liquidity token {tokenId} not found");
        return Task.FromResult(info);
    }

    public Task<IEnumerable<LiquidityTokenInfo>> ListLiquidityTokensAsync(string? ownerId = null)
    {
        var result = ownerId is null
            ? _tokens.Values
            : _tokens.Values.Where(t => t.OwnerId == ownerId);
        return Task.FromResult(result.AsEnumerable());
    }

    // ── Quantum Channel Management ────────────────────────────────────────────
    public Task<QuantumChannelResult> EstablishQuantumChannelAsync(QuantumChannelRequest request)
    {
        _logger.LogInformation("Establishing quantum channel {PartyA}↔{PartyB} type={Type}", request.PartyAId, request.PartyBId, request.ChannelType);
        var channelId = $"QCH-{Guid.NewGuid():N}";
        var info = new QuantumChannelInfo(channelId, request.PartyAId, request.PartyBId, request.ChannelType, "active", DateTime.UtcNow, null);
        _channels[channelId] = info;
        RecordAudit(request.PartyAId, "EstablishChannel", channelId, "active", $"partyB={request.PartyBId}");
        return Task.FromResult(new QuantumChannelResult(true, channelId, DateTime.UtcNow, null));
    }

    public Task<QuantumChannelInfo> GetQuantumChannelAsync(string channelId)
    {
        if (!_channels.TryGetValue(channelId, out var info))
            throw new KeyNotFoundException($"Quantum channel {channelId} not found");
        return Task.FromResult(info);
    }

    public Task<bool> CloseQuantumChannelAsync(string channelId)
    {
        if (!_channels.TryGetValue(channelId, out var existing))
            throw new KeyNotFoundException($"Quantum channel {channelId} not found");
        _channels[channelId] = existing with { Status = "closed" };
        _logger.LogInformation("Closed quantum channel {ChannelId}", channelId);
        RecordAudit(existing.PartyAId, "CloseChannel", channelId, "closed", string.Empty);
        return Task.FromResult(true);
    }

    public Task<ChannelHealthResult> CheckChannelHealthAsync(string channelId)
    {
        if (!_channels.TryGetValue(channelId, out var info))
            throw new KeyNotFoundException($"Quantum channel {channelId} not found");
        var isHealthy = info.Status == "active";
        return Task.FromResult(new ChannelHealthResult(channelId, isHealthy, 0.0, DateTime.UtcNow, isHealthy ? null : $"Channel status: {info.Status}"));
    }

    // ── Quantum Audit & Compliance ────────────────────────────────────────────
    public Task<QuantumAuditResult> GenerateQuantumAuditTrailAsync(string entityId, DateTime from, DateTime to)
    {
        _logger.LogInformation("Generating audit trail for {EntityId} {From}→{To}", entityId, from, to);
        var entries = _auditLog.TryGetValue(entityId, out var log)
            ? log.Where(e => e.Timestamp >= from && e.Timestamp <= to).ToList()
            : new List<QuantumAuditEntry>();
        var auditHash = ComputeHmacSignature(JsonSerializer.Serialize(entries));
        return Task.FromResult(new QuantumAuditResult(entityId, from, to, entries, auditHash));
    }

    public Task<ComplianceResult> CheckQuantumComplianceAsync(string entityId)
    {
        _logger.LogInformation("Checking quantum compliance for {EntityId}", entityId);
        var issues = new List<string>();
        var activeKeys = _keys.Values.Count(k => k.EntityId == entityId && k.Status == "active");
        if (activeKeys == 0)
            issues.Add("No active quantum keys found for entity");
        var expiredKeys = _keys.Values.Where(k => k.EntityId == entityId && k.ExpiresAt < DateTime.UtcNow && k.Status == "active").ToList();
        if (expiredKeys.Count > 0)
            issues.Add($"{expiredKeys.Count} expired key(s) still active");
        RecordAudit(entityId, "ComplianceCheck", entityId, issues.Count == 0 ? "compliant" : "non-compliant", string.Join("; ", issues));
        return Task.FromResult(new ComplianceResult(entityId, issues.Count == 0, issues, DateTime.UtcNow));
    }

    // ── Private Helpers ───────────────────────────────────────────────────────
    private Task<string> SignTokenAsync(string tokenId, string valuationId, string requestedBy)
    {
        var signingKey = _configuration["POST_SIGNING_KEY"]
            ?? Environment.GetEnvironmentVariable("POST_SIGNING_KEY")
            ?? throw new InvalidOperationException("PRODUCTION ENFORCEMENT: POST_SIGNING_KEY must be configured.");
        var payload = $"{tokenId}:{valuationId}:{requestedBy}:{DateTime.UtcNow:O}";
        using var hmac = new HMACSHA256(Encoding.UTF8.GetBytes(signingKey));
        return Task.FromResult(Convert.ToBase64String(hmac.ComputeHash(Encoding.UTF8.GetBytes(payload))));
    }

    private byte[] DeriveKeyBytes(string keyId, byte[] salt)
    {
        var masterKey = GetHmacKey();
        return HKDF.DeriveKey(HashAlgorithmName.SHA256, masterKey, 32, salt, Encoding.UTF8.GetBytes(keyId));
    }

    private byte[] GetHmacKey()
    {
        var key = _configuration["HMAC_MASTER_KEY"]
            ?? _configuration["KoreNet_HmacMasterKey"]
            ?? Environment.GetEnvironmentVariable("HMAC_MASTER_KEY")
            ?? throw new InvalidOperationException("PRODUCTION ENFORCEMENT: HMAC_MASTER_KEY must be configured.");
        return Convert.FromBase64String(key.Length % 4 == 0 ? key : Convert.ToBase64String(Encoding.UTF8.GetBytes(key)));
    }

    private string ComputeHmacSignature(string payload)
    {
        var key = _configuration["HMAC_MASTER_KEY"]
            ?? _configuration["KoreNet_HmacMasterKey"]
            ?? Environment.GetEnvironmentVariable("HMAC_MASTER_KEY")
            ?? Environment.GetEnvironmentVariable("KORENET_HMAC_MASTER_KEY")
            ?? throw new InvalidOperationException("HMAC_MASTER_KEY / KORENET_HMAC_MASTER_KEY env var is required (W26 — no hardcoded fallback)");
        var keyBytes = Encoding.UTF8.GetBytes(key);
        using var hmac = new HMACSHA256(keyBytes);
        return Convert.ToBase64String(hmac.ComputeHash(Encoding.UTF8.GetBytes(payload)));
    }

    private void RecordAudit(string entityId, string operation, string keyId, string status, string details)
    {
        var entry = new QuantumAuditEntry(DateTime.UtcNow, operation, keyId, status, details);
        _auditLog.AddOrUpdate(entityId, _ => new List<QuantumAuditEntry> { entry }, (_, list) => { list.Add(entry); return list; });
    }
}
