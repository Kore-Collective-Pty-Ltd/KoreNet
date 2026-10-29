using System.Security.Cryptography;
using System.Text;

namespace KoreNet.AzureSql.Mqsga;

/// <summary>
/// Signs and verifies MQSGA attestation package digests. A distinct contract
/// from the certification seal signer: attestation keys resolve separately so
/// the party that issues certification seals can never also sign the audit
/// that verifies it (directive §11).
/// </summary>
public interface IMqsgaSigner
{
    /// <summary>Signer identity recorded on the attestation (MQSGA / HSM key label).</summary>
    string SignerId { get; }

    /// <summary>RS256, ES256 or HS256.</summary>
    string Algorithm { get; }

    /// <summary>Base64 signature over the lowercase-hex SHA-256 package digest.</summary>
    string Sign(string packageSha256);

    /// <summary>Verify a signature produced by <see cref="Sign"/>.</summary>
    bool Verify(string packageSha256, string signature);
}

/// <summary>
/// Registered when no MQSGA signing key is configured. Fails closed: no
/// attestation can be issued — and therefore no C16 PASS can be recorded —
/// until a real signer is present.
/// </summary>
public sealed class UnavailableMqsgaSigner : IMqsgaSigner
{
    public string SignerId => "unconfigured";
    public string Algorithm => "HS256";

    public string Sign(string packageSha256) =>
        throw new InvalidOperationException(
            "No MQSGA signing key is configured. Set MQSGA_SEAL_KEY_B64 " +
            "(base64, >= 32 bytes) and MQSGA_SIGNER_ID, or register an HSM signer. " +
            "Independent assurance cannot be issued without one.");

    public bool Verify(string packageSha256, string signature) => false;
}

/// <summary>HMAC-SHA256 MQSGA signer for Key Vault–resolved shared keys.</summary>
public sealed class HmacMqsgaSigner : IMqsgaSigner
{
    private readonly byte[] _key;

    public HmacMqsgaSigner(byte[] key, string signerId)
    {
        if (key.Length < 32)
        {
            throw new ArgumentException("MQSGA signing key must be at least 32 bytes", nameof(key));
        }
        _key = key;
        SignerId = signerId;
    }

    public string SignerId { get; }
    public string Algorithm => "HS256";

    public string Sign(string packageSha256)
    {
        using var hmac = new HMACSHA256(_key);
        return Convert.ToBase64String(
            hmac.ComputeHash(Encoding.ASCII.GetBytes(packageSha256)));
    }

    public bool Verify(string packageSha256, string signature)
    {
        using var hmac = new HMACSHA256(_key);
        var expected = hmac.ComputeHash(Encoding.ASCII.GetBytes(packageSha256));
        byte[] provided;
        try
        {
            provided = Convert.FromBase64String(signature);
        }
        catch (FormatException)
        {
            return false;
        }
        return CryptographicOperations.FixedTimeEquals(expected, provided);
    }
}
