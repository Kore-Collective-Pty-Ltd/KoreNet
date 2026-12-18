namespace KoreQuantum.Module.Services;

public interface IQuantumService
{
    Task<QuantumHandshakeResult> InitiateHandshakeAsync(QuantumHandshakeRequest request);
    Task<QuantumKeyPair> GenerateQuantumKeyPairAsync(KeyGenerationRequest request);
    Task<QuantumEncryptionResult> EncryptWithQuantumKeyAsync(QuantumEncryptionRequest request);
    Task<QuantumDecryptionResult> DecryptWithQuantumKeyAsync(QuantumDecryptionRequest request);
    Task<QuantumSignature> SignWithQuantumKeyAsync(QuantumSigningRequest request);
    Task<bool> VerifyQuantumSignatureAsync(QuantumVerificationRequest request);
    Task<QuantumChannelStatus> GetChannelStatusAsync(string channelId);
    Task<IEnumerable<QuantumChannel>> GetActiveChannelsAsync();
    Task<bool> CloseChannelAsync(string channelId);
    Task<QuantumEntropyResult> GetQuantumEntropyAsync(int bytes);
    Task<QuantumKeyDistributionResult> DistributeKeyAsync(KeyDistributionRequest request);
    Task<QuantumSecurityReport> GetSecurityReportAsync();
    Task<IEnumerable<QuantumNode>> GetQuantumNodesAsync();
    Task<bool> RegisterQuantumNodeAsync(QuantumNodeRegistration registration);
}

public record QuantumHandshakeRequest(
    string InitiatorId, string TargetId,
    string Protocol, int KeyLength,
    Dictionary<string, string>? Metadata);

public record QuantumHandshakeResult(
    string HandshakeId, string Status, string ChannelId,
    DateTime InitiatedAt, DateTime? CompletedAt,
    string SharedKeyId, int KeyLength, string Protocol);

public record KeyGenerationRequest(
    string Algorithm, int KeyLength, string Purpose,
    DateTime? ExpiresAt);

public record QuantumKeyPair(
    string KeyId, string PublicKey, string PrivateKeyReference,
    string Algorithm, int KeyLength, DateTime GeneratedAt,
    DateTime? ExpiresAt, string Status);

public record QuantumEncryptionRequest(
    string KeyId, string Plaintext, string Algorithm);

public record QuantumEncryptionResult(
    string Ciphertext, string KeyId, string Algorithm,
    string Nonce, DateTime EncryptedAt);

public record QuantumDecryptionRequest(
    string KeyId, string Ciphertext, string Nonce, string Algorithm);

public record QuantumDecryptionResult(
    string Plaintext, string KeyId, DateTime DecryptedAt);

public record QuantumSigningRequest(
    string KeyId, string Message, string Algorithm);

public record QuantumSignature(
    string SignatureId, string Signature, string KeyId,
    string Algorithm, DateTime SignedAt);

public record QuantumVerificationRequest(
    string SignatureId, string Message, string Signature,
    string PublicKey, string Algorithm);

public record QuantumChannelStatus(
    string ChannelId, string Status, string InitiatorId,
    string TargetId, DateTime EstablishedAt,
    int KeysExchanged, DateTime LastActivity,
    double ErrorRate, string SecurityLevel);

public record QuantumChannel(
    string ChannelId, string InitiatorId, string TargetId,
    string Status, DateTime EstablishedAt, string Protocol);

public record QuantumEntropyResult(
    byte[] Entropy, int Bytes, string Source,
    DateTime GeneratedAt, double QualityScore);

public record KeyDistributionRequest(
    string KeyId, string[] Recipients, string Protocol,
    DateTime? ExpiresAt);

public record QuantumKeyDistributionResult(
    string DistributionId, string KeyId, string[] Recipients,
    string Status, DateTime DistributedAt);

public record QuantumSecurityReport(
    DateTime GeneratedAt, int ActiveChannels, int TotalKeysGenerated,
    int KeysInUse, double AverageErrorRate,
    IEnumerable<SecurityIncident> Incidents,
    Dictionary<string, int> KeysByAlgorithm);

public record SecurityIncident(
    string IncidentId, DateTime Timestamp, string Type,
    string Description, string Severity, string Resolution);

public record QuantumNode(
    string NodeId, string Name, string Location,
    string Status, string[] SupportedProtocols,
    DateTime LastHeartbeat, int ActiveChannels);

public record QuantumNodeRegistration(
    string NodeId, string Name, string Location,
    string Endpoint, string[] SupportedProtocols);
