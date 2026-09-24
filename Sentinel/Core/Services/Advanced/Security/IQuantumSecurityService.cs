using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;

namespace Sentinel.Core.Services.Advanced.Security;

public interface IQuantumSecurityService
{
    Task<QuantumEncryptionResult> EncryptQuantumResistantAsync(byte[] data, CancellationToken cancellationToken = default);
    Task<byte[]> DecryptQuantumResistantAsync(QuantumEncryptionResult encryptedData, CancellationToken cancellationToken = default);
    Task<QuantumSignatureResult> SignQuantumResistantAsync(byte[] data, CancellationToken cancellationToken = default);
    Task<bool> VerifyQuantumSignatureAsync(byte[] data, QuantumSignatureResult signature, CancellationToken cancellationToken = default);
    Task<QuantumKeyExchangeResult> PerformQuantumKeyExchangeAsync(string participantId, CancellationToken cancellationToken = default);
}

public interface IZeroTrustService
{
    Task<ZeroTrustVerificationResult> VerifyIdentityAsync(string userId, string deviceId, string location, CancellationToken cancellationToken = default);
    Task<AccessDecision> EvaluateAccessRequestAsync(AccessRequest request, CancellationToken cancellationToken = default);
    Task<ContinuousAuthResult> PerformContinuousAuthenticationAsync(string sessionId, CancellationToken cancellationToken = default);
    Task<ThreatIntelligenceResult> CheckThreatIntelligenceAsync(string ipAddress, CancellationToken cancellationToken = default);
}

public class QuantumEncryptionResult
{
    public byte[] CipherText { get; set; } = Array.Empty<byte>();
    public byte[] QuantumKey { get; set; } = Array.Empty<byte>();
    public string Algorithm { get; set; } = "CRYSTALS-Kyber";
    public Dictionary<string, string> Metadata { get; set; } = new();
}

public class QuantumSignatureResult
{
    public byte[] Signature { get; set; } = Array.Empty<byte>();
    public byte[] PublicKey { get; set; } = Array.Empty<byte>();
    public string Algorithm { get; set; } = "CRYSTALS-Dilithium";
    public DateTime SignedAt { get; set; }
}

public class QuantumKeyExchangeResult
{
    public byte[] SharedSecret { get; set; } = Array.Empty<byte>();
    public string SessionId { get; set; } = string.Empty;
    public DateTime ExpiresAt { get; set; }
}

public class ZeroTrustVerificationResult
{
    public bool IsVerified { get; set; }
    public double TrustScore { get; set; }
    public List<string> VerificationFactors { get; set; } = new();
    public string RiskLevel { get; set; } = string.Empty;
}

public class AccessRequest
{
    public string UserId { get; set; } = string.Empty;
    public string ResourceId { get; set; } = string.Empty;
    public string Action { get; set; } = string.Empty;
    public Dictionary<string, string> Context { get; set; } = new();
}

public class AccessDecision
{
    public bool IsGranted { get; set; }
    public string Reason { get; set; } = string.Empty;
    public List<string> RequiredActions { get; set; } = new();
    public TimeSpan? ExpiresIn { get; set; }
}

public class ContinuousAuthResult
{
    public bool IsAuthenticated { get; set; }
    public double AuthenticationScore { get; set; }
    public bool RequiresReAuthentication { get; set; }
}

public class ThreatIntelligenceResult
{
    public bool IsThreat { get; set; }
    public double ThreatScore { get; set; }
    public List<string> ThreatCategories { get; set; } = new();
    public Dictionary<string, object> ThreatData { get; set; } = new();
}
