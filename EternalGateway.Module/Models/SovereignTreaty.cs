using System.ComponentModel.DataAnnotations;

namespace EternalGateway.Module.Models;

/// <summary>
/// A bilateral or multilateral sovereign treaty governing participation scope.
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
