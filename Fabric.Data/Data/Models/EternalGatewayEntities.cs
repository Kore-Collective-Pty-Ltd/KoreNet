using System.ComponentModel.DataAnnotations;

namespace Fabric.Data.Data.Models;

/// <summary>
/// A bilateral or multilateral sovereign treaty governing participation scope.
/// (Migrated from EternalGateway.Module's private store into the shared Fabric data layer.)
/// </summary>
public sealed class SovereignTreaty
{
    [Key]
    public Guid TreatyId { get; init; } = Guid.NewGuid();

    [Required, MaxLength(256)]
    public string TreatyName { get; init; } = default!;

    [Required, MaxLength(128)]
    public string ParticipantASovereignId { get; init; } = default!;

    [Required, MaxLength(16)]
    public string ParticipantAJurisdiction { get; init; } = default!;

    [Required, MaxLength(512)]
    public string ParticipantAConstitutionHash { get; init; } = default!;

    [Required, MaxLength(128)]
    public string ParticipantBSovereignId { get; init; } = default!;

    [Required, MaxLength(16)]
    public string ParticipantBJurisdiction { get; init; } = default!;

    [Required, MaxLength(512)]
    public string ParticipantBConstitutionHash { get; init; } = default!;

    /// <summary>Comma-separated permitted operation scopes: SETTLEMENT,IDENTITY,RESERVE_SYNC,MESSAGING</summary>
    [Required, MaxLength(512)]
    public string PermittedScopes { get; init; } = default!;

    [Required]
    public DateTimeOffset RatifiedAt { get; init; } = DateTimeOffset.UtcNow;

    public DateTimeOffset? ExpiresAt { get; init; }

    [Required]
    public int WithdrawalNoticeDays { get; init; } = 90;

    [Required, MaxLength(32)]
    public string Status { get; private set; } = "ACTIVE"; // ACTIVE | SUSPENDED | WITHDRAWN

    public DateTimeOffset? WithdrawalNoticedAt { get; private set; }

    [MaxLength(1024)]
    public string? WithdrawalReason { get; private set; }

    public IList<TreatySignature> Signatures { get; init; } = new List<TreatySignature>();

    public bool IsActive => Status == "ACTIVE" && (ExpiresAt is null || ExpiresAt > DateTimeOffset.UtcNow);

    public bool HasScope(string scope) =>
        PermittedScopes.Split(',', StringSplitOptions.RemoveEmptyEntries)
            .Contains(scope, StringComparer.OrdinalIgnoreCase);

    public void Suspend(string reason)
    {
        Status = "SUSPENDED";
        WithdrawalReason = reason;
    }

    public void Withdraw(string reason)
    {
        WithdrawalNoticedAt = DateTimeOffset.UtcNow;
        WithdrawalReason = reason;
        Status = "WITHDRAWN";
    }
}

/// <summary>A custodian signature recorded against a sovereign treaty.</summary>
public sealed class TreatySignature
{
    [Key]
    public Guid SignatureId { get; init; } = Guid.NewGuid();

    [Required]
    public Guid TreatyId { get; init; }

    [Required, MaxLength(128)]
    public string CustodianId { get; init; } = default!;

    [Required, MaxLength(32)]
    public string Algorithm { get; init; } = "RSA-PSS-4096";

    [Required, MaxLength(4096)]
    public string Signature { get; init; } = default!;

    [Required]
    public DateTimeOffset SignedAt { get; init; } = DateTimeOffset.UtcNow;
}

/// <summary>
/// A sovereign entity registered with Eternal Gateway — institution, nation, or Indigenous governance body.
/// </summary>
public sealed class SovereignParticipant
{
    [Key]
    public Guid ParticipantId { get; init; } = Guid.NewGuid();

    [Required, MaxLength(128)]
    public string SovereignId { get; init; } = default!; // stable, globally unique

    [Required, MaxLength(256)]
    public string LegalName { get; init; } = default!;

    [Required, MaxLength(16)]
    public string Jurisdiction { get; init; } = default!;

    [Required, MaxLength(64)]
    public string ParticipantType { get; init; } = default!; // NATION | INSTITUTION | INDIGENOUS | HYBRID

    /// <summary>URL of the participant's OIDC discovery document.</summary>
    [Required, MaxLength(512)]
    public string OidcDiscoveryUrl { get; init; } = default!;

    [Required, MaxLength(256)]
    public string OidcClientId { get; init; } = default!;

    [Required, MaxLength(512)]
    public string ConstitutionHash { get; init; } = default!;

    [Required]
    public DateTimeOffset RegisteredAt { get; init; } = DateTimeOffset.UtcNow;

    [Required, MaxLength(32)]
    public string Status { get; private set; } = "ACTIVE"; // ACTIVE | SUSPENDED | REVOKED

    public bool IsActive => Status == "ACTIVE";

    public void Suspend() => Status = "SUSPENDED";
    public void Revoke() => Status = "REVOKED";
    public void Reinstate() => Status = "ACTIVE";
}
