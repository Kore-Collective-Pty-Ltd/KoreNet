using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;
using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Metadata.Builders;

namespace UniversalOnboarding.Module.Entities;

/// <summary>
/// Credential Factory request (§48) — one durable record per credential the
/// platform issues for an onboarding: KoreID, managed / workload identities,
/// service principals, and client / mTLS / signing / encryption certificates.
///
/// NEVER-STORE-SECRETS INVARIANT: no column on this row may carry secret
/// material. The only artefact produced at issuance is <see cref="KeyVaultRef"/> —
/// an environment-scoped kv:// reference resolved by Key Vault / Workload
/// Identity at materialisation time. The invariant is also enforced at the
/// database boundary (CK_credreq_ref_shape).
/// </summary>
[Table("credential_requests", Schema = "onboarding")]
public class CredentialRequestEntity
{
    [Key]
    [Column("request_id")]
    public Guid RequestId { get; set; } = Guid.NewGuid();

    /// <summary>Owning onboarding application (OB-…).</summary>
    [Required]
    [Column("onboarding_id")]
    [MaxLength(64)]
    public string OnboardingId { get; set; } = string.Empty;

    /// <summary>
    /// kore_id | managed_identity | workload_identity | service_principal |
    /// client_cert | mtls_cert | signing_cert | encryption_cert (§48).
    /// </summary>
    [Required]
    [Column("cred_type")]
    [MaxLength(32)]
    public string CredType { get; set; } = string.Empty;

    /// <summary>What the credential binds to — module key, api/connector name, entity name, database resource.</summary>
    [Required]
    [Column("subject")]
    [MaxLength(256)]
    public string Subject { get; set; } = string.Empty;

    /// <summary>Why the credential is needed — doubles as the justification for approval-gated types.</summary>
    [Column("purpose")]
    [MaxLength(1024)]
    public string Purpose { get; set; } = string.Empty;

    /// <summary>Deployment environment (production | staging | test …) — scopes the Key Vault namespace.</summary>
    [Required]
    [Column("environment")]
    [MaxLength(32)]
    public string Environment { get; set; } = "production";

    /// <summary>
    /// kv://korenet-{env}/credentials/{onboardingId}/{credType}/{version-guid}.
    /// Populated ONLY on issuance — a reference, never material. Empty while
    /// the request is pending approval.
    /// </summary>
    [Column("keyvault_ref")]
    [MaxLength(512)]
    public string KeyVaultRef { get; set; } = string.Empty;

    /// <summary>REQUESTED | ISSUED | ROTATING | REVOKED | EXPIRED.</summary>
    [Required]
    [Column("state")]
    [MaxLength(16)]
    public string State { get; set; } = "REQUESTED";

    [Column("issued_at")]
    public DateTime? IssuedAt { get; set; }

    [Column("expires_at")]
    public DateTime? ExpiresAt { get; set; }

    /// <summary>When rotation becomes due — swept by ExpirySweepAsync.</summary>
    [Column("rotation_due")]
    public DateTime? RotationDue { get; set; }

    [Column("requested_by")]
    [MaxLength(256)]
    public string RequestedBy { get; set; } = string.Empty;

    /// <summary>Approver identity — required for gated types before issuance.</summary>
    [Column("approved_by")]
    [MaxLength(256)]
    public string? ApprovedBy { get; set; }

    [Column("revoked_at")]
    public DateTime? RevokedAt { get; set; }

    [Column("revoke_reason")]
    [MaxLength(1024)]
    public string RevokeReason { get; set; } = string.Empty;

    /// <summary>Audit correlation id — carries the onboarding correlation chain.</summary>
    [Column("correlation_id")]
    [MaxLength(64)]
    public string CorrelationId { get; set; } = string.Empty;

    [Column("created_at")]
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

    [Column("updated_at")]
    public DateTime UpdatedAt { get; set; } = DateTime.UtcNow;

    [Timestamp]
    [Column("row_version")]
    public byte[] RowVersion { get; set; } = Array.Empty<byte>();
}

/// <summary>EF mapping for onboarding.credential_requests (picked up by ApplyConfigurationsFromAssembly).</summary>
public class CredentialRequestEntityConfiguration : IEntityTypeConfiguration<CredentialRequestEntity>
{
    public void Configure(EntityTypeBuilder<CredentialRequestEntity> e)
    {
        e.HasIndex(r => new { r.OnboardingId, r.State });
        e.HasIndex(r => new { r.OnboardingId, r.CredType, r.Subject });
        e.HasIndex(r => r.ExpiresAt);
        e.HasIndex(r => r.RotationDue);
        e.Property(r => r.IssuedAt).HasColumnType("datetime2");
        e.Property(r => r.ExpiresAt).HasColumnType("datetime2");
        e.Property(r => r.RotationDue).HasColumnType("datetime2");
        e.Property(r => r.RevokedAt).HasColumnType("datetime2");
        e.Property(r => r.CreatedAt).HasColumnType("datetime2");
        e.Property(r => r.UpdatedAt).HasColumnType("datetime2");
        e.ToTable(t =>
        {
            t.HasCheckConstraint("CK_credreq_type", "cred_type IN (" +
                "'kore_id','managed_identity','workload_identity','service_principal'," +
                "'client_cert','mtls_cert','signing_cert','encryption_cert')");
            t.HasCheckConstraint("CK_credreq_state",
                "state IN ('REQUESTED','ISSUED','ROTATING','REVOKED','EXPIRED')");
            // Fail closed at the boundary: only kv:// references may be stored.
            t.HasCheckConstraint("CK_credreq_ref_shape",
                "keyvault_ref = '' OR keyvault_ref LIKE 'kv://%'");
        });
    }
}
