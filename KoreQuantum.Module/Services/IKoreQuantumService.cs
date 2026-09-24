namespace KoreQuantum.Module.Services;

public interface IKoreQuantumService
{
    // Health
    Task<HealthCheckResult> GetHealthAsync();
    
    // Quantum Key Management
    Task<QuantumKeyResult> GenerateQuantumKeyAsync(QuantumKeyRequest request);
    Task<QuantumKeyInfo> GetQuantumKeyAsync(string keyId);
    Task<bool> RotateQuantumKeyAsync(string keyId);
    Task<IEnumerable<QuantumKeyInfo>> ListQuantumKeysAsync(string? entityId = null);
    Task<bool> RevokeQuantumKeyAsync(string keyId, string reason);
    
    // Quantum Encryption
    Task<EncryptionResult> QuantumEncryptAsync(EncryptRequest request);
    Task<DecryptionResult> QuantumDecryptAsync(DecryptRequest request);
    Task<SignatureResult> QuantumSignAsync(SignRequest request);
    Task<VerificationResult> QuantumVerifyAsync(VerifyRequest request);
    
    // Post-Quantum Cryptography
    Task<PQCKeyPair> GeneratePQCKeyPairAsync(PQCKeyRequest request);
    Task<PQCEncapsulationResult> PQCEncapsulateAsync(string publicKey, string algorithm);
    Task<PQCDecapsulationResult> PQCDecapsulateAsync(string ciphertext, string privateKeyId);
    
    // Quantum Random Number Generation
    Task<RandomNumberResult> GenerateQuantumRandomAsync(int byteCount);
    Task<RandomNumberResult> GenerateQuantumRandomRangeAsync(long min, long max);
    Task<IEnumerable<byte[]>> GenerateQuantumRandomBatchAsync(int byteCount, int batchSize);
    
    // Quantum-Secured Transactions
    Task<QuantumTxResult> CreateQuantumSecuredTransactionAsync(QuantumTxRequest request);
    Task<QuantumTxInfo> GetQuantumTransactionAsync(string txId);
    Task<VerificationResult> VerifyQuantumTransactionAsync(string txId);
    
    // Liquidity Token Operations (Original)
    Task<LiquidityTokenResult> ConvertValuationToLiquidityAsync(string valuationId, string requestedBy);
    Task<LiquidityTokenInfo> GetLiquidityTokenAsync(string tokenId);
    Task<IEnumerable<LiquidityTokenInfo>> ListLiquidityTokensAsync(string? ownerId = null);
    
    // Quantum Channel Management
    Task<QuantumChannelResult> EstablishQuantumChannelAsync(QuantumChannelRequest request);
    Task<QuantumChannelInfo> GetQuantumChannelAsync(string channelId);
    Task<bool> CloseQuantumChannelAsync(string channelId);
    Task<ChannelHealthResult> CheckChannelHealthAsync(string channelId);
    
    // Quantum Audit & Compliance
    Task<QuantumAuditResult> GenerateQuantumAuditTrailAsync(string entityId, DateTime from, DateTime to);
    Task<ComplianceResult> CheckQuantumComplianceAsync(string entityId);
}

// Quantum Key Types
public record QuantumKeyRequest(string EntityId, string KeyType, string Algorithm, int KeySize, DateTime? ExpiresAt = null);
public record QuantumKeyResult(bool Success, string? KeyId, string? PublicKey, DateTime CreatedAt, DateTime? ExpiresAt, string? ErrorMessage);
public record QuantumKeyInfo(string KeyId, string EntityId, string KeyType, string Algorithm, int KeySize, string Status, DateTime CreatedAt, DateTime? ExpiresAt, DateTime? LastUsed);

// Encryption Types
public record EncryptRequest(string KeyId, byte[] Plaintext, string? AssociatedData = null);
public record EncryptionResult(bool Success, byte[]? Ciphertext, string? Nonce, string? ErrorMessage);
public record DecryptRequest(string KeyId, byte[] Ciphertext, string Nonce, string? AssociatedData = null);
public record DecryptionResult(bool Success, byte[]? Plaintext, string? ErrorMessage);
public record SignRequest(string KeyId, byte[] Data, string Algorithm = "CRYSTALS-Dilithium");
public record SignatureResult(bool Success, byte[]? Signature, string? ErrorMessage);
public record VerifyRequest(string KeyId, byte[] Data, byte[] Signature, string Algorithm = "CRYSTALS-Dilithium");
public record VerificationResult(bool IsValid, string? ErrorMessage);

// Post-Quantum Cryptography Types
public record PQCKeyRequest(string EntityId, string Algorithm, string? Label = null);
public record PQCKeyPair(bool Success, string? KeyId, string? PublicKey, string Algorithm, string? ErrorMessage);
public record PQCEncapsulationResult(bool Success, byte[]? Ciphertext, byte[]? SharedSecret, string? ErrorMessage);
public record PQCDecapsulationResult(bool Success, byte[]? SharedSecret, string? ErrorMessage);

// Random Number Types
public record RandomNumberResult(bool Success, byte[]? RandomBytes, string? ErrorMessage);

// Quantum Transaction Types
public record QuantumTxRequest(string FromEntityId, string ToEntityId, decimal Amount, string Currency, string TransactionType, Dictionary<string, object>? Metadata = null);
public record QuantumTxResult(bool Success, string? TxId, string? QuantumSignature, DateTime Timestamp, string? ErrorMessage);
public record QuantumTxInfo(string TxId, string FromEntityId, string ToEntityId, decimal Amount, string Currency, string Status, string QuantumSignature, DateTime CreatedAt, DateTime? VerifiedAt);

// Liquidity Token Types
public record LiquidityTokenResult(string LiquidityToken, string Status, string Signed);
public record LiquidityTokenInfo(string TokenId, string ValuationId, string OwnerId, decimal Value, string Currency, string Status, DateTime CreatedAt, string Signature);

// Quantum Channel Types
public record QuantumChannelRequest(string PartyAId, string PartyBId, string ChannelType, int KeyRefreshIntervalSeconds = 3600);
public record QuantumChannelResult(bool Success, string? ChannelId, DateTime EstablishedAt, string? ErrorMessage);
public record QuantumChannelInfo(string ChannelId, string PartyAId, string PartyBId, string ChannelType, string Status, DateTime EstablishedAt, DateTime? LastKeyRefresh);
public record ChannelHealthResult(string ChannelId, bool IsHealthy, double ErrorRate, DateTime LastChecked, string? Issues);

// Audit Types
public record QuantumAuditResult(string EntityId, DateTime From, DateTime To, IEnumerable<QuantumAuditEntry> Entries, string AuditHash);
public record QuantumAuditEntry(DateTime Timestamp, string Operation, string KeyId, string Status, string Details);
public record ComplianceResult(string EntityId, bool IsCompliant, IEnumerable<string> Issues, DateTime CheckedAt);

public record HealthCheckResult(bool IsHealthy, string Version, DateTime Timestamp, int ActiveKeys, int ActiveChannels, string QuantumBackend);
