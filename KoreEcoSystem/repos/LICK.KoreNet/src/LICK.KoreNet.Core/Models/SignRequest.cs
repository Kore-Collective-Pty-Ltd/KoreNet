namespace LICK.KoreNet.Core.Models;

public sealed record SignRequest
{
    public required string Payload { get; init; }
    public string? KeyId { get; init; }
}
