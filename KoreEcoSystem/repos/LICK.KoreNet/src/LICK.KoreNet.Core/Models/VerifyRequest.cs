namespace LICK.KoreNet.Core.Models;

public sealed record VerifyRequest
{
    public required string Payload { get; init; }
    public required string Signature { get; init; }
    public required string KeyId { get; init; }
}
