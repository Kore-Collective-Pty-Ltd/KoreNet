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

/// <summary>
/// ECDSA P-256 signer over SHA-256 — the asymmetric production path. Key
/// material arrives as an <see cref="ECDsa"/> instance resolved by the host
/// (Key Vault key, HSM-backed CSP, or PEM import at startup); this class never
/// owns secret material in code. Verification uses the public key only.
/// </summary>
public sealed class EcdsaP256SealSigner : ISealSigner
{
    private readonly ECDsa _privateKey;
    private readonly ECDsa _publicKey;

    public string Algorithm => "ECDSA-P256-SHA256";
    public string SignerIdentity { get; }

    /// <param name="signingKey">Key with private material — used for signing.</param>
    /// <param name="verificationKey">Optional public-only key for verification;
    /// when null the signing key is used (self-verify deployments).</param>
    public EcdsaP256SealSigner(ECDsa signingKey, string signerIdentity, ECDsa? verificationKey = null)
    {
        ArgumentNullException.ThrowIfNull(signingKey);
        if (signingKey.KeySize != 256)
            throw new ArgumentException("signing key must be ECDSA P-256", nameof(signingKey));
        _privateKey = signingKey;
        _publicKey = verificationKey ?? signingKey;
        SignerIdentity = signerIdentity;
    }

    /// <summary>Builds a signer from PEM-encoded key material the host resolved
    /// out-of-band (Key Vault download at startup, mounted secret, HSM export).
    /// The PEM text is never stored in configuration or source.</summary>
    public static EcdsaP256SealSigner FromPem(string privateKeyPem, string signerIdentity, string? publicKeyPem = null)
    {
        var priv = ECDsa.Create();
        priv.ImportFromPem(privateKeyPem);
        ECDsa? pub = null;
        if (publicKeyPem is not null)
        {
            pub = ECDsa.Create();
            pub.ImportFromPem(publicKeyPem);
        }
        return new EcdsaP256SealSigner(priv, signerIdentity, pub);
    }

    public string Sign(byte[] commitmentHash)
        => Convert.ToHexString(_privateKey.SignHash(commitmentHash, DSASignatureFormat.IeeeP1363FixedFieldConcatenation)).ToLowerInvariant();

    public bool Verify(byte[] commitmentHash, string signature)
    {
        byte[] provided;
        try { provided = Convert.FromHexString(signature); }
        catch (FormatException) { return false; }
        if (provided.Length != 64) return false;
        try
        {
            return _publicKey.VerifyHash(commitmentHash, provided, DSASignatureFormat.IeeeP1363FixedFieldConcatenation);
        }
        catch (CryptographicException) { return false; }
    }

    /// <summary>Exports the public key (never the private) as PEM for
    /// counterparty verification distribution and anchor-evidence bundles.</summary>
    public string ExportPublicKeyPem() => _publicKey.ExportSubjectPublicKeyInfoPem();
}
