using System.Security.Cryptography;
using System.Text;

namespace RTGSConnector.Module.Services;

public interface ILickSigner
{
    bool IsConfigured { get; }
    string Sign(string canonicalPayload);
    bool Verify(string canonicalPayload, string signature);
}

/// <summary>
/// LICK HMAC-SHA256 signing layer. Production-enforced: the signing key is
/// required at boot. If it is not configured (nor sourced from Key Vault),
/// the signer throws on every Sign/Verify call — the caller is expected to
/// fail-closed (see Controllers).
/// </summary>
public sealed class LickSigner : ILickSigner
{
    private readonly byte[]? _key;

    public LickSigner(IConfiguration cfg)
    {
        var k = cfg["LICK:HMAC_KEY"]
             ?? cfg["LICK_HMAC_KEY"]
             ?? Environment.GetEnvironmentVariable("LICK_HMAC_KEY")
             ?? Environment.GetEnvironmentVariable("KORE_LICK_HMAC_KEY");
        if (!string.IsNullOrWhiteSpace(k))
            _key = Encoding.UTF8.GetBytes(k);
    }

    public bool IsConfigured => _key is not null;

    public string Sign(string canonicalPayload)
    {
        if (_key is null)
            throw new InvalidOperationException("LICK signing key is not configured (fail-closed).");
        using var h = new HMACSHA256(_key);
        var b = h.ComputeHash(Encoding.UTF8.GetBytes(canonicalPayload));
        return Convert.ToHexString(b).ToLowerInvariant();
    }

    public bool Verify(string canonicalPayload, string signature)
    {
        if (_key is null)
            throw new InvalidOperationException("LICK signing key is not configured (fail-closed).");
        var expected = Sign(canonicalPayload);
        return CryptographicOperations.FixedTimeEquals(
            Encoding.ASCII.GetBytes(expected),
            Encoding.ASCII.GetBytes(signature));
    }
}
