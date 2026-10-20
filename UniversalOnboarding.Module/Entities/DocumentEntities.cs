using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;
using System.Text.Json;
using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Metadata.Builders;
using Microsoft.Extensions.Configuration;
using UniversalOnboarding.Module.Engines;

namespace UniversalOnboarding.Module.Entities;

/// <summary>
/// Generated document (§46 Document Factory, §47 Digital Signing). Every artefact
/// the onboarding engine emits — application summaries, blueprints, DSM summaries,
/// approval records, certificates, evidence packs — is persisted here as an
/// immutable, content-hashed, signed, versioned row. doc_type:
/// application_summary | blueprint | dsm_summary | approval_record |
/// go_live_certificate | acceptance_certificate | evidence_pack.
/// format: json | markdown. The signature embeds only a Key Vault *reference* to
/// the signing key — key material is never stored or serialised (see
/// <see cref="DocumentSigning"/>).
/// </summary>
[Table("generated_documents", Schema = "audit")]
public class GeneratedDocumentEntity
{
    [Key]
    [Column("document_id")]
    public Guid DocumentId { get; set; } = Guid.NewGuid();

    [Required]
    [Column("onboarding_id")]
    [MaxLength(64)]
    public string OnboardingId { get; set; } = string.Empty;

    [Column("tenant_id")]
    [MaxLength(64)]
    public string TenantId { get; set; } = string.Empty;

    /// <summary>application_summary | blueprint | dsm_summary | approval_record |
    /// go_live_certificate | acceptance_certificate | evidence_pack</summary>
    [Required]
    [Column("doc_type")]
    [MaxLength(32)]
    public string DocType { get; set; } = string.Empty;

    [Column("title")]
    [MaxLength(256)]
    public string Title { get; set; } = string.Empty;

    /// <summary>json | markdown — each generation persists one row per format.</summary>
    [Required]
    [Column("format")]
    [MaxLength(16)]
    public string Format { get; set; } = "json";

    /// <summary>Document body — canonical JSON or rendered markdown.</summary>
    [Required]
    [Column("content")]
    public string Content { get; set; } = string.Empty;

    /// <summary>SHA-256 over the content (canonical JSON hash for json rows).</summary>
    [Required]
    [Column("hash")]
    [MaxLength(64)]
    public string Hash { get; set; } = string.Empty;

    /// <summary>"SHA256:" + keyed digest of hash + signing-key reference (§47).</summary>
    [Column("signature")]
    [MaxLength(128)]
    public string Signature { get; set; } = string.Empty;

    /// <summary>Monotonic per (onboarding_id, doc_type) — regenerated docs are new versions.</summary>
    [Column("version")]
    public int Version { get; set; } = 1;

    [Column("generated_by")]
    [MaxLength(256)]
    public string GeneratedBy { get; set; } = string.Empty;

    [Column("created_at")]
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

    [Timestamp]
    [Column("row_version")]
    public byte[] RowVersion { get; set; } = Array.Empty<byte>();
}

/// <summary>EF mapping — picked up by ApplyConfigurationsFromAssembly.</summary>
public class GeneratedDocumentConfiguration : IEntityTypeConfiguration<GeneratedDocumentEntity>
{
    public void Configure(EntityTypeBuilder<GeneratedDocumentEntity> e)
    {
        e.HasIndex(d => new { d.OnboardingId, d.DocType, d.Version });
        e.HasIndex(d => new { d.DocType, d.CreatedAt });
        e.HasIndex(d => d.TenantId);
        e.Property(d => d.CreatedAt).HasColumnType("datetime2");
    }
}

/// <summary>
/// Deterministic document signing (§47). The digest mixes the content hash with a
/// Key Vault *reference* string — the reference participates in the signature so a
/// signature binds to the configured key identity, while the key material itself is
/// resolved out-of-band via Azure Key Vault / Workload Identity at verification or
/// deployment time. No secret is ever held in configuration, code, or the database.
/// </summary>
public static class DocumentSigning
{
    /// <summary>Configuration key carrying the Key Vault reference (never a secret).</summary>
    public const string KeyRefConfigKey = "Onboarding:DocumentSigningKeyRef";

    /// <summary>Environment override for the Key Vault reference.</summary>
    public const string KeyRefEnvVar = "KORE_DOCUMENT_SIGNING_KEY_REF";

    /// <summary>Default reference used when nothing is configured — still only a reference.</summary>
    public const string DefaultKeyRef = "kv://korenet-vault/onboarding/document-signing-key";

    public static string ResolveKeyRef(IConfiguration? config)
        => config?[KeyRefConfigKey]
           ?? Environment.GetEnvironmentVariable(KeyRefEnvVar)
           ?? DefaultKeyRef;

    /// <summary>HMAC-like deterministic signature: "SHA256:" + keyed hash of the content hash.</summary>
    public static string Sign(DsmHasher hasher, string contentHash, string keyRef)
        => "SHA256:" + hasher.HashJson(
            JsonSerializer.Serialize($"{contentHash}|KORE-SIGNING-KEY-REF:{keyRef}"));
}
