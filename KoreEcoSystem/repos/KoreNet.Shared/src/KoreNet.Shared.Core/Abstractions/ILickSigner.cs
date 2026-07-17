namespace KoreNet.Shared.Core.Abstractions;

public interface ILickSigner
{
    Task<LickSignatureResult> SignAsync(byte[] canonicalHash, CancellationToken cancellationToken = default);
    Task<LickVerificationResult> VerifyAsync(byte[] canonicalHash, string signature, string keyId, CancellationToken cancellationToken = default);
}

public sealed record LickSignatureResult
{
    public required string Signature { get; init; }
    public required string KeyId { get; init; }
    public required DateTimeOffset Timestamp { get; init; }
    public required string Algorithm { get; init; }
}

public sealed record LickVerificationResult
{
    public required bool IsValid { get; init; }
    public required string Status { get; init; }
    public string? ReasonCode { get; init; }
}
