using System.ComponentModel.DataAnnotations;

namespace EternalGateway.Module.Models;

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
