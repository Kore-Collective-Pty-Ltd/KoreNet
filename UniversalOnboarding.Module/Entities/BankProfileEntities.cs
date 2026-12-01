using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;
using Microsoft.EntityFrameworkCore;

namespace UniversalOnboarding.Module.Entities;

/// <summary>
/// Bank onboarding profile (§18) — legal identity, licence, regulator,
/// jurisdictions, SWIFT/BIC, LEI, clearing identifiers, RTGS memberships,
/// branch network, correspondent/nostro/vostro topology, supported
/// currencies/products, and named treasury/ops/compliance/risk/technology
/// contacts. One profile per onboarding application.
/// </summary>
[Table("bank_profiles", Schema = "onboarding")]
public class BankProfileEntity
{
    [Key]
    [Column("profile_id")]
    public Guid ProfileId { get; set; } = Guid.NewGuid();

    /// <summary>Owning onboarding application (OB-…).</summary>
    [Required]
    [Column("onboarding_id")]
    [MaxLength(64)]
    public string OnboardingId { get; set; } = string.Empty;

    /// <summary>Registered legal name of the institution.</summary>
    [Column("legal_name")]
    [MaxLength(256)]
    public string LegalName { get; set; } = string.Empty;

    /// <summary>Banking licence / charter number issued by the regulator.</summary>
    [Required]
    [Column("licence_number")]
    [MaxLength(128)]
    public string LicenceNumber { get; set; } = string.Empty;

    /// <summary>Primary prudential regulator (e.g. SARB, ECB, PRA).</summary>
    [Required]
    [Column("regulator")]
    [MaxLength(256)]
    public string Regulator { get; set; } = string.Empty;

    /// <summary>SWIFT/BIC — ISO 9362, 8 or 11 characters.</summary>
    [Required]
    [Column("bic")]
    [MaxLength(11)]
    public string Bic { get; set; } = string.Empty;

    /// <summary>Legal Entity Identifier — ISO 17442, 20 alphanumeric.</summary>
    [Column("lei")]
    [MaxLength(20)]
    public string Lei { get; set; } = string.Empty;

    /// <summary>Licensed/operating jurisdictions (ISO country codes).</summary>
    [Column("jurisdictions_json")]
    public string JurisdictionsJson { get; set; } = "[]";

    /// <summary>National clearing identifiers (sort codes, ABA, routing, etc.).</summary>
    [Column("clearing_ids_json")]
    public string ClearingIdsJson { get; set; } = "[]";

    /// <summary>RTGS system memberships (e.g. SAMOS, TARGET2, Fedwire).</summary>
    [Column("rtgs_memberships_json")]
    public string RtgsMembershipsJson { get; set; } = "[]";

    /// <summary>Correspondent banking relationships.</summary>
    [Column("correspondents_json")]
    public string CorrespondentsJson { get; set; } = "[]";

    /// <summary>Nostro accounts held with correspondents.</summary>
    [Column("nostro_accounts_json")]
    public string NostroAccountsJson { get; set; } = "[]";

    /// <summary>Vostro accounts hosted for other institutions.</summary>
    [Column("vostro_accounts_json")]
    public string VostroAccountsJson { get; set; } = "[]";

    /// <summary>Branch network.</summary>
    [Column("branches_json")]
    public string BranchesJson { get; set; } = "[]";

    /// <summary>Supported settlement currencies (ISO 4217).</summary>
    [Column("currencies_json")]
    public string CurrenciesJson { get; set; } = "[]";

    /// <summary>Product catalogue (payments, trade, custody, fx, …).</summary>
    [Column("products_json")]
    public string ProductsJson { get; set; } = "[]";

    /// <summary>Named contacts: treasury | ops | compliance | risk | technology.</summary>
    [Column("contacts_json")]
    public string ContactsJson { get; set; } = "{}";

    [Column("created_at")]
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

    [Column("updated_at")]
    public DateTime UpdatedAt { get; set; } = DateTime.UtcNow;

    [Timestamp]
    [Column("row_version")]
    public byte[] RowVersion { get; set; } = Array.Empty<byte>();
}

/// <summary>
/// Integration provenance record (§59) — every integration records WHO owns
/// it, WHERE it is hosted, its endpoint and auth method, the environment it
/// serves, which party is authoritative, and how/when that was verified.
/// Authority is NEVER inferred from naming — it is attested here.
/// </summary>
[Table("integration_provenance", Schema = "registry")]
public class IntegrationProvenanceEntity
{
    [Key]
    [Column("provenance_id")]
    public Guid ProvenanceId { get; set; } = Guid.NewGuid();

