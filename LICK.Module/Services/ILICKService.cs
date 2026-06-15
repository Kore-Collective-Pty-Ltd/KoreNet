namespace LICK.Module.Services;

public interface ILICKService
{
    // Health
    Task<HealthCheckResult> GetHealthAsync();
    
    // Authentication
    Task<AuthenticationResult> AuthenticateAsync(AuthenticationRequest request);
    Task<bool> ValidateTokenAsync(string token);
    Task<TokenInfo> GetTokenInfoAsync(string token);
    Task<bool> RevokeTokenAsync(string token);
    Task<RefreshResult> RefreshTokenAsync(string refreshToken);
    
    // HMAC-SHA256 Signatures
    Task<SignatureResult> GenerateSignatureAsync(SignatureRequest request);
    Task<bool> VerifySignatureAsync(VerifySignatureRequest request);
    Task<IEnumerable<SignatureRecord>> GetSignatureHistoryAsync(SignatureQuery query);
    
    // Multi-Signature
    Task<MultiSigSession> InitiateMultiSigAsync(InitiateMultiSigRequest request);
    Task<MultiSigSession> GetMultiSigSessionAsync(string sessionId);
    Task<bool> AddSignatureAsync(string sessionId, AddSignatureRequest request);
    Task<MultiSigResult> FinalizeMultiSigAsync(string sessionId);
    Task<bool> CancelMultiSigAsync(string sessionId, string reason);
    
    // Four-Signatory Notarization
    Task<NotarizationSession> InitiateNotarizationAsync(InitiateNotarizationRequest request);
    Task<NotarizationSession> GetNotarizationSessionAsync(string sessionId);
    Task<bool> AddNotarySignatureAsync(string sessionId, NotarySignatureRequest request);
    Task<NotarizationResult> FinalizeNotarizationAsync(string sessionId);
    Task<IEnumerable<NotarizationRecord>> GetNotarizationHistoryAsync(NotarizationQuery query);
    
    // Key Management
    Task<KeyPair> GenerateKeyPairAsync(GenerateKeyRequest request);
    Task<PublicKeyInfo> GetPublicKeyAsync(string keyId);
    Task<IEnumerable<PublicKeyInfo>> ListKeysAsync(KeyQuery query);
    Task<bool> RevokeKeyAsync(string keyId, string reason);
    Task<bool> RotateKeyAsync(string keyId);
    
    // Certificate Management
    Task<Certificate> IssueCertificateAsync(IssueCertificateRequest request);
    Task<Certificate> GetCertificateAsync(string certificateId);
    Task<IEnumerable<Certificate>> ListCertificatesAsync(CertificateQuery query);
    Task<bool> RevokeCertificateAsync(string certificateId, string reason);
    Task<CertificateValidation> ValidateCertificateAsync(string certificateId);
    
    // Audit & Compliance
    Task<IEnumerable<AuthEvent>> GetAuthEventsAsync(AuthEventQuery query);
    Task<ComplianceReport> GenerateComplianceReportAsync(ComplianceReportRequest request);
}

// Authentication Types
public record AuthenticationRequest(string Identifier, string Credential, AuthMethod Method, Dictionary<string, object>? Metadata = null);
public record AuthenticationResult(bool Success, string? Token, string? RefreshToken, DateTime? ExpiresAt, string? ErrorMessage, IEnumerable<string>? Permissions = null);
public record TokenInfo(string TokenId, string Subject, IEnumerable<string> Scopes, DateTime IssuedAt, DateTime ExpiresAt, bool IsRevoked);
public record RefreshResult(bool Success, string? NewToken, string? NewRefreshToken, DateTime? ExpiresAt, string? ErrorMessage);
public enum AuthMethod { Password, HMAC, Certificate, MFA, OAuth }

// Signature Types
public record SignatureRequest(string Data, string KeyId, string Algorithm = "HMAC-SHA256");
public record SignatureResult(string SignatureId, string Signature, string Algorithm, DateTime Timestamp, string KeyId);
public record VerifySignatureRequest(string Data, string Signature, string KeyId, string Algorithm = "HMAC-SHA256");
public record SignatureRecord(string SignatureId, string KeyId, string Algorithm, DateTime Timestamp, bool IsValid);
public record SignatureQuery(string? KeyId = null, DateTime? From = null, DateTime? To = null, int Limit = 100);

