namespace KCSA.Module.Services;

public interface IKCSAService
{
    // Health
    Task<HealthCheckResult> GetHealthAsync();
    
    // Kore Collective Sovereign Authority Operations
    Task<SovereignAuthorization> AuthorizeSovereignActionAsync(SovereignActionRequest request);
    Task<SovereignStatus> GetSovereignStatusAsync(string entityId);
    Task<IEnumerable<SovereignEntity>> ListSovereignEntitiesAsync(SovereignQueryRequest query);
    
    // Authority Management
    Task<AuthorityResult> RegisterAuthorityAsync(RegisterAuthorityRequest request);
    Task<AuthorityInfo> GetAuthorityAsync(string authorityId);
    Task<bool> UpdateAuthorityAsync(string authorityId, AuthorityUpdate update);
    Task<bool> RevokeAuthorityAsync(string authorityId, string reason);
    Task<IEnumerable<AuthorityInfo>> ListAuthoritiesAsync(string? jurisdiction = null);
    
    // Sovereign Signatures
    Task<SignatureResult> CreateSovereignSignatureAsync(SignatureRequest request);
    Task<VerificationResult> VerifySovereignSignatureAsync(string signatureId);
    Task<IEnumerable<SignatureInfo>> GetSignaturesForDocumentAsync(string documentId);
    Task<MultiSigResult> CreateMultiSignatureAsync(MultiSigRequest request);
    
    // Compliance & Governance
    Task<ComplianceResult> CheckComplianceAsync(ComplianceCheckRequest request);
    Task<GovernanceDecision> SubmitGovernanceProposalAsync(GovernanceProposal proposal);
    Task<GovernanceDecision> GetGovernanceDecisionAsync(string proposalId);
    Task<IEnumerable<GovernanceProposal>> ListActiveProposalsAsync();
    Task<VoteResult> CastVoteAsync(string proposalId, VoteRequest request);
    
    // Jurisdiction Management
    Task<JurisdictionResult> RegisterJurisdictionAsync(JurisdictionRequest request);
    Task<JurisdictionInfo> GetJurisdictionAsync(string jurisdictionId);
    Task<IEnumerable<JurisdictionInfo>> ListJurisdictionsAsync();
    Task<bool> UpdateJurisdictionRulesAsync(string jurisdictionId, JurisdictionRules rules);
    
    // Treaty & Agreement Management
    Task<TreatyResult> CreateTreatyAsync(TreatyRequest request);
    Task<TreatyInfo> GetTreatyAsync(string treatyId);
    Task<bool> SignTreatyAsync(string treatyId, string authorityId, string signature);
    Task<IEnumerable<TreatyInfo>> ListTreatiesAsync(string? partyId = null);
    
    // Audit & Reporting
    Task<AuditTrail> GetAuditTrailAsync(string entityId, DateTime? from = null, DateTime? to = null);
    Task<SovereignReport> GenerateReportAsync(ReportRequest request);
}

// Sovereign Types
public record SovereignActionRequest(string ActionType, string EntityId, string AuthorityId, Dictionary<string, object> ActionData, string? Justification = null);
public record SovereignAuthorization(bool IsAuthorized, string? AuthorizationId, string Status, DateTime? ExpiresAt, IEnumerable<string> Conditions, string? ErrorMessage);
public record SovereignStatus(string EntityId, string Status, string Jurisdiction, IEnumerable<string> ActiveAuthorities, DateTime LastUpdated);
public record SovereignEntity(string EntityId, string Name, string Type, string Jurisdiction, string Status, DateTime RegisteredAt);
public record SovereignQueryRequest(string? Jurisdiction = null, string? Type = null, string? Status = null, int Limit = 50, int Offset = 0);

