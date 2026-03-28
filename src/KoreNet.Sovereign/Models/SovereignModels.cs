using System;
using System.Collections.Generic;
using System.ComponentModel.DataAnnotations;
using System.Text.Json.Serialization;

namespace KoreNet.Sovereign.Models
{
    [JsonConverter(typeof(JsonStringEnumConverter))]
    public enum ConstitutionalArticleType
    {
        DigitalSovereigntyDoctrine,
        VoluntaryJurisdictionClause,
        RegulatedSovereignMemberExemption,
        MonetaryDelimitationGuardrail,
        TerritorialOptionalityClause,
        ConflictOfLawHierarchy,
        TransparencyMandate,
        TreasuryGovernanceMandate,
        AmendmentSupermajorityRule,
        CanonBlockUnauthorizedCurrency
    }

    [JsonConverter(typeof(JsonStringEnumConverter))]
    public enum ConstitutionalStatus
    {
        Draft,
        Proposed,
        Ratified,
        Active,
        Amended,
        Superseded,
        Revoked
    }

    [JsonConverter(typeof(JsonStringEnumConverter))]
    public enum ExemptionCategory
    {
        CentralBank,
        StatutoryMonetaryAuthority,
        RegulatedSovereignMember,
        InternationalMonetaryBody,
        SupernationalFinancialInstitution
    }

    [JsonConverter(typeof(JsonStringEnumConverter))]
    public enum MonetaryGuardrailType
    {
        NoFiatDeclaration,
        NoLegalTenderClaim,
        NoUnlicensedBankingRepresentation,
        NoUnauthorizedCurrencyClaim,
        NoCentralBankImpersonation,
        NoSovereignDebtIssuance
    }

    [JsonConverter(typeof(JsonStringEnumConverter))]
    public enum TerritorialFrameworkType
    {
        CharterCity,
        SpecialAdministrativeZone,
        FreeTradeZone,
        DigitalJurisdiction,
        BilateralTreatyZone
    }

    [JsonConverter(typeof(JsonStringEnumConverter))]
    public enum AmendmentVoteOutcome
    {
        Pending,
        Approved,
        Rejected,
        Withdrawn,
        Deferred
    }

    public class ConstitutionalArticle
    {
        [Required]
        public string ArticleId { get; set; } = string.Empty;

        [Required]
        public ConstitutionalArticleType ArticleType { get; set; }

        [Required]
        public string Title { get; set; } = string.Empty;

        [Required]
        public string Content { get; set; } = string.Empty;

        public string Preamble { get; set; } = string.Empty;

        public ConstitutionalStatus Status { get; set; } = ConstitutionalStatus.Draft;

        public string Version { get; set; } = "7777.7.7";

        public int SequenceNumber { get; set; }

        public string ParentArticleId { get; set; } = string.Empty;

        public List<string> CrossLinkedArticleIds { get; set; } = new();

        public string GenesisAnchorHash { get; set; } = string.Empty;

        public DateTime RatifiedAt { get; set; }

        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

        public DateTime LastModifiedAt { get; set; } = DateTime.UtcNow;

        public string RatifiedBy { get; set; } = string.Empty;

        public Dictionary<string, string> Metadata { get; set; } = new();
    }

    public class SovereignExemption
    {
        [Required]
        public string ExemptionId { get; set; } = string.Empty;

        [Required]
        public ExemptionCategory Category { get; set; }

        [Required]
        public string EntityName { get; set; } = string.Empty;

        public string EntityIdentifier { get; set; } = string.Empty;

        public string Jurisdiction { get; set; } = string.Empty;

        public string ExemptionScope { get; set; } = string.Empty;

        public string LegalBasis { get; set; } = string.Empty;

        public bool IsActive { get; set; } = true;

        public DateTime GrantedAt { get; set; } = DateTime.UtcNow;

        public DateTime? ExpiresAt { get; set; }

        public string GrantedBy { get; set; } = string.Empty;

        public string GenesisAnchorHash { get; set; } = string.Empty;

        public Dictionary<string, string> Metadata { get; set; } = new();
    }

    public class MonetaryGuardrail
    {
        [Required]
        public string GuardrailId { get; set; } = string.Empty;

        [Required]
        public MonetaryGuardrailType GuardrailType { get; set; }

        [Required]
        public string Description { get; set; } = string.Empty;

        public string EnforcementRule { get; set; } = string.Empty;

        public string ViolationConsequence { get; set; } = string.Empty;

        public bool IsEnforced { get; set; } = true;

        public DateTime EffectiveFrom { get; set; } = DateTime.UtcNow;

