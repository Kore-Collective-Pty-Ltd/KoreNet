using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;

namespace Sentinel.Core.Services.Sovereign;

/// <summary>
/// Quantum Passport — Sovereign Digital Identity & Authentication Framework
/// Post-quantum cryptographic identity, biometric fusion, cross-border sovereign passport
/// Codename: PASSPORT-OMEGA-PRIME — KoreNet Sovereign Identity Architecture
/// Authority: LICK-SOVEREIGN | Clearance: QUANTUM-PRIME
/// </summary>
public interface IQuantumPassportService
{
    Task<QuantumPassport> IssueQuantumPassportAsync(QuantumPassportIssuanceRequest req, CancellationToken ct = default);
    Task<PassportVerificationResult> VerifyQuantumPassportAsync(string passportId, QuantumPassportVerificationProof proof, CancellationToken ct = default);
    Task<PassportRenewalResult> RenewQuantumPassportAsync(string passportId, PassportRenewalRequest req, CancellationToken ct = default);
    Task<PassportRevocationResult> RevokeQuantumPassportAsync(string passportId, string reason, string sovereignAuth, CancellationToken ct = default);
    Task<CrossBorderAuthResult> AuthenticateCrossBorderAsync(string passportId, string jurisdictionCode, CrossBorderAuthRequest req, CancellationToken ct = default);
    Task<SovereignBiometricHash> ComputeSovereignBiometricHashAsync(BiometricFusionData data, CancellationToken ct = default);
    Task<QuantumPassportStatus> GetPassportStatusAsync(string passportId, CancellationToken ct = default);
    Task<SovereignIdentityRecord> BuildSovereignIdentityRecordAsync(string koreId, CancellationToken ct = default);
    Task<PassportLedgerEntry> RecordPassportUsageAsync(string passportId, PassportUsageEvent usageEvent, CancellationToken ct = default);
    Task<QuantumPassportProof> GenerateQuantumProofAsync(string passportId, string proofType, CancellationToken ct = default);
    Task<JurisdictionalPassportStatus> GetJurisdictionalStatusAsync(string passportId, string[] jurisdictions, CancellationToken ct = default);
    Task<PassportBiometricUpdate> UpdateBiometricDataAsync(string passportId, BiometricFusionData data, CancellationToken ct = default);
    Task<SovereignPassportAudit> AuditPassportUsageAsync(string passportId, DateTime from, DateTime to, CancellationToken ct = default);
    Task<MultiJurisdictionPassport> IssueMultiJurisdictionPassportAsync(MultiJurisdictionPassportRequest req, CancellationToken ct = default);
    Task<PassportSovereignLink> LinkToSovereignChainAsync(string passportId, string sovereignChainId, CancellationToken ct = default);
}

public interface ISovereignSymbolicEngine
{
    Task<SymbolicIdentityResult> ResolveSymbolicIdentityAsync(string symbolicId, CancellationToken ct = default);
    Task<SymbolicComplianceResult> ValidateSymbolicComplianceAsync(SymbolicComplianceRequest req, CancellationToken ct = default);
    Task<SovereignSymbol> IssueNewSovereignSymbolAsync(SovereignSymbolRequest req, CancellationToken ct = default);
    Task<SymbolicLedgerEntry> RecordSymbolicEventAsync(SymbolicEvent evt, CancellationToken ct = default);
    Task<SymbolicGraphResult> GetSymbolicEntityGraphAsync(string symbolicId, CancellationToken ct = default);
    Task<SovereignSymbolVerification> VerifySovereignSymbolAsync(string symbolId, CancellationToken ct = default);
    Task<SymbolicAuditChain> GetSymbolicAuditChainAsync(string symbolicId, CancellationToken ct = default);
    Task<OmegaSymbolicReport> GenerateOmegaSymbolicReportAsync(string entityId, CancellationToken ct = default);
}

// ═══════════════════════════════════════════════════════════════════
// QUANTUM PASSPORT MODELS
// ═══════════════════════════════════════════════════════════════════

public class QuantumPassportIssuanceRequest
{
    public string KoreId { get; set; } = string.Empty;
    public string HolderFullName { get; set; } = string.Empty;
    public string HolderEntityType { get; set; } = "NATURAL_PERSON";
    public string IssuingAuthority { get; set; } = string.Empty;
    public string IssuingJurisdiction { get; set; } = string.Empty;
    public DateTime DateOfBirth { get; set; }
    public string Nationality { get; set; } = string.Empty;
    public BiometricFusionData BiometricData { get; set; } = new();
    public List<string> AuthorizedJurisdictions { get; set; } = new();
    public List<string> AuthorizedOperations { get; set; } = new();
    public string PassportTier { get; set; } = "SOVEREIGN";
    public int ValidityYears { get; set; } = 10;
    public string SovereignAuthorization { get; set; } = string.Empty;
    public string LICKSignature { get; set; } = string.Empty;
}

