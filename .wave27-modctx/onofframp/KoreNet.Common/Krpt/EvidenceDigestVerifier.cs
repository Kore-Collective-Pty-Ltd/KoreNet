using System.Security.Cryptography;

namespace KoreNet.Common.Krpt;

public enum EvidenceDigestStatus
{
    Rejected = 0,
    Matched,
    Mismatch,
}

public enum EvidenceDigestRejection
{
    None = 0,
    InvalidDeclaredDigest,
    InvalidPayloadBase64,
    PayloadTooLarge,
}

public sealed class EvidenceDigestResult
{
    internal EvidenceDigestResult(
        EvidenceDigestStatus status, EvidenceDigestRejection rejection, string? computedDigest)
    {
        Status = status;
        Rejection = rejection;
        ComputedDigest = computedDigest;
    }

    public EvidenceDigestStatus Status { get; }
    public EvidenceDigestRejection Rejection { get; }
    public string? ComputedDigest { get; }
    public string Scope => "exact-caller-supplied-bytes-only";
    public bool SourceAuthenticated => false;
    public bool TrustedProvenanceVerified => false;
}

public static class EvidenceDigestVerifier
{
    public const int MaxPayloadBytes = 1024 * 1024;
    public const int MaxPayloadBase64Characters = 4 * ((MaxPayloadBytes + 2) / 3);

    public static EvidenceDigestResult VerifyBase64(string? payloadBase64, string? declaredDigest)
    {
        if (declaredDigest is null || declaredDigest.Length != 64)
            return Reject(EvidenceDigestRejection.InvalidDeclaredDigest);

        foreach (var character in declaredDigest)
        {
            if (character is not (>= '0' and <= '9') and not (>= 'a' and <= 'f'))
                return Reject(EvidenceDigestRejection.InvalidDeclaredDigest);
        }

        if (payloadBase64 is null)
            return Reject(EvidenceDigestRejection.InvalidPayloadBase64);
        if (payloadBase64.Length > MaxPayloadBase64Characters)
            return Reject(EvidenceDigestRejection.PayloadTooLarge);
        if (payloadBase64.Length % 4 != 0)
            return Reject(EvidenceDigestRejection.InvalidPayloadBase64);

        var decodedLength = payloadBase64.Length / 4 * 3;
        if (payloadBase64.EndsWith("==", StringComparison.Ordinal))
            decodedLength -= 2;
        else if (payloadBase64.EndsWith("=", StringComparison.Ordinal))
            decodedLength--;

        if (decodedLength > MaxPayloadBytes)
            return Reject(EvidenceDigestRejection.PayloadTooLarge);

        var payload = new byte[decodedLength];
        if (!Convert.TryFromBase64String(payloadBase64, payload, out var written) ||
            written != decodedLength ||
            !string.Equals(Convert.ToBase64String(payload), payloadBase64, StringComparison.Ordinal))
            return Reject(EvidenceDigestRejection.InvalidPayloadBase64);

        var computedHash = SHA256.HashData(payload);
        var declaredHash = Convert.FromHexString(declaredDigest);
        var matches = CryptographicOperations.FixedTimeEquals(computedHash, declaredHash);
        return new EvidenceDigestResult(
            matches ? EvidenceDigestStatus.Matched : EvidenceDigestStatus.Mismatch,
            EvidenceDigestRejection.None,
            Convert.ToHexString(computedHash).ToLowerInvariant());
    }

    private static EvidenceDigestResult Reject(EvidenceDigestRejection reason) =>
        new(EvidenceDigestStatus.Rejected, reason, null);
}