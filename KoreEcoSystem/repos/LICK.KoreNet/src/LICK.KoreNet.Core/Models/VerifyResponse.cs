namespace LICK.KoreNet.Core.Models;

public sealed record VerifyResponse
{
    public required bool IsValid { get; init; }
    public required string Status { get; init; }
    public string? ReasonCode { get; init; }
    public required string CanonicalHash { get; init; }
}