public class QuantumPassport
{
    public string PassportId { get; set; } = $"QP-{Guid.NewGuid():N}".ToUpper();
    public string KoreId { get; set; } = string.Empty;
    public string HolderFullName { get; set; } = string.Empty;
    public string HolderEntityType { get; set; } = string.Empty;
    public string IssuingAuthority { get; set; } = string.Empty;
    public string IssuingJurisdiction { get; set; } = string.Empty;
    public DateTime IssuedAt { get; set; } = DateTime.UtcNow;
    public DateTime ExpiresAt { get; set; }
    public string PassportTier { get; set; } = string.Empty;
    public List<string> AuthorizedJurisdictions { get; set; } = new();
    public List<string> AuthorizedOperations { get; set; } = new();
    public string QuantumPublicKey { get; set; } = string.Empty;
    public string BiometricHash { get; set; } = string.Empty;
    public string SovereignSignature { get; set; } = string.Empty;
    public string LICKHash { get; set; } = string.Empty;
    public string PostQuantumCertificate { get; set; } = string.Empty;
    public string BlockchainAnchor { get; set; } = string.Empty;
    public string Status { get; set; } = "ACTIVE";
    public Dictionary<string, string> JurisdictionalEndorsements { get; set; } = new();
    public string OmegaClassification { get; set; } = "PRIME-SOVEREIGN";
}

public class QuantumPassportVerificationProof
{
    public string QuantumSignatureProof { get; set; } = string.Empty;
    public string BiometricProof { get; set; } = string.Empty;
    public string LICKProof { get; set; } = string.Empty;
    public string ChallengeResponse { get; set; } = string.Empty;
    public DateTime ProofTimestamp { get; set; } = DateTime.UtcNow;
    public string ProofNonce { get; set; } = string.Empty;
}

public class PassportVerificationResult
{
    public string PassportId { get; set; } = string.Empty;
    public bool Verified { get; set; }
    public string VerificationLevel { get; set; } = string.Empty;
    public bool BiometricMatch { get; set; }
    public bool QuantumSignatureValid { get; set; }
    public bool LICKValid { get; set; }
    public bool BlockchainVerified { get; set; }
    public bool IsExpired { get; set; }
    public bool IsRevoked { get; set; }
    public string HolderName { get; set; } = string.Empty;
    public List<string> AuthorizedJurisdictions { get; set; } = new();
    public DateTime VerifiedAt { get; set; } = DateTime.UtcNow;
    public string SovereignAttestation { get; set; } = string.Empty;
}

public class PassportRenewalRequest
{
    public string CurrentPassportId { get; set; } = string.Empty;
    public BiometricFusionData UpdatedBiometrics { get; set; } = new();
    public int AdditionalYears { get; set; } = 5;
    public string RenewalAuthorization { get; set; } = string.Empty;
    public string SovereignSignature { get; set; } = string.Empty;
}

public class PassportRenewalResult
{
    public string NewPassportId { get; set; } = string.Empty;
    public string OldPassportId { get; set; } = string.Empty;
    public DateTime NewExpiryDate { get; set; }
    public string RenewalStatus { get; set; } = string.Empty;
    public string SovereignAttestation { get; set; } = string.Empty;
    public DateTime RenewedAt { get; set; } = DateTime.UtcNow;
}

public class PassportRevocationResult
{
    public string PassportId { get; set; } = string.Empty;
    public bool Revoked { get; set; }
    public string Reason { get; set; } = string.Empty;
    public string RevocationProof { get; set; } = string.Empty;
    public string BlockchainRevocationHash { get; set; } = string.Empty;
    public DateTime RevokedAt { get; set; } = DateTime.UtcNow;
    public string IssuingAuthoritySignature { get; set; } = string.Empty;
}

public class CrossBorderAuthRequest
{
    public string PassportId { get; set; } = string.Empty;
    public string PurposeCode { get; set; } = string.Empty;
    public string RequestingEntityId { get; set; } = string.Empty;
    public List<string> RequestedOperations { get; set; } = new();
    public Dictionary<string, string> JurisdictionalDocuments { get; set; } = new();
    public QuantumPassportVerificationProof Proof { get; set; } = new();
}

