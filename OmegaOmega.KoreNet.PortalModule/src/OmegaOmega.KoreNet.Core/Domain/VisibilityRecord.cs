namespace OmegaOmega.KoreNet.Core.Domain;

public sealed class VisibilityRecord
{
    public Guid Id { get; init; } = Guid.NewGuid();
    public string BankName { get; init; } = string.Empty;
    public string RailName { get; init; } = string.Empty;
    public string Channel { get; init; } = string.Empty;
    public decimal Amount { get; init; }
    public string Currency { get; init; } = "USD";
    public VisibilityStatus Status { get; init; }
    public DateTimeOffset InitiatedAt { get; init; }
    public DateTimeOffset? PostedAt { get; init; }
    public DateTimeOffset? VisibleToCustomerAt { get; init; }
    public string? ExceptionSummary { get; init; }
}
