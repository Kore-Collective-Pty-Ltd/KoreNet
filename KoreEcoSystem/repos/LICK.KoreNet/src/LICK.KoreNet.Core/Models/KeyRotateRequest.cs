namespace LICK.KoreNet.Core.Models;

public sealed record KeyRotateRequest
{
    public string? NewKeyId { get; init; }
    public string? Algorithm { get; init; }
}