    [Required]
    [Column("onboarding_id")]
    [MaxLength(64)]
    public string OnboardingId { get; set; } = string.Empty;

    /// <summary>Stable key identifying the integration within this onboarding.</summary>
    [Required]
    [Column("integration_key")]
    [MaxLength(128)]
    public string IntegrationKey { get; set; } = string.Empty;

    /// <summary>Party that owns/operates the integration.</summary>
    [Column("owner")]
    [MaxLength(256)]
    public string Owner { get; set; } = string.Empty;

    /// <summary>Where the integration is hosted (region/datacentre/cluster).</summary>
    [Column("hosting_location")]
    [MaxLength(256)]
    public string HostingLocation { get; set; } = string.Empty;

    /// <summary>Connection endpoint (URL/host).</summary>
    [Column("endpoint")]
    [MaxLength(512)]
    public string Endpoint { get; set; } = string.Empty;

    /// <summary>Auth method: mtls | oauth2 | api_key | hmac | ebics | sftp_key | none.</summary>
    [Column("auth_method")]
    [MaxLength(128)]
    public string AuthMethod { get; set; } = string.Empty;

    /// <summary>Environment the endpoint serves: production | test | sandbox | simulated.</summary>
    [Column("environment")]
    [MaxLength(32)]
    public string Environment { get; set; } = string.Empty;

    /// <summary>
    /// Provenance classification: BANK_HOSTED | KORENET_HOSTED |
    /// THIRD_PARTY_HOSTED | TEST | SIMULATED | PRODUCTION (§59).
    /// </summary>
    [Required]
    [Column("provenance")]
    [MaxLength(32)]
    public string Provenance { get; set; } = string.Empty;

    /// <summary>Party whose data/answer is authoritative for this integration.</summary>
    [Column("authoritative_party")]
    [MaxLength(256)]
    public string AuthoritativeParty { get; set; } = string.Empty;

    /// <summary>How the provenance claim was verified (evidence reference).</summary>
    [Column("verification_method")]
    [MaxLength(128)]
    public string VerificationMethod { get; set; } = string.Empty;

    /// <summary>When verification completed. Mandatory for PRODUCTION.</summary>
    [Column("verified_at")]
    public DateTime? VerifiedAt { get; set; }

    [Column("created_at")]
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

    [Column("updated_at")]
    public DateTime UpdatedAt { get; set; } = DateTime.UtcNow;

    [Timestamp]
    [Column("row_version")]
    public byte[] RowVersion { get; set; } = Array.Empty<byte>();
}

/// <summary>EF mapping for onboarding.bank_profiles (picked up by ApplyConfigurationsFromAssembly).</summary>
public class BankProfileEntityConfiguration : IEntityTypeConfiguration<BankProfileEntity>
{
    public void Configure(Microsoft.EntityFrameworkCore.Metadata.Builders.EntityTypeBuilder<BankProfileEntity> e)
    {
        e.HasIndex(p => p.OnboardingId).IsUnique();
        e.Property(p => p.CreatedAt).HasColumnType("datetime2");
        e.Property(p => p.UpdatedAt).HasColumnType("datetime2");
    }
}

/// <summary>EF mapping for registry.integration_provenance.</summary>
public class IntegrationProvenanceEntityConfiguration : IEntityTypeConfiguration<IntegrationProvenanceEntity>
{
    public void Configure(Microsoft.EntityFrameworkCore.Metadata.Builders.EntityTypeBuilder<IntegrationProvenanceEntity> e)
    {
        e.HasIndex(p => new { p.OnboardingId, p.IntegrationKey }).IsUnique();
        e.Property(p => p.VerifiedAt).HasColumnType("datetime2");
        e.Property(p => p.CreatedAt).HasColumnType("datetime2");
        e.Property(p => p.UpdatedAt).HasColumnType("datetime2");
        e.ToTable(t => t.HasCheckConstraint("CK_integration_provenance_value",
            "provenance IN ('BANK_HOSTED','KORENET_HOSTED','THIRD_PARTY_HOSTED','TEST','SIMULATED','PRODUCTION')"));
    }
}
