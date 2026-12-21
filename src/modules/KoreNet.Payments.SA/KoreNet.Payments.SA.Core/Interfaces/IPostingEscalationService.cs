using KoreNet.Payments.SA.Core.Entities;

namespace KoreNet.Payments.SA.Core.Interfaces;

public interface IPostingEscalationService
{
    Task<EscalationResult> EvaluateAndEscalateAsync(
        Transaction transaction,
        CancellationToken ct = default);

    Task<DocumentGenerationResult> GenerateEscalationDocumentAsync(
        Transaction transaction,
        int escalationTier,
        CancellationToken ct = default);
}

public sealed record EscalationResult
{
    public required Guid TransactionId { get; init; }
    public required bool IsEscalated { get; init; }
    public required int Tier { get; init; }
    public required string Reason { get; init; }
    public string? AssignedTo { get; init; }
    public DateTime EvaluatedAt { get; init; } = DateTime.UtcNow;
    public TimeSpan? SlaRemaining { get; init; }
}

public sealed record DocumentGenerationResult
{
    public required Guid TransactionId { get; init; }
    public required string DocumentType { get; init; }
    public required byte[] Content { get; init; }
    public required string ContentType { get; init; }
    public required string FileName { get; init; }
    public DateTime GeneratedAt { get; init; } = DateTime.UtcNow;
    public string? Hash { get; init; }
}