// Multi-Signature Types
public record InitiateMultiSigRequest(string DocumentHash, int RequiredSignatures, IEnumerable<string> AuthorizedSigners, TimeSpan? Timeout = null);
public record MultiSigSession(string SessionId, string DocumentHash, int RequiredSignatures, int CurrentSignatures, IEnumerable<string> AuthorizedSigners, IEnumerable<string> CompletedSigners, MultiSigState State, DateTime CreatedAt, DateTime? ExpiresAt);
public record AddSignatureRequest(string SignerId, string Signature, string? Comment = null);
public record MultiSigResult(string SessionId, bool Success, string? FinalSignature, DateTime? CompletedAt, string? ErrorMessage);
public enum MultiSigState { Pending, InProgress, Completed, Expired, Cancelled }

// Notarization Types
public record InitiateNotarizationRequest(string DocumentHash, string DocumentType, Dictionary<string, object>? Metadata = null);
public record NotarizationSession(string SessionId, string DocumentHash, string DocumentType, NotarizationState State, IEnumerable<NotarySignature> Signatures, DateTime CreatedAt, DateTime? CompletedAt);
public record NotarySignatureRequest(string NotaryId, NotaryRole Role, string Signature, string? Comment = null);
public record NotarySignature(string NotaryId, NotaryRole Role, string Signature, DateTime SignedAt);
public record NotarizationResult(string SessionId, bool Success, string? NotarizationCertificate, string? BlockchainAnchor, DateTime? CompletedAt);
public record NotarizationRecord(string SessionId, string DocumentHash, string DocumentType, NotarizationState State, DateTime CreatedAt, DateTime? CompletedAt);
public record NotarizationQuery(NotarizationState? State = null, DateTime? From = null, DateTime? To = null, int Limit = 100);
public enum NotarizationState { Initiated, PendingSignatures, Completed, Rejected, Expired }
public enum NotaryRole { Governor, SovereignDAO, GeneralBenjii, NotaryPublic }

// Key Types
public record GenerateKeyRequest(string Purpose, KeyAlgorithm Algorithm, int KeySize, DateTime? ExpiresAt = null);
public record KeyPair(string KeyId, string PublicKey, string PrivateKeyReference, KeyAlgorithm Algorithm, int KeySize, DateTime CreatedAt, DateTime? ExpiresAt);
public record PublicKeyInfo(string KeyId, string PublicKey, KeyAlgorithm Algorithm, int KeySize, string Purpose, DateTime CreatedAt, DateTime? ExpiresAt, bool IsActive);
public record KeyQuery(KeyAlgorithm? Algorithm = null, string? Purpose = null, bool? IsActive = null, int Limit = 100);
public enum KeyAlgorithm { RSA, ECDSA, Ed25519, HMAC }

// Certificate Types
public record IssueCertificateRequest(string Subject, string KeyId, CertificateType Type, TimeSpan Validity, Dictionary<string, string>? Extensions = null);
public record Certificate(string CertificateId, string Subject, string Issuer, CertificateType Type, DateTime ValidFrom, DateTime ValidTo, string Thumbprint, bool IsRevoked);
public record CertificateQuery(CertificateType? Type = null, bool? IsRevoked = null, DateTime? ExpiringBefore = null, int Limit = 100);
public record CertificateValidation(string CertificateId, bool IsValid, IEnumerable<string> ValidationErrors, DateTime ValidatedAt);
public enum CertificateType { Client, Server, CodeSigning, Notarization }

// Audit Types
public record AuthEvent(string EventId, string EventType, string Subject, string Action, bool Success, DateTime Timestamp, string? IPAddress, Dictionary<string, object>? Details = null);
public record AuthEventQuery(string? Subject = null, string? EventType = null, DateTime? From = null, DateTime? To = null, int Limit = 100);
public record ComplianceReportRequest(DateTime From, DateTime To, IEnumerable<string>? Standards = null);
public record ComplianceReport(string ReportId, DateTime From, DateTime To, int TotalEvents, int FailedAuthentications, int RevokedTokens, IEnumerable<ComplianceIssue> Issues, DateTime GeneratedAt);
public record ComplianceIssue(string IssueId, string Standard, string Description, string Severity);

public record HealthCheckResult(bool IsHealthy, string Version, DateTime Timestamp, int ActiveSessions, int PendingNotarizations);
