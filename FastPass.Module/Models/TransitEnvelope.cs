using System.ComponentModel.DataAnnotations;

namespace FastPass.Module.Models;

/// <summary>
/// Append-only audit record for each state transition in the settlement lifecycle.
/// </summary>
public sealed class TransitEnvelope
{
    [Key]
    public Guid EnvelopeId { get; init; } = Guid.NewGuid();

    [Required]
    public Guid InstructionId { get; init; }

    [Required, MaxLength(32)]
    public string FromState { get; init; } = default!;

    [Required, MaxLength(32)]
    public string ToState { get; init; } = default!;

    [Required, MaxLength(64)]
    public string TransitionEvent { get; init; } = default!;

    [Required]
    public DateTimeOffset TransitionedAt { get; init; } = DateTimeOffset.UtcNow;

    [MaxLength(256)]
    public string? RailUsed { get; init; }

    [MaxLength(512)]
    public string? ExternalRef { get; init; }

    [MaxLength(2048)]
    public string? Detail { get; init; }
}