        public string GenesisAnchorHash { get; set; } = string.Empty;

        public Dictionary<string, string> Metadata { get; set; } = new();
    }

    public class TerritorialOptionality
    {
        [Required]
        public string OptionId { get; set; } = string.Empty;

        [Required]
        public TerritorialFrameworkType FrameworkType { get; set; }

        [Required]
        public string FrameworkName { get; set; } = string.Empty;

        public string Description { get; set; } = string.Empty;

        public string HostJurisdiction { get; set; } = string.Empty;

        public string GoverningLaw { get; set; } = string.Empty;

        public string ConflictOfLawRule { get; set; } = string.Empty;

        public bool HostLawSupremacy { get; set; } = true;

        public bool IsActive { get; set; }

        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

        public string GenesisAnchorHash { get; set; } = string.Empty;

        public Dictionary<string, string> Metadata { get; set; } = new();
    }

    public class AmendmentProposal
    {
        [Required]
        public string ProposalId { get; set; } = string.Empty;

        [Required]
        public string TargetArticleId { get; set; } = string.Empty;

        [Required]
        public string ProposedChange { get; set; } = string.Empty;

        public string Rationale { get; set; } = string.Empty;

        public string ProposedBy { get; set; } = string.Empty;

        public DateTime ProposedAt { get; set; } = DateTime.UtcNow;

        public int VotesFor { get; set; }

        public int VotesAgainst { get; set; }

        public int TotalEligibleVoters { get; set; }

        public double SupermajorityThreshold { get; set; } = 0.667;

        public AmendmentVoteOutcome Outcome { get; set; } = AmendmentVoteOutcome.Pending;

        public DateTime? ResolvedAt { get; set; }

        public string GenesisAnchorHash { get; set; } = string.Empty;

        public Dictionary<string, string> Metadata { get; set; } = new();
    }

    public class CanonBlock
    {
        [Required]
        public string BlockId { get; set; } = string.Empty;

        [Required]
        public string ViolationType { get; set; } = string.Empty;

        [Required]
        public string BlockedContent { get; set; } = string.Empty;

        public string DetectedBy { get; set; } = string.Empty;

        public string BlockReason { get; set; } = string.Empty;

        public MonetaryGuardrailType ViolatedGuardrail { get; set; }

        public DateTime BlockedAt { get; set; } = DateTime.UtcNow;

        public bool IsResolved { get; set; }

        public string ResolutionNotes { get; set; } = string.Empty;

        public string GenesisAnchorHash { get; set; } = string.Empty;

        public Dictionary<string, string> Metadata { get; set; } = new();
    }

    public class ConflictOfLawEntry
    {
        [Required]
        public string EntryId { get; set; } = string.Empty;

        [Required]
        public string PrimaryJurisdiction { get; set; } = string.Empty;

        [Required]
        public string SecondaryJurisdiction { get; set; } = string.Empty;

        public string ConflictDescription { get; set; } = string.Empty;

        public string ResolutionRule { get; set; } = string.Empty;

        public int PriorityOrder { get; set; }

        public bool HostLawPrevails { get; set; } = true;

        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

        public string GenesisAnchorHash { get; set; } = string.Empty;

        public Dictionary<string, string> Metadata { get; set; } = new();
    }

    public class ConstitutionalValidationResult
    {
        public bool IsValid { get; set; }

        public string ArticleId { get; set; } = string.Empty;

        public List<string> Violations { get; set; } = new();

        public List<string> Warnings { get; set; } = new();

        public List<CanonBlock> CanonBlocks { get; set; } = new();

        public DateTime ValidatedAt { get; set; } = DateTime.UtcNow;

        public string ValidatedBy { get; set; } = string.Empty;

        public Dictionary<string, string> Metadata { get; set; } = new();
    }

    public class ConstitutionalManifest
    {
        [Required]
        public string ManifestId { get; set; } = string.Empty;

        public string Version { get; set; } = "7777.7.7";

        public List<ConstitutionalArticle> Articles { get; set; } = new();

        public List<SovereignExemption> Exemptions { get; set; } = new();

        public List<MonetaryGuardrail> Guardrails { get; set; } = new();

        public List<TerritorialOptionality> TerritorialOptions { get; set; } = new();

        public List<ConflictOfLawEntry> ConflictOfLawHierarchy { get; set; } = new();

        public int TotalArticles { get; set; }

        public int ActiveArticles { get; set; }

        public string GenesisAnchorHash { get; set; } = string.Empty;

        public DateTime GeneratedAt { get; set; } = DateTime.UtcNow;

        public Dictionary<string, string> Metadata { get; set; } = new();
    }

