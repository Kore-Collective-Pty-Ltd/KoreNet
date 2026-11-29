using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;

namespace Fabric.Data.Entities;

/// <summary>
/// Territorial acquisition pathway — durable replacement for
/// TerritorialEngine._pathways.
/// </summary>
[Table("TerritorialPathways")]
public class TerritorialPathwayEntity
{
    [Key][MaxLength(64)]
    public string PathwayId { get; set; } = string.Empty;

    [Required][MaxLength(64)]
    public string PathwayType { get; set; } = string.Empty;

    [Required][MaxLength(500)]
    public string Name { get; set; } = string.Empty;

    public string Description { get; set; } = string.Empty;

    [MaxLength(64)]
    public string TargetJurisdiction { get; set; } = string.Empty;

    public string LegalFramework { get; set; } = string.Empty;

    public string PrerequisitesJson { get; set; } = "[]";
    public string RegulatoryRequirementsJson { get; set; } = "[]";

    [MaxLength(256)]
    public string EstimatedTimeline { get; set; } = string.Empty;

    public string RiskAssessment { get; set; } = string.Empty;

    public bool RequiresHostConsent { get; set; } = true;
    public bool IsUnilateral { get; set; }
    public DateTime CreatedAtUtc { get; set; }

    [MaxLength(128)]
    public string GenesisAnchorHash { get; set; } = string.Empty;

    public string MetadataJson { get; set; } = "{}";
}

/// <summary>
/// Conflict-of-law rule — durable replacement for
/// TerritorialEngine._conflictRules.
/// </summary>
[Table("TerritorialConflictRules")]
public class TerritorialConflictRuleEntity
{
    [Key][MaxLength(128)]
    public string RuleId { get; set; } = string.Empty;

    [Required][MaxLength(64)]
    public string PrimaryJurisdiction { get; set; } = string.Empty;

    [Required][MaxLength(64)]
    public string SecondaryJurisdiction { get; set; } = string.Empty;

    [Required][MaxLength(64)]
    public string ResolutionMethod { get; set; } = string.Empty;

    public string Description { get; set; } = string.Empty;
    public int PriorityOrder { get; set; }
    public bool HostLawPrevails { get; set; } = true;

    [MaxLength(128)]
    public string ApplicableTreatyId { get; set; } = string.Empty;

    public string EscalationPath { get; set; } = string.Empty;
    public DateTime EffectiveFromUtc { get; set; }

    [MaxLength(128)]
    public string GenesisAnchorHash { get; set; } = string.Empty;

    public string MetadataJson { get; set; } = "{}";
}

/// <summary>
/// Treaty template — durable replacement for TreatyTemplateEngine._templates.
/// Articles are serialised as JSON (templates are read whole).
/// </summary>
[Table("TerritorialTreatyTemplates")]
public class TerritorialTreatyTemplateEntity
{
    [Key][MaxLength(64)]
    public string TemplateId { get; set; } = string.Empty;

    [Required][MaxLength(64)]
    public string TreatyType { get; set; } = string.Empty;

    [Required][MaxLength(500)]
    public string Title { get; set; } = string.Empty;

    public string Preamble { get; set; } = string.Empty;
    public string ArticlesJson { get; set; } = "[]";

    [MaxLength(256)]
    public string CounterpartyPlaceholder { get; set; } = string.Empty;

    public string GoverningLaw { get; set; } = string.Empty;
    public string DisputeResolution { get; set; } = string.Empty;
    public string TerminationClause { get; set; } = string.Empty;
    public int DurationYears { get; set; }
    public DateTime CreatedAtUtc { get; set; }

    [MaxLength(16)]
    public string Version { get; set; } = "7.7.7";

    [MaxLength(128)]
    public string GenesisAnchorHash { get; set; } = string.Empty;

    public string MetadataJson { get; set; } = "{}";
}

/// <summary>
/// Recognition escalation plan — the current 20-year framework plan.
/// </summary>
[Table("TerritorialRecognitionPlans")]
public class TerritorialRecognitionPlanEntity
{
    [Key][MaxLength(64)]
    public string PlanId { get; set; } = string.Empty;

    [Required][MaxLength(500)]
    public string PlanName { get; set; } = string.Empty;

    public int TotalDurationYears { get; set; } = 20;
    public DateTime BaselineDateUtc { get; set; }

    public string GoverningPrinciplesJson { get; set; } = "[]";

    [MaxLength(128)]
    public string GenesisAnchorHash { get; set; } = string.Empty;

    public DateTime CreatedAtUtc { get; set; }
    public string MetadataJson { get; set; } = "{}";
}

/// <summary>
/// Recognition milestone — child row of a plan; individually updatable so
/// milestone progress is durable (replaces in-plan List mutation).
/// </summary>
[Table("TerritorialRecognitionMilestones")]
public class TerritorialRecognitionMilestoneEntity
{
    [Key][MaxLength(64)]
    public string MilestoneId { get; set; } = string.Empty;

    [Required][MaxLength(64)]
    public string PlanId { get; set; } = string.Empty;

    [Required][MaxLength(64)]
    public string Phase { get; set; } = string.Empty;

    [Required][MaxLength(500)]
    public string Title { get; set; } = string.Empty;

    public string Description { get; set; } = string.Empty;
    public string ObjectivesJson { get; set; } = "[]";
    public string DeliverablesJson { get; set; } = "[]";
    public int TargetYearOffset { get; set; }
    public int DurationMonths { get; set; }

    /// <summary>RecognitionStatus enum name.</summary>
    [MaxLength(32)]
    public string Status { get; set; } = "NotInitiated";

    public double CompletionPercentage { get; set; }
    public DateTime? TargetDateUtc { get; set; }
    public DateTime? CompletedDateUtc { get; set; }

    [MaxLength(128)]
    public string GenesisAnchorHash { get; set; } = string.Empty;

    public string MetadataJson { get; set; } = "{}";
}
