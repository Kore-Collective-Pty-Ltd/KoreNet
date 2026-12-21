using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;

namespace Fabric.Data.Entities;

/// <summary>
/// Constitutional article — durable replacement for ConstitutionalEngine._articles.
/// Sequence numbers come from the DB sequence "SovereignArticleSeq" so
/// article IDs remain unique across replicas.
/// </summary>
[Table("SovereignArticles")]
public class SovereignArticleEntity
{
    [Key][MaxLength(64)]
    public string ArticleId { get; set; } = string.Empty;

    [Required][MaxLength(64)]
    public string ArticleType { get; set; } = string.Empty;

    [Required][MaxLength(500)]
    public string Title { get; set; } = string.Empty;

    [Required]
    public string Content { get; set; } = string.Empty;

    public string Preamble { get; set; } = string.Empty;

    [MaxLength(32)]
    public string Status { get; set; } = "Draft";

    [MaxLength(16)]
    public string Version { get; set; } = "7.7.7";

    public int SequenceNumber { get; set; }

    [MaxLength(64)]
    public string ParentArticleId { get; set; } = string.Empty;

    /// <summary>JSON array of linked article ids.</summary>
    public string CrossLinksJson { get; set; } = "[]";

    [MaxLength(128)]
    public string GenesisAnchorHash { get; set; } = string.Empty;

    public DateTime RatifiedAtUtc { get; set; }
    public DateTime CreatedAtUtc { get; set; }
    public DateTime LastModifiedAtUtc { get; set; }

    [MaxLength(256)]
    public string RatifiedBy { get; set; } = string.Empty;

    public string MetadataJson { get; set; } = "{}";
}

/// <summary>
/// Amendment proposal with vote tallies — durable replacement for
/// AmendmentEngine._proposals.
/// </summary>
[Table("SovereignAmendments")]
public class SovereignAmendmentEntity
{
    [Key][MaxLength(64)]
    public string ProposalId { get; set; } = string.Empty;

    [Required][MaxLength(64)]
    public string TargetArticleId { get; set; } = string.Empty;

    [Required]
    public string ProposedChange { get; set; } = string.Empty;

    public string Rationale { get; set; } = string.Empty;

    [MaxLength(256)]
    public string ProposedBy { get; set; } = string.Empty;

    public DateTime ProposedAtUtc { get; set; }
    public int VotesFor { get; set; }
    public int VotesAgainst { get; set; }
    public int TotalEligibleVoters { get; set; }
    public double SupermajorityThreshold { get; set; } = 0.667;

    /// <summary>AmendmentVoteOutcome enum name.</summary>
    [MaxLength(16)]
    public string Outcome { get; set; } = "Pending";

    public DateTime? ResolvedAtUtc { get; set; }

    [MaxLength(128)]
    public string GenesisAnchorHash { get; set; } = string.Empty;

    public string MetadataJson { get; set; } = "{}";
}

/// <summary>
/// Individual vote record — one row per (ProposalId, VoterId). The unique
/// constraint replaces the in-memory HashSet dedup and is race-safe across
/// replicas.
/// </summary>
[Table("SovereignAmendmentVotes")]
public class SovereignAmendmentVoteEntity
{
    [Required][MaxLength(64)]
    public string ProposalId { get; set; } = string.Empty;

    [Required][MaxLength(256)]
    public string VoterId { get; set; } = string.Empty;

    public bool VoteFor { get; set; }
    public DateTime CastAtUtc { get; set; }
}

/// <summary>
/// Sovereign exemption — durable replacement for
/// SovereignExemptionEngine._exemptions.
/// </summary>
[Table("SovereignExemptions")]
public class SovereignExemptionEntity
{
    [Key][MaxLength(128)]
    public string ExemptionId { get; set; } = string.Empty;

    [Required][MaxLength(64)]
    public string Category { get; set; } = string.Empty;

    [Required][MaxLength(256)]
    public string EntityName { get; set; } = string.Empty;