// Authority Types
public record RegisterAuthorityRequest(string Name, string Type, string Jurisdiction, IEnumerable<string> Permissions, string PublicKey, Dictionary<string, object>? Metadata = null);
public record AuthorityResult(bool Success, string? AuthorityId, string Status, string? ErrorMessage);
public record AuthorityInfo(string AuthorityId, string Name, string Type, string Jurisdiction, IEnumerable<string> Permissions, string Status, DateTime RegisteredAt, DateTime? RevokedAt);
public record AuthorityUpdate(string? Name = null, IEnumerable<string>? Permissions = null, string? Status = null);

// Signature Types
public record SignatureRequest(string DocumentId, string AuthorityId, string DocumentHash, string SignatureType = "sovereign");
public record SignatureResult(bool Success, string? SignatureId, string? Signature, DateTime SignedAt, string? ErrorMessage);
public record VerificationResult(bool IsValid, string SignatureId, string AuthorityId, DateTime VerifiedAt, string? ErrorMessage);
public record SignatureInfo(string SignatureId, string DocumentId, string AuthorityId, string SignatureType, DateTime SignedAt, bool IsValid);
public record MultiSigRequest(string DocumentId, IEnumerable<string> AuthorityIds, int RequiredSignatures, string DocumentHash);
public record MultiSigResult(bool Success, string? MultiSigId, int CollectedSignatures, int RequiredSignatures, string Status, string? ErrorMessage);

// Compliance Types
public record ComplianceCheckRequest(string EntityId, string ComplianceType, Dictionary<string, object>? CheckData = null);
public record ComplianceResult(bool IsCompliant, string EntityId, IEnumerable<ComplianceIssue> Issues, DateTime CheckedAt);
public record ComplianceIssue(string Code, string Description, string Severity, string? Recommendation);

// Governance Types
public record GovernanceProposal(string Title, string Description, string ProposalType, string ProposerId, Dictionary<string, object> ProposalData, DateTime VotingEndsAt);
public record GovernanceDecision(string ProposalId, string Status, int VotesFor, int VotesAgainst, int Abstentions, DateTime? DecidedAt, string? Outcome);
public record VoteRequest(string VoterId, string Vote, string? Justification = null);
public record VoteResult(bool Success, string ProposalId, string Vote, DateTime VotedAt, string? ErrorMessage);

// Jurisdiction Types
public record JurisdictionRequest(string Name, string Code, string Type, JurisdictionRules Rules, Dictionary<string, object>? Metadata = null);
public record JurisdictionResult(bool Success, string? JurisdictionId, string? ErrorMessage);
public record JurisdictionInfo(string JurisdictionId, string Name, string Code, string Type, JurisdictionRules Rules, DateTime RegisteredAt);
public record JurisdictionRules(IEnumerable<string> RequiredCompliance, IEnumerable<string> AllowedOperations, decimal? TransactionLimit, Dictionary<string, object>? CustomRules = null);

// Treaty Types
public record TreatyRequest(string Title, string Description, IEnumerable<string> PartyIds, Dictionary<string, object> Terms, DateTime EffectiveDate, DateTime? ExpirationDate = null);
public record TreatyResult(bool Success, string? TreatyId, string Status, string? ErrorMessage);
public record TreatyInfo(string TreatyId, string Title, IEnumerable<string> PartyIds, IEnumerable<string> SignedByIds, string Status, DateTime CreatedAt, DateTime? EffectiveDate);

// Audit Types
public record AuditTrail(string EntityId, IEnumerable<AuditEntry> Entries, DateTime From, DateTime To);
public record AuditEntry(DateTime Timestamp, string Action, string ActorId, string Description, Dictionary<string, object>? Data);
public record ReportRequest(string ReportType, DateTime From, DateTime To, string? EntityId = null, string Format = "pdf");
public record SovereignReport(string ReportId, byte[] Content, string Format, DateTime GeneratedAt);

public record HealthCheckResult(bool IsHealthy, string Version, DateTime Timestamp, int ActiveAuthorities, int PendingProposals);
public record ServiceRequest(string Operation, Dictionary<string, object> Parameters);
public record ServiceResult(bool Success, string Message, Dictionary<string, object> Data);
