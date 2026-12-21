using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;
using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Metadata.Builders;

namespace UniversalOnboarding.Module.Entities;

[Table("banker_credentials", Schema = "onboarding")]
public sealed class UniversalBankerCredential
{
    [Key] public Guid Id { get; set; } = Guid.NewGuid();
    [MaxLength(64)] public string TenantId { get; set; } = string.Empty;
    [MaxLength(128)] public string KoreId { get; set; } = string.Empty;
    [MaxLength(16)] public string Designation { get; set; } = string.Empty;
    [MaxLength(16)] public string Status { get; set; } = "Pending";
    [MaxLength(512)] public string AssessmentEvidenceRef { get; set; } = string.Empty;
    public DateTime ValidFrom { get; set; }
    public DateTime ExpiresAt { get; set; }
    [Timestamp] public byte[] RowVersion { get; set; } = [];
}

[Table("banker_licences", Schema = "onboarding")]
public sealed class UniversalBankerLicence
{
    [Key] public Guid Id { get; set; } = Guid.NewGuid();
    [MaxLength(64)] public string TenantId { get; set; } = string.Empty;
    [MaxLength(128)] public string KoreId { get; set; } = string.Empty;
    [MaxLength(16)] public string Status { get; set; } = "Eligible";
    [MaxLength(512)] public string RevalidationEvidenceRef { get; set; } = string.Empty;
    public DateTime ValidFrom { get; set; }
    public DateTime ExpiresAt { get; set; }
    [Timestamp] public byte[] RowVersion { get; set; } = [];
}

[Table("banker_competencies", Schema = "onboarding")]
public sealed class UniversalBankerCompetency
{
    [Key] public Guid Id { get; set; } = Guid.NewGuid();
    public Guid CredentialId { get; set; }
    [MaxLength(128)] public string Endorsement { get; set; } = string.Empty;
    public int Proficiency { get; set; }
    public DateTime ValidatedAt { get; set; }
    public DateTime ExpiresAt { get; set; }
    [MaxLength(512)] public string EvidenceRef { get; set; } = string.Empty;
    [Timestamp] public byte[] RowVersion { get; set; } = [];
}

[Table("banker_missions", Schema = "onboarding")]
public sealed class UniversalBankerMission
{
    [Key] public Guid Id { get; set; } = Guid.NewGuid();
    [MaxLength(64)] public string TenantId { get; set; } = string.Empty;
    [MaxLength(128)] public string IncidentRef { get; set; } = string.Empty;
    [MaxLength(128)] public string CommanderKoreId { get; set; } = string.Empty;
    [MaxLength(32)] public string State { get; set; } = "Requested";
    [MaxLength(1024)] public string Objective { get; set; } = string.Empty;
    [MaxLength(512)] public string ApprovalEvidenceRef { get; set; } = string.Empty;
    public DateTime StartsAt { get; set; }
    public DateTime ExpiresAt { get; set; }
    [Timestamp] public byte[] RowVersion { get; set; } = [];
}

[Table("banker_mandates", Schema = "onboarding")]
public sealed class UniversalBankerMandate
{
    [Key] public Guid Id { get; set; } = Guid.NewGuid();
    [MaxLength(64)] public string TenantId { get; set; } = string.Empty;
    [MaxLength(128)] public string KoreId { get; set; } = string.Empty;
    [MaxLength(128)] public string InstitutionRef { get; set; } = string.Empty;
    [MaxLength(64)] public string Jurisdiction { get; set; } = string.Empty;
    [MaxLength(128)] public string Role { get; set; } = string.Empty;
    [MaxLength(1024)] public string Purpose { get; set; } = string.Empty;
    [MaxLength(16)] public string Status { get; set; } = "Requested";
    [MaxLength(512)] public string ApprovalEvidenceRef { get; set; } = string.Empty;
    public Guid? MissionId { get; set; }
    public DateTime StartsAt { get; set; }
    public DateTime ExpiresAt { get; set; }
    [Timestamp] public byte[] RowVersion { get; set; } = [];
}

[Table("banker_mandate_scopes", Schema = "onboarding")]
public sealed class UniversalBankerMandateScope
{
    [Key] public Guid Id { get; set; } = Guid.NewGuid();
    public Guid MandateId { get; set; }
    [MaxLength(128)] public string System { get; set; } = string.Empty;
    [MaxLength(128)] public string Action { get; set; } = string.Empty;
    [MaxLength(32)] public string Environment { get; set; } = string.Empty;
    [MaxLength(16)] public string AccessMode { get; set; } = "Read";
    [MaxLength(16)] public string Currency { get; set; } = string.Empty;
    public decimal FinancialLimit { get; set; }
    public bool Prohibited { get; set; }
    [Timestamp] public byte[] RowVersion { get; set; } = [];
}