    public class SovereignOrchestrationResult
    {
        public string TraceId { get; set; } = string.Empty;
        public string Operation { get; set; } = string.Empty;
        public bool Success { get; set; }
        public string Message { get; set; } = string.Empty;
        public DateTime StartTime { get; set; }
        public DateTime EndTime { get; set; }
        public int RepeatCycles { get; set; }
        public int ParallelConcurrency { get; set; }
        public Dictionary<int, SovereignCycleResult> CycleResults { get; set; } = new();
        public int TotalModuleIntegrations { get; set; }
        public int TotalBlockchainIntegrations { get; set; }
        public int TotalRailIntegrations { get; set; }
        public int TotalComplianceChecks { get; set; }
        public int TotalLickVariantChecks { get; set; }
        public string OmegaState { get; set; } = string.Empty;
        public string OrchestrationLevel { get; set; } = string.Empty;
        public string QuantumSignature { get; set; } = string.Empty;
        public string GenesisAnchorHash { get; set; } = string.Empty;
    }

    public class SovereignCycleResult
    {
        public int CycleNumber { get; set; }
        public bool Success { get; set; }
        public DateTime StartTime { get; set; }
        public DateTime EndTime { get; set; }
        public int ModulesInitialized { get; set; }
        public int BlockchainsInitialized { get; set; }
        public int RailsInitialized { get; set; }
        public int ComplianceInitialized { get; set; }
        public int LickVariantsInitialized { get; set; }
    }

    public class SovereignEcosystemStatus
    {
        public string TraceId { get; set; } = string.Empty;
        public DateTime Timestamp { get; set; }
        public int RepeatCycles { get; set; }
        public int ParallelConcurrency { get; set; }
        public Dictionary<int, SovereignCycleStatus> CycleStatuses { get; set; } = new();
        public int TotalModulesIntegrated { get; set; }
        public int TotalBlockchainsIntegrated { get; set; }
        public int TotalRailsIntegrated { get; set; }
        public int TotalComplianceFrameworks { get; set; }
        public int TotalLickVariants { get; set; }
        public string OmegaState { get; set; } = string.Empty;
        public string OrchestrationLevel { get; set; } = string.Empty;
        public bool AllCyclesHealthy { get; set; }
        public int ConstitutionalArticleCount { get; set; }
        public int ActiveGuardrailCount { get; set; }
        public int ActiveExemptionCount { get; set; }
    }

    public class SovereignCycleStatus
    {
        public int CycleNumber { get; set; }
        public bool Healthy { get; set; }
        public int ModulesActive { get; set; }
        public int BlockchainsActive { get; set; }
        public int RailsActive { get; set; }
        public int ComplianceActive { get; set; }
        public int LickVariantsActive { get; set; }
        public int CurrenciesActive { get; set; }
    }

    public class SovereignMilitaryAuditResult
    {
        public string TraceId { get; set; } = string.Empty;
        public string OperationId { get; set; } = string.Empty;
        public DateTime Timestamp { get; set; }
        public int RepeatCycles { get; set; }
        public int ParallelConcurrency { get; set; }
        public Dictionary<int, SovereignCycleAudit> CycleAudits { get; set; } = new();
        public bool AllCyclesPassed { get; set; }
        public int TotalAuditChecks { get; set; }
        public string AuditLevel { get; set; } = string.Empty;
        public string GenesisAnchorHash { get; set; } = string.Empty;
    }

    public class SovereignCycleAudit
    {
        public int CycleNumber { get; set; }
        public bool Passed { get; set; }
        public int AuditChecks { get; set; }
        public string OperationId { get; set; } = string.Empty;
        public int LickVariantsVerified { get; set; }
        public int IntegrationLevelsVerified { get; set; }
    }

    public class SovereignQuantumMeshResult
    {
        public string TraceId { get; set; } = string.Empty;
        public DateTime Timestamp { get; set; }
        public int RepeatCycles { get; set; }
        public int ParallelConcurrency { get; set; }
        public Dictionary<int, SovereignCycleMeshState> CycleMeshStates { get; set; } = new();
        public bool AllCyclesCoherent { get; set; }
        public int TotalMeshNodes { get; set; }
        public string QuantumState { get; set; } = string.Empty;
    }

    public class SovereignCycleMeshState
    {
        public int CycleNumber { get; set; }
        public bool Coherent { get; set; }
        public int NodesActive { get; set; }
        public decimal EntanglementStrength { get; set; }
        public int LickVariantsActive { get; set; }
        public int BlockchainsActive { get; set; }
    }

