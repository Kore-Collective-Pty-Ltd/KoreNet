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

        public string Version { get; set; } = "7.7.7";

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

        public string Version { get; set; } = "7.7.7";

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
}
