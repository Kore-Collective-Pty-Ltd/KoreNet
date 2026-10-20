using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;
using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Metadata.Builders;

namespace UniversalOnboarding.Module.Entities;

/// <summary>
/// Approval chain definition (§33) — the reusable POLICY describing HOW a
/// subject is approved: an ordered stage list plus the evaluation mode
/// (serial | parallel | threshold | quorum | delegated) and, for delegated
/// chains, the authority-delegation windows. Decisions themselves stay on
/// onboarding.approvals (scoped to a chain via subject_ref = chain_key);
/// this table is the definition, not the ledger.
/// </summary>
[Table("approval_chains", Schema = "policy")]
public class ApprovalChainDefinitionEntity
{
    [Key]
    [Column("chain_id")]
    public Guid ChainId { get; set; } = Guid.NewGuid();

    /// <summary>Stable unique key: bank | sovereign | vendor | … (stored lowercase).</summary>
    [Required]
    [Column("chain_key")]
    [MaxLength(128)]
    public string ChainKey { get; set; } = string.Empty;

    /// <summary>Subject the chain governs: submission | blueprint | dsm | plan | activation | change | offboard.</summary>
    [Required]
    [Column("subject")]
    [MaxLength(32)]
    public string Subject { get; set; } = "submission";

    /// <summary>serial | parallel | threshold | quorum | delegated.</summary>
    [Required]
    [Column("mode")]
    [MaxLength(16)]
    public string Mode { get; set; } = "serial";

    /// <summary>[{stage,role,required,order}] — role is the authority expected to decide the stage.</summary>
    [Column("stages_json")]
    public string StagesJson { get; set; } = "[]";

    /// <summary>Approved-stage count required for mode=threshold; null → all required stages (fail closed).</summary>
    [Column("threshold_count")]
    public int? ThresholdCount { get; set; }

    /// <summary>Percentage (1–100) of required stages that must approve for mode=quorum (ceil applied).</summary>
    [Column("quorum_pct")]
    public int? QuorumPct { get; set; }

    /// <summary>[{fromRole,toRole,validFrom,validTo,maxAmount}] — delegated authority windows (mode=delegated).</summary>
    [Column("delegation_rules_json")]
    public string DelegationRulesJson { get; set; } = "[]";

    /// <summary>Onboarding kinds this chain applies to ([] = all kinds).</summary>
    [Column("applies_to_kinds_json")]
    public string AppliesToKindsJson { get; set; } = "[]";

    [Column("active")]
    public bool Active { get; set; } = true;

    [Column("created_at")]
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

    [Timestamp]
    [Column("row_version")]
    public byte[] RowVersion { get; set; } = Array.Empty<byte>();
}

/// <summary>EF mapping for policy.approval_chains (picked up by ApplyConfigurationsFromAssembly).</summary>
public class ApprovalChainDefinitionConfiguration : IEntityTypeConfiguration<ApprovalChainDefinitionEntity>
{
    public void Configure(EntityTypeBuilder<ApprovalChainDefinitionEntity> e)
    {
        e.HasIndex(c => c.ChainKey).IsUnique();
        e.HasIndex(c => new { c.Subject, c.Active });
        e.Property(c => c.CreatedAt).HasColumnType("datetime2");
        e.ToTable(t => t.HasCheckConstraint("CK_approval_chains_mode",
            "mode IN ('serial','parallel','threshold','quorum','delegated')"));
        e.ToTable(t => t.HasCheckConstraint("CK_approval_chains_quorum",
            "quorum_pct IS NULL OR (quorum_pct BETWEEN 1 AND 100)"));
    }
}
