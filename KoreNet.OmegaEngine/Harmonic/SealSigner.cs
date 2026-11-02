using System.Security.Cryptography;

namespace KoreNet.OmegaEngine.Harmonic;

/// <summary>
/// Signs and verifies harmonic seal commitments. Implementations own no
/// key material themselves — the host injects it (Key Vault / HSM reference
/// resolved at startup per house rules; never inline secrets).
/// </summary>
public interface ISealSigner
{
    string Algorithm { get; }
    string SignerIdentity { get; }

    /// <summary>Signs a seal commitment (the 32-byte SHA-256 digest).</summary>
    string Sign(byte[] commitmentHash);

    /// <summary>Constant-time verification of a signature over a commitment.</summary>
    bool Verify(byte[] commitmentHash, string signature);
}

/// <summary>
/// HMAC-SHA256 signer. Real symmetric signatures for environments without a
/// PKI path; production signing should move to asymmetric keys at the HSM,
/// behind the same contract.
/// </summary>
public sealed class HmacSha256SealSigner : ISealSigner
{
    private readonly byte[] _key;

    public string Algorithm => "HMAC-SHA256";
    public string SignerIdentity { get; }

    public HmacSha256SealSigner(byte[] key, string signerIdentity)
    {
        ArgumentNullException.ThrowIfNull(key);
        if (key.Length < 32)
            throw new ArgumentException("signing key must be at least 256 bits", nameof(key));
        _key = key;
        SignerIdentity = signerIdentity;
    }

    public string Sign(byte[] commitmentHash)
    {
        using var hmac = new HMACSHA256(_key);
        return Convert.ToHexString(hmac.ComputeHash(commitmentHash)).ToLowerInvariant();
    }

    public bool Verify(byte[] commitmentHash, string signature)
    {
        byte[] provided;
        try { provided = Convert.FromHexString(signature); }
        catch (FormatException) { return false; }
        using var hmac = new HMACSHA256(_key);
        return CryptographicOperations.FixedTimeEquals(hmac.ComputeHash(commitmentHash), provided);
    }
}
