using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;
using Microsoft.EntityFrameworkCore;

namespace UniversalOnboarding.Module.Entities;

/// <summary>
/// User onboarding profile (§21) — one record per USER-kind onboarding
/// application. Covers every onboardable person type: employee | administrator |
/// officer | director | contractor | authorised_representative | customer.
/// Carries the KoreID integration seam (kore_id_ref), role/group assignment,
/// signing and approval authority, transaction limits, segregation-of-duties
/// evaluation results, privileged-access state, MFA/passkey posture and the
/// Kore Academy training auto-assignment flag.
/// </summary>
[Table("user_profiles", Schema = "onboarding")]
public class UserProfileEntity
{
    [Key]
    [Column("profile_id")]
    public Guid ProfileId { get; set; } = Guid.NewGuid();

    /// <summary>Owning onboarding application (OB-…). One profile per application.</summary>
    [Required]
    [Column("onboarding_id")]
    [MaxLength(64)]
    public string OnboardingId { get; set; } = string.Empty;

    /// <summary>employee | administrator | officer | director | contractor | authorised_representative | customer</summary>
    [Required]
    [Column("user_type")]
    [MaxLength(32)]
    public string UserType { get; set; } = string.Empty;

    [Required]
    [Column("display_name")]
    [MaxLength(256)]
    public string DisplayName { get; set; } = string.Empty;

    /// <summary>User principal name — unique sign-in identifier.</summary>
    [Required]
    [Column("upn")]
    [MaxLength(256)]
    public string Upn { get; set; } = string.Empty;

    /// <summary>KoreID integration seam — external identity reference (payload.koreIdRef).</summary>
    [Column("kore_id_ref")]
    [MaxLength(64)]
    public string KoreIdRef { get; set; } = string.Empty;

    /// <summary>Assigned roles (e.g. initiator, approver, payer, reconciler, admin, auditor).</summary>
    [Column("roles_json")]
    public string RolesJson { get; set; } = "[]";

    /// <summary>Assigned groups.</summary>
    [Column("groups_json")]
    public string GroupsJson { get; set; } = "[]";

    /// <summary>MFA enrolment is mandatory before activation (forced by UserAccessEngine).</summary>
    [Column("mfa_required")]
    public bool MfaRequired { get; set; }

    [Column("passkey_enrolled")]
    public bool PasskeyEnrolled { get; set; }

    /// <summary>May sign transactions on behalf of the entity.</summary>
    [Column("signing_authority")]
    public bool SigningAuthority { get; set; }

    /// <summary>May approve transactions/requests on behalf of the entity.</summary>
    [Column("approval_authority")]
    public bool ApprovalAuthority { get; set; }

    /// <summary>Per-transaction limit in minor currency units; 0 = no financial authority.</summary>
    [Column("transaction_limit_minor")]
    public long TransactionLimitMinor { get; set; }

    /// <summary>ISO 4217 currency for the transaction limit.</summary>
    [Column("currency")]
    [MaxLength(8)]
    public string Currency { get; set; } = "ZAR";

    /// <summary>Privileged (break-glass / admin-plane) access. MFA is mandatory — fail closed.</summary>
    [Column("privileged_access")]
    public bool PrivilegedAccess { get; set; }

    /// <summary>Segregation-of-duties conflicts from the last role evaluation.</summary>
    [Column("sod_conflicts_json")]
    public string SodConflictsJson { get; set; } = "[]";

    /// <summary>Kore Academy training auto-assignment flag (§21).</summary>
    [Column("training_assigned")]
    public bool TrainingAssigned { get; set; }

    [Column("created_at")]
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

    [Column("updated_at")]
    public DateTime UpdatedAt { get; set; } = DateTime.UtcNow;

    [Timestamp]
    [Column("row_version")]
    public byte[] RowVersion { get; set; } = Array.Empty<byte>();
}

/// <summary>EF mapping for onboarding.user_profiles (picked up by ApplyConfigurationsFromAssembly).</summary>
public class UserProfileEntityConfiguration : IEntityTypeConfiguration<UserProfileEntity>
{
    public void Configure(Microsoft.EntityFrameworkCore.Metadata.Builders.EntityTypeBuilder<UserProfileEntity> e)
    {
        e.HasIndex(p => p.OnboardingId).IsUnique();
        e.HasIndex(p => p.UserType);
        e.HasIndex(p => p.Upn);
        e.HasIndex(p => p.KoreIdRef);
        e.Property(p => p.CreatedAt).HasColumnType("datetime2");
        e.Property(p => p.UpdatedAt).HasColumnType("datetime2");
    }
}
