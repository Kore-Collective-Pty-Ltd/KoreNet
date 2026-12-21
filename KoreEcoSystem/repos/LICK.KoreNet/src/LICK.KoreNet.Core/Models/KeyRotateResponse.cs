namespace LICK.KoreNet.Core.Models;

public sealed record KeyRotateResponse
{
    public required string NewKeyId { get; init; }
    public required string Algorithm { get; init; }
    public required DateTimeOffset RotatedAt { get; init; }
    public required string PreviousKeyId { get; init; }
}