public class CrossBorderAuthResult
{
    public string SessionId { get; set; } = Guid.NewGuid().ToString();
    public string PassportId { get; set; } = string.Empty;
    public string JurisdictionCode { get; set; } = string.Empty;
    public bool Authorized { get; set; }
    public List<string> GrantedOperations { get; set; } = new();
    public DateTime AuthorizedAt { get; set; } = DateTime.UtcNow;
    public DateTime SessionExpiresAt { get; set; } = DateTime.UtcNow.AddHours(24);
    public string CrossBorderToken { get; set; } = string.Empty;
    public string SovereignAttestation { get; set; } = string.Empty;
}

public class BiometricFusionData
{
    public string FingerprintHash { get; set; } = string.Empty;
    public string IrisScanHash { get; set; } = string.Empty;
    public string FacialRecognitionHash { get; set; } = string.Empty;
    public string VoicePrintHash { get; set; } = string.Empty;
    public string DNAHash { get; set; } = string.Empty;
    public string BrainwavePatternHash { get; set; } = string.Empty;
    public string BehavioralBiometricHash { get; set; } = string.Empty;
    public string FusedBiometricHash { get; set; } = string.Empty;
    public DateTime CapturedAt { get; set; } = DateTime.UtcNow;
    public string CaptureDeviceId { get; set; } = string.Empty;
}

public class SovereignBiometricHash
{
    public string FusedHash { get; set; } = string.Empty;
    public string QuantumResistantHash { get; set; } = string.Empty;
    public string LatticeProof { get; set; } = string.Empty;
    public string ZeroKnowledgeProof { get; set; } = string.Empty;
    public DateTime ComputedAt { get; set; } = DateTime.UtcNow;
    public string AlgorithmVersion { get; set; } = "SPHINCS+-SHA3-256-KORE-v3";
}

public class QuantumPassportStatus
{
    public string PassportId { get; set; } = string.Empty;
    public string Status { get; set; } = string.Empty;
    public bool IsActive { get; set; }
    public bool IsRevoked { get; set; }
    public bool IsExpired { get; set; }
    public DateTime IssuedAt { get; set; }
    public DateTime ExpiresAt { get; set; }
    public int DaysUntilExpiry { get; set; }
    public DateTime LastUsedAt { get; set; }
    public int TotalUsageCount { get; set; }
    public List<string> ActiveJurisdictions { get; set; } = new();
    public string BlockchainStatus { get; set; } = string.Empty;
}

public class SovereignIdentityRecord
{
    public string KoreId { get; set; } = string.Empty;
    public string SovereignIdentityId { get; set; } = string.Empty;
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
    public List<QuantumPassport> Passports { get; set; } = new();
    public List<string> SovereignAttestations { get; set; } = new();
    public Dictionary<string, string> JurisdictionalStatus { get; set; } = new();
    public string PrimaryPassportId { get; set; } = string.Empty;
    public string IdentityTier { get; set; } = "SOVEREIGN";
    public bool KYCComplete { get; set; }
    public bool AMLCleared { get; set; }
    public string RiskRating { get; set; } = string.Empty;
    public string OmegaClearance { get; set; } = string.Empty;
}

public class PassportUsageEvent
{
    public string EventId { get; set; } = Guid.NewGuid().ToString();
    public string PassportId { get; set; } = string.Empty;
    public string EventType { get; set; } = string.Empty;
    public string JurisdictionCode { get; set; } = string.Empty;
    public string RequestingEntityId { get; set; } = string.Empty;
    public string Operation { get; set; } = string.Empty;
    public bool Success { get; set; }
    public string IPAddress { get; set; } = string.Empty;
    public Dictionary<string, object> Context { get; set; } = new();
    public DateTime OccurredAt { get; set; } = DateTime.UtcNow;
}

public class PassportLedgerEntry
{
    public string EntryId { get; set; } = Guid.NewGuid().ToString();
    public string PassportId { get; set; } = string.Empty;
    public PassportUsageEvent Event { get; set; } = new();
    public string ImmutableHash { get; set; } = string.Empty;
    public string PreviousHash { get; set; } = string.Empty;
    public long SequenceNumber { get; set; }
    public string BlockchainTxHash { get; set; } = string.Empty;
    public DateTime RecordedAt { get; set; } = DateTime.UtcNow;
}

public class QuantumPassportProof
{
    public string PassportId { get; set; } = string.Empty;
    public string ProofType { get; set; } = string.Empty;
    public string ProofData { get; set; } = string.Empty;
    public string QuantumSignature { get; set; } = string.Empty;
    public string LatticeCommitment { get; set; } = string.Empty;
    public string ZKProof { get; set; } = string.Empty;
    public DateTime GeneratedAt { get; set; } = DateTime.UtcNow;
    public DateTime ExpiresAt { get; set; } = DateTime.UtcNow.AddMinutes(15);
    public string ProofNonce { get; set; } = string.Empty;
}

