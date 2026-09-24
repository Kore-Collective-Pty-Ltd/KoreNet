using System.ComponentModel.DataAnnotations;

namespace EternalDragon.Module.Models;

/// <summary>
/// Represents a single immutable civilizational chronicle entry.
/// Once written, entries may never be deleted or modified — only superseded.
/// </summary>
public sealed class ChronicleEntry
{
    [Key]
    public Guid EntryId { get; init; } = Guid.NewGuid();

    [Required]
    public Guid CorrelationId { get; init; }

    [Required, MaxLength(64)]
    public string EntryType { get; init; } = default!;

    [Required, MaxLength(128)]
    public string Source { get; init; } = default!;

    [Required]
    public string PayloadJson { get; init; } = default!;

    [Required, MaxLength(512)]
    public string HmacSha256Signature { get; init; } = default!;

    [Required, MaxLength(1024)]
    public string CustodianSignature { get; init; } = default!;

    [Required, MaxLength(64)]
    public string CustodianId { get; init; } = default!;

    [Required]
    public DateTimeOffset RecordedAt { get; init; } = DateTimeOffset.UtcNow;

    public Guid? SupersededBy { get; private set; }

    [MaxLength(512)]
    public string? SupersessionReason { get; private set; }

    public DateTimeOffset? SupersededAt { get; private set; }

    private bool _isActive;
    public bool IsActive { get => _isActive; private set => _isActive = value; }

    public void Supersede(Guid successorId, string reason)
    {
        if (SupersededBy is not null)
            throw new InvalidOperationException($"Chronicle entry {EntryId} is already superseded.");
        if (string.IsNullOrWhiteSpace(reason))
            throw new ArgumentException("Supersession reason is required.", nameof(reason));

        SupersededBy = successorId;
        SupersessionReason = reason;
        SupersededAt = DateTimeOffset.UtcNow;
    }
}