    [MaxLength(256)]
    public string EntityIdentifier { get; set; } = string.Empty;

    [MaxLength(64)]
    public string Jurisdiction { get; set; } = string.Empty;

    public string ExemptionScope { get; set; } = string.Empty;
    public string LegalBasis { get; set; } = string.Empty;

    public bool IsActive { get; set; } = true;
    public DateTime GrantedAtUtc { get; set; }
    public DateTime? ExpiresAtUtc { get; set; }

    [MaxLength(256)]
    public string GrantedBy { get; set; } = string.Empty;

    [MaxLength(128)]
    public string GenesisAnchorHash { get; set; } = string.Empty;

    public string MetadataJson { get; set; } = "{}";
}

/// <summary>
/// Monetary guardrail registration — durable replacement for
/// MonetaryGuardrailEngine._guardrails.
/// </summary>
[Table("SovereignGuardrails")]
public class SovereignGuardrailEntity
{
    [Key][MaxLength(64)]
    public string GuardrailId { get; set; } = string.Empty;

    [Required][MaxLength(64)]
    public string GuardrailType { get; set; } = string.Empty;

    [Required]
    public string Description { get; set; } = string.Empty;

    public string EnforcementRule { get; set; } = string.Empty;
    public string ViolationConsequence { get; set; } = string.Empty;

    public bool IsEnforced { get; set; } = true;
    public DateTime EffectiveFromUtc { get; set; }

    [MaxLength(128)]
    public string GenesisAnchorHash { get; set; } = string.Empty;

    public string MetadataJson { get; set; } = "{}";
}

/// <summary>
/// Canon block record — append-only history of content blocked by the
/// monetary guardrail engine.
/// </summary>
[Table("SovereignCanonBlocks")]
public class SovereignCanonBlockEntity
{
    [Key][MaxLength(64)]
    public string BlockId { get; set; } = string.Empty;

    [Required][MaxLength(128)]
    public string ViolationType { get; set; } = string.Empty;

    [Required]
    public string BlockedContent { get; set; } = string.Empty;

    [MaxLength(256)]
    public string DetectedBy { get; set; } = string.Empty;

    public string BlockReason { get; set; } = string.Empty;

    [MaxLength(64)]
    public string ViolatedGuardrail { get; set; } = string.Empty;

    public DateTime BlockedAtUtc { get; set; }
    public bool IsResolved { get; set; }
    public string ResolutionNotes { get; set; } = string.Empty;

    [MaxLength(128)]
    public string GenesisAnchorHash { get; set; } = string.Empty;

    public string MetadataJson { get; set; } = "{}";
}

/// <summary>
/// Genesis audit result — append-only audit trail for the sovereign
/// audit engine (replaces _auditHistory).
/// </summary>
[Table("SovereignAuditResults")]
public class SovereignAuditResultEntity
{
    [Key][MaxLength(64)]
    public string AuditId { get; set; } = string.Empty;

    [MaxLength(64)]
    public string AuditType { get; set; } = string.Empty;

    [MaxLength(64)]
    public string OperationId { get; set; } = string.Empty;

    [MaxLength(256)]
    public string Initiator { get; set; } = string.Empty;

    [MaxLength(16)]
    public string Version { get; set; } = string.Empty;

    public DateTime StartTimeUtc { get; set; }
    public DateTime EndTimeUtc { get; set; }
    public bool OverallPass { get; set; }
    public bool AllDomainsPass { get; set; }
    public bool AllLickVariantsPass { get; set; }
    public bool AllCompliancePass { get; set; }
    public int TotalDomainsAudited { get; set; }
    public int TotalLickVariantsVerified { get; set; }
    public int TotalComplianceChecks { get; set; }

    /// <summary>Serialised DomainResults + Errors payload.</summary>
    public string ResultsJson { get; set; } = "{}";

    [MaxLength(128)]
    public string GenesisAnchorHash { get; set; } = string.Empty;

    [MaxLength(256)]
    public string QuantumSignature { get; set; } = string.Empty;
}