public class JurisdictionalPassportStatus
{
    public string PassportId { get; set; } = string.Empty;
    public Dictionary<string, JurisdictionPassportEntry> JurisdictionStatuses { get; set; } = new();
    public int AuthorizedJurisdictionsCount { get; set; }
    public List<string> PendingJurisdictions { get; set; } = new();
    public List<string> RevokedJurisdictions { get; set; } = new();
}

public class JurisdictionPassportEntry
{
    public string JurisdictionCode { get; set; } = string.Empty;
    public string Status { get; set; } = string.Empty;
    public DateTime AuthorizedAt { get; set; }
    public DateTime? ExpiresAt { get; set; }
    public List<string> AllowedOperations { get; set; } = new();
    public string LocalAuthority { get; set; } = string.Empty;
}

public class PassportBiometricUpdate
{
    public string PassportId { get; set; } = string.Empty;
    public string UpdateStatus { get; set; } = string.Empty;
    public string NewBiometricHash { get; set; } = string.Empty;
    public string QuantumSignatureUpdated { get; set; } = string.Empty;
    public DateTime UpdatedAt { get; set; } = DateTime.UtcNow;
    public string SovereignAttestation { get; set; } = string.Empty;
}

public class SovereignPassportAudit
{
    public string PassportId { get; set; } = string.Empty;
    public DateTime From { get; set; }
    public DateTime To { get; set; }
    public long TotalUsageEvents { get; set; }
    public Dictionary<string, int> UsageByJurisdiction { get; set; } = new();
    public Dictionary<string, int> UsageByOperation { get; set; } = new();
    public List<string> AnomaliesDetected { get; set; } = new();
    public bool IntegrityIntact { get; set; }
    public string AuditChainHash { get; set; } = string.Empty;
    public string SovereignAttestation { get; set; } = string.Empty;
}

public class MultiJurisdictionPassportRequest
{
    public QuantumPassportIssuanceRequest BaseRequest { get; set; } = new();
    public Dictionary<string, string> JurisdictionalAuthorizations { get; set; } = new();
    public List<string> MultiJurisdictionTreaties { get; set; } = new();
    public string SupraNationalAuthority { get; set; } = string.Empty;
}

public class MultiJurisdictionPassport
{
    public QuantumPassport BasePassport { get; set; } = new();
    public Dictionary<string, string> JurisdictionalChapters { get; set; } = new();
    public List<string> TreatyBasis { get; set; } = new();
    public string SupraNationalSignature { get; set; } = string.Empty;
    public int JurisdictionCount { get; set; }
}

public class PassportSovereignLink
{
    public string PassportId { get; set; } = string.Empty;
    public string SovereignChainId { get; set; } = string.Empty;
    public string LinkHash { get; set; } = string.Empty;
    public string LinkStatus { get; set; } = string.Empty;
    public DateTime LinkedAt { get; set; } = DateTime.UtcNow;
    public string SovereignAttestation { get; set; } = string.Empty;
}

// ═══════════════════════════════════════════════════════════════════
// SOVEREIGN SYMBOLIC ENGINE MODELS
// ═══════════════════════════════════════════════════════════════════

public class SymbolicIdentityResult
{
    public string SymbolicId { get; set; } = string.Empty;
    public string ResolvedEntityId { get; set; } = string.Empty;
    public string EntityType { get; set; } = string.Empty;
    public string SymbolicMeaning { get; set; } = string.Empty;
    public string SovereignLink { get; set; } = string.Empty;
    public Dictionary<string, string> SymbolicAttributes { get; set; } = new();
    public bool IsActive { get; set; }
    public string QuantumBinding { get; set; } = string.Empty;
}

public class SymbolicComplianceRequest
{
    public string SymbolicId { get; set; } = string.Empty;
    public List<string> ComplianceRules { get; set; } = new();
    public string JurisdictionCode { get; set; } = string.Empty;
    public string OperationType { get; set; } = string.Empty;
    public Dictionary<string, object> OperationContext { get; set; } = new();
}

public class SymbolicComplianceResult
{
    public string SymbolicId { get; set; } = string.Empty;
    public bool Compliant { get; set; }
    public List<string> PassedRules { get; set; } = new();
    public List<string> FailedRules { get; set; } = new();
    public string SovereignRuling { get; set; } = string.Empty;
    public string QuantumProof { get; set; } = string.Empty;
    public DateTime ValidatedAt { get; set; } = DateTime.UtcNow;
}