[Table("banker_institution_acceptances", Schema = "onboarding")]
public sealed class UniversalBankerInstitutionAcceptance
{
    [Key] public Guid Id { get; set; } = Guid.NewGuid();
    [MaxLength(64)] public string TenantId { get; set; } = string.Empty;
    [MaxLength(128)] public string KoreId { get; set; } = string.Empty;
    [MaxLength(128)] public string InstitutionRef { get; set; } = string.Empty;
    [MaxLength(16)] public string Status { get; set; } = "Rejected";
    [MaxLength(512)] public string ApprovalEvidenceRef { get; set; } = string.Empty;
    public DateTime StartsAt { get; set; }
    public DateTime ExpiresAt { get; set; }
    [Timestamp] public byte[] RowVersion { get; set; } = [];
}

public sealed class UniversalBankerConfiguration :
    IEntityTypeConfiguration<UniversalBankerCredential>,
    IEntityTypeConfiguration<UniversalBankerLicence>,
    IEntityTypeConfiguration<UniversalBankerCompetency>,
    IEntityTypeConfiguration<UniversalBankerMission>,
    IEntityTypeConfiguration<UniversalBankerMandate>,
    IEntityTypeConfiguration<UniversalBankerMandateScope>,
    IEntityTypeConfiguration<UniversalBankerInstitutionAcceptance>
{
    public void Configure(EntityTypeBuilder<UniversalBankerCredential> entity)
    {
        UtcDates(entity);
        entity.HasIndex(record => new { record.TenantId, record.KoreId, record.Designation });
    }

    public void Configure(EntityTypeBuilder<UniversalBankerLicence> entity)
    {
        UtcDates(entity);
        entity.HasIndex(record => new { record.TenantId, record.KoreId }).IsUnique();
    }

    public void Configure(EntityTypeBuilder<UniversalBankerCompetency> entity)
    {
        UtcDates(entity);
        entity.HasIndex(record => new { record.CredentialId, record.Endorsement }).IsUnique();
        entity.HasOne<UniversalBankerCredential>().WithMany().HasForeignKey(record => record.CredentialId)
            .OnDelete(DeleteBehavior.Restrict);
    }

    public void Configure(EntityTypeBuilder<UniversalBankerMission> entity)
    {
        UtcDates(entity);
        entity.HasAlternateKey(record => new { record.Id, record.TenantId });
    }

    public void Configure(EntityTypeBuilder<UniversalBankerMandate> entity)
    {
        UtcDates(entity);
        entity.HasIndex(record => new { record.TenantId, record.KoreId, record.InstitutionRef });
        entity.HasOne<UniversalBankerMission>().WithMany()
            .HasForeignKey(record => new { record.MissionId, record.TenantId })
            .HasPrincipalKey(record => new { record.Id, record.TenantId }).OnDelete(DeleteBehavior.Restrict);
    }

    public void Configure(EntityTypeBuilder<UniversalBankerMandateScope> entity)
    {
        entity.Property(record => record.FinancialLimit).HasPrecision(28, 8);
        entity.HasIndex(record => new { record.MandateId, record.System, record.Action, record.Environment, record.AccessMode, record.Currency, record.Prohibited }).IsUnique();
        entity.HasOne<UniversalBankerMandate>().WithMany().HasForeignKey(record => record.MandateId)
            .OnDelete(DeleteBehavior.Restrict);
    }

    public void Configure(EntityTypeBuilder<UniversalBankerInstitutionAcceptance> entity)
    {
        UtcDates(entity);
        entity.HasIndex(record => new { record.TenantId, record.KoreId, record.InstitutionRef }).IsUnique();
    }

    private static void UtcDates<TEntity>(EntityTypeBuilder<TEntity> entity) where TEntity : class
    {
        foreach (var property in entity.Metadata.GetProperties().Where(property => property.ClrType == typeof(DateTime)))
            entity.Property<DateTime>(property.Name).HasColumnType("datetime2")
                .HasConversion(value => value, value => DateTime.SpecifyKind(value, DateTimeKind.Utc));
    }
}