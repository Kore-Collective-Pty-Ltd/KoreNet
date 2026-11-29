using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;

namespace Fabric.Data.Entities;

/// <summary>
/// Registered canonical KoreID (spec §2) — durable replacement for the
/// process-local KoreIdFacetRegistry._koreIds dictionary.
/// </summary>
[Table("QgmKoreIds")]
public class QgmKoreIdEntity
{
    [Key][MaxLength(128)]
    public string KoreId { get; set; } = string.Empty;

    [Required][MaxLength(64)]
    public string SubjectType { get; set; } = string.Empty;

    public DateTimeOffset RegisteredAtUtc { get; set; }
}

/// <summary>
/// Scoped identifier facet bound to a canonical KoreID (spec §3). The
/// (FacetType, FacetValue) pair resolves to at most one live KoreID —
/// enforced by a partial unique index over non-revoked rows so a revoked
/// facet's value may be re-issued.
/// </summary>
[Table("QgmKoreIdFacets")]
public class QgmKoreIdFacetEntity
{
    [Key][MaxLength(128)]
    public string FacetId { get; set; } = string.Empty;

    [Required][MaxLength(128)]
    public string KoreId { get; set; } = string.Empty;

    /// <summary>KoreIdFacetType enum name (Bic, Lei, Iban, ...).</summary>
    [Required][MaxLength(48)]
    public string FacetType { get; set; } = string.Empty;

    [Required][MaxLength(512)]
    public string FacetValue { get; set; } = string.Empty;

    [Required][MaxLength(256)]
    public string Issuer { get; set; } = string.Empty;

    [MaxLength(256)]
    public string? Authority { get; set; }

    [MaxLength(64)]
    public string? Jurisdiction { get; set; }

    [MaxLength(512)]
    public string? Purpose { get; set; }

    public DateTimeOffset ValidFromUtc { get; set; }
    public DateTimeOffset? ValidUntilUtc { get; set; }

    /// <summary>FacetVisibility enum name.</summary>
    [MaxLength(32)]
    public string Visibility { get; set; } = "MandatedObservers";

    [MaxLength(64)]
    public string? Classification { get; set; }

    [MaxLength(128)]
    public string? AccessPolicy { get; set; }

    [MaxLength(128)]
    public string? DisclosurePolicy { get; set; }

    [MaxLength(128)]
    public string? TrustAnchorId { get; set; }

    [MaxLength(512)]
    public string? Signature { get; set; }

    public bool Revoked { get; set; }
    public DateTimeOffset? RevokedAtUtc { get; set; }
    public string? RevokedReason { get; set; }
}

/// <summary>
/// Scoped pseudonymous alias projection of a canonical KoreID (spec §29).
/// Deterministic per (CanonicalKoreId, Scope) — enforced unique.
/// </summary>
[Table("QgmKoreIdAliases")]
public class QgmKoreIdAliasEntity
{
    [Key][MaxLength(128)]
    public string AliasKoreId { get; set; } = string.Empty;

    [Required][MaxLength(128)]
    public string CanonicalKoreId { get; set; } = string.Empty;

    [Required][MaxLength(256)]
    public string Scope { get; set; } = string.Empty;

    public DateTimeOffset CreatedAtUtc { get; set; }
    public DateTimeOffset? ExpiresAtUtc { get; set; }
}