    public class GenesisAuditResult
    {
        public string AuditId { get; set; } = string.Empty;
        public string AuditType { get; set; } = string.Empty;
        public string OperationId { get; set; } = string.Empty;
        public string Initiator { get; set; } = string.Empty;
        public string Version { get; set; } = string.Empty;
        public DateTime StartTime { get; set; }
        public DateTime EndTime { get; set; }
        public bool OverallPass { get; set; }
        public bool AllDomainsPass { get; set; }
        public bool AllLickVariantsPass { get; set; }
        public bool AllCompliancePass { get; set; }
        public int TotalDomainsAudited { get; set; }
        public int TotalLickVariantsVerified { get; set; }
        public int TotalComplianceChecks { get; set; }
        public Dictionary<string, GenesisAuditDomainResult> DomainResults { get; set; } = new();
        public string GenesisAnchorHash { get; set; } = string.Empty;
        public string QuantumSignature { get; set; } = string.Empty;
        public List<string> Errors { get; set; } = new();
    }

    public class GenesisAuditDomainResult
    {
        public string Domain { get; set; } = string.Empty;
        public bool Passed { get; set; }
        public int ChecksPerformed { get; set; }
        public int Cycle { get; set; }
        public string Details { get; set; } = string.Empty;
    }

    public class SovereignHealthCheck
    {
        public string CheckId { get; set; } = string.Empty;
        public DateTime Timestamp { get; set; }
        public string Version { get; set; } = string.Empty;
        public bool OverallHealthy { get; set; }
        public Dictionary<string, SovereignModuleHealthCheck> ModuleChecks { get; set; } = new();
        public int TotalModulesChecked { get; set; }
        public int HealthyModules { get; set; }
        public int TotalLickVariantsChecked { get; set; }
        public int LickVariantsHealthy { get; set; }
        public int ConstitutionalArticleCount { get; set; }
        public int ActiveGuardrailCount { get; set; }
        public int ActiveExemptionCount { get; set; }
        public string GenesisAnchorHash { get; set; } = string.Empty;
    }

    public class SovereignModuleHealthCheck
    {
        public string ModuleName { get; set; } = string.Empty;
        public int Cycle { get; set; }
        public bool Healthy { get; set; }
        public long ResponseTimeMs { get; set; }
        public DateTime CheckedAt { get; set; }
    }

    public class SovereignModuleHealth
    {
        public string ModuleName { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public DateTime LastHeartbeat { get; set; }
        public bool Healthy { get; set; }
    }

    public class SovereignDeploymentValidation
    {
        public string ValidationId { get; set; } = string.Empty;
        public string DeploymentId { get; set; } = string.Empty;
        public DateTime Timestamp { get; set; }
        public string Version { get; set; } = string.Empty;
        public bool AllChecksPassed { get; set; }
        public int TotalChecks { get; set; }
        public int PassedChecks { get; set; }
        public Dictionary<string, SovereignDeploymentCheck> Checks { get; set; } = new();
        public string GenesisAnchorHash { get; set; } = string.Empty;
    }

    public class SovereignDeploymentCheck
    {
        public string CheckName { get; set; } = string.Empty;
        public bool Passed { get; set; }
        public string Details { get; set; } = string.Empty;
    }

    public class SovereignIntegrityReport
    {
        public string ReportId { get; set; } = string.Empty;
        public DateTime Timestamp { get; set; }
        public string Version { get; set; } = string.Empty;
        public bool OverallIntegrity { get; set; }
        public bool HealthCheckPassed { get; set; }
        public bool NoSentinelTriggersFired { get; set; }
        public SovereignHealthCheck HealthCheckResult { get; set; } = new();
        public SovereignSentinelTriggerResult SentinelTriggerResult { get; set; } = new();
        public Dictionary<string, SovereignModuleHealth> ModuleHealthMap { get; set; } = new();
        public int TotalModulesMonitored { get; set; }
        public int HealthyModulesCount { get; set; }
        public string GenesisAnchorHash { get; set; } = string.Empty;
    }

    public class SovereignSentinelTriggerResult
    {
        public string EvaluationId { get; set; } = string.Empty;
        public DateTime Timestamp { get; set; }
        public bool AnyTriggered { get; set; }
        public int TotalConditionsEvaluated { get; set; }
        public int TriggeredCount { get; set; }
        public Dictionary<string, SovereignSentinelTriggerCheck> TriggerChecks { get; set; } = new();
    }

    public class SovereignSentinelTriggerCheck
    {
        public string Condition { get; set; } = string.Empty;
        public bool Triggered { get; set; }
        public string Severity { get; set; } = string.Empty;
        public string Details { get; set; } = string.Empty;
    }
}
