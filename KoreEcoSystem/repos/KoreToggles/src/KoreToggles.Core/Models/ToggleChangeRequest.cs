namespace KoreToggles.Core.Models;

public sealed record ToggleChangeRequest
{
    public required string ToggleName { get; init; }
    public required string Scope { get; init; }
    public bool? Enabled { get; init; }
    public string? StringValue { get; init; }
    public decimal? NumericValue { get; init; }
    public required string RequestedBy { get; init; }
    public required string LickSignature { get; init; }
    public required string LickKeyId { get; init; }
    public string? Reason { get; init; }
}

public sealed record ToggleApproveRequest
{
    public required string ChangeId { get; init; }
    public required string ApprovedBy { get; init; }
    public required string LickSignature { get; init; }
    public required string LickKeyId { get; init; }
}

public sealed record ToggleChangeRecord
{
    public required string ChangeId { get; init; }
    public required string ToggleName { get; init; }
    public required string Scope { get; init; }
    public required string Status { get; init; }
    public required string RequestedBy { get; init; }
    public bool? RequestedEnabled { get; init; }
    public string? RequestedStringValue { get; init; }
    public decimal? RequestedNumericValue { get; init; }
    public DateTimeOffset RequestedAt { get; init; } = DateTimeOffset.UtcNow;
    public int ApprovalsRequired { get; init; } = 1;
    public int ApprovalsReceived { get; init; }
    public List<string> Approvers { get; init; } = new();
}

public sealed record ResolveRequest
{
    public required string ToggleName { get; init; }
    public string? InstitutionId { get; init; }
    public string? CorridorId { get; init; }
    public string? RailId { get; init; }
    public string? CoreId { get; init; }
    public string? CurrencyCode { get; init; }
}