public class SovereignSymbolRequest
{
    public string EntityId { get; set; } = string.Empty;
    public string SymbolType { get; set; } = string.Empty;
    public string IssuingAuthority { get; set; } = string.Empty;
    public Dictionary<string, string> SymbolAttributes { get; set; } = new();
    public string SovereignAuth { get; set; } = string.Empty;
    public string LICKSignature { get; set; } = string.Empty;
}

public class SovereignSymbol
{
    public string SymbolId { get; set; } = $"SS-{Guid.NewGuid():N}".ToUpper();
    public string EntityId { get; set; } = string.Empty;
    public string SymbolType { get; set; } = string.Empty;
    public string SymbolCode { get; set; } = string.Empty;
    public string IssuingAuthority { get; set; } = string.Empty;
    public DateTime IssuedAt { get; set; } = DateTime.UtcNow;
    public DateTime? ExpiresAt { get; set; }
    public string SovereignSignature { get; set; } = string.Empty;
    public string QuantumBinding { get; set; } = string.Empty;
    public string BlockchainAnchor { get; set; } = string.Empty;
    public string LICKHash { get; set; } = string.Empty;
}

public class SymbolicEvent
{
    public string EventId { get; set; } = Guid.NewGuid().ToString();
    public string SymbolicId { get; set; } = string.Empty;
    public string EventType { get; set; } = string.Empty;
    public string ActorSymbolicId { get; set; } = string.Empty;
    public Dictionary<string, object> EventData { get; set; } = new();
    public DateTime OccurredAt { get; set; } = DateTime.UtcNow;
    public string SovereignContext { get; set; } = string.Empty;
}

public class SymbolicLedgerEntry
{
    public string EntryId { get; set; } = Guid.NewGuid().ToString();
    public SymbolicEvent Event { get; set; } = new();
    public string ImmutableHash { get; set; } = string.Empty;
    public string PreviousHash { get; set; } = string.Empty;
    public long Sequence { get; set; }
    public string QuantumSignature { get; set; } = string.Empty;
    public DateTime RecordedAt { get; set; } = DateTime.UtcNow;
}

public class SymbolicGraphResult
{
    public string SymbolicId { get; set; } = string.Empty;
    public List<SymbolicGraphNode> Nodes { get; set; } = new();
    public List<SymbolicGraphEdge> Edges { get; set; } = new();
    public string SovereignSummary { get; set; } = string.Empty;
}

public class SymbolicGraphNode
{
    public string NodeId { get; set; } = string.Empty;
    public string SymbolicType { get; set; } = string.Empty;
    public string Label { get; set; } = string.Empty;
    public bool IsActive { get; set; }
    public double Centrality { get; set; }
}

public class SymbolicGraphEdge
{
    public string From { get; set; } = string.Empty;
    public string To { get; set; } = string.Empty;
    public string RelationType { get; set; } = string.Empty;
    public double Weight { get; set; }
    public string SovereignContext { get; set; } = string.Empty;
}

public class SovereignSymbolVerification
{
    public string SymbolId { get; set; } = string.Empty;
    public bool IsValid { get; set; }
    public bool IsActive { get; set; }
    public bool IsExpired { get; set; }
    public bool IsRevoked { get; set; }
    public bool QuantumSignatureValid { get; set; }
    public bool BlockchainVerified { get; set; }
    public string SovereignAttestation { get; set; } = string.Empty;
    public DateTime VerifiedAt { get; set; } = DateTime.UtcNow;
}

public class SymbolicAuditChain
{
    public string SymbolicId { get; set; } = string.Empty;
    public List<SymbolicLedgerEntry> ChainEntries { get; set; } = new();
    public string ChainRootHash { get; set; } = string.Empty;
    public bool IntegrityValid { get; set; }
    public long ChainLength { get; set; }
}

public class OmegaSymbolicReport
{
    public string EntityId { get; set; } = string.Empty;
    public DateTime GeneratedAt { get; set; } = DateTime.UtcNow;
    public List<SovereignSymbol> ActiveSymbols { get; set; } = new();
    public List<SymbolicLedgerEntry> RecentEvents { get; set; } = new();
    public string SymbolicHealthStatus { get; set; } = string.Empty;
    public string SovereignAlignment { get; set; } = string.Empty;
    public string OmegaClassification { get; set; } = "PRIME";
    public string GrandmasterEndorsement { get; set; } = string.Empty;
}
