namespace LICK.KoreNet.Core.Models;

public sealed record SignResponse
{
    public required string Signature { get; init; }
    public required string KeyId { get; init; }
    public required DateTimeOffset Timestamp { get; init; }
    public required string Algorithm { get; init; }
    public required string CanonicalHash { get; init; }
}
