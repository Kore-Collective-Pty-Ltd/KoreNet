using System.Security.Cryptography;
using System.Text.RegularExpressions;

namespace KoreNet.API.Services.Wise;

/// <summary>
/// Verifies the Wise <c>X-Signature-SHA256</c> header: a Base64 RSA (PKCS#1 v1.5)
/// signature over the SHA-256 digest of the raw request body, made with Wise's
/// private key. Wise publishes the matching production and sandbox public keys.
///
/// Keys come only from configuration (Key Vault): <c>Wise:WebhookPublicKeyPem</c>
/// for the active key and <c>Wise:WebhookPublicKeyPemNext</c> for a rotation
/// overlap window. Either value may hold several PEM blocks. With no key
/// configured, every signature fails.
/// </summary>
public sealed class WiseWebhookSignatureVerifier
{
    public const string SignatureHeader = "X-Signature-SHA256";

    private static readonly Regex PemBlock = new(
        "-----BEGIN PUBLIC KEY-----.*?-----END PUBLIC KEY-----",
        RegexOptions.Singleline | RegexOptions.Compiled);

    private readonly IReadOnlyList<string> _pems;

    public WiseWebhookSignatureVerifier(IConfiguration configuration)
        : this(ReadPems(configuration))
    {
    }

    private WiseWebhookSignatureVerifier(IEnumerable<string> pems)
    {
        _pems = pems.Where(p => !string.IsNullOrWhiteSpace(p)).ToList();
    }

    public bool IsConfigured => _pems.Count > 0;

    public bool Verify(ReadOnlySpan<byte> rawBody, string? signatureBase64)
    {
        if (!IsConfigured || string.IsNullOrWhiteSpace(signatureBase64)) return false;

        byte[] signature;
        try
        {
            signature = Convert.FromBase64String(signatureBase64.Trim());
        }
        catch (FormatException)
        {
            return false;
        }

        foreach (var pem in _pems)
        {
            try
            {
                using var rsa = RSA.Create();
                rsa.ImportFromPem(pem);
                if (rsa.VerifyData(rawBody, signature, HashAlgorithmName.SHA256, RSASignaturePadding.Pkcs1))
                    return true;
            }
            catch (CryptographicException)
            {
                // A malformed configured key must not stop the remaining keys being tried.
            }
            catch (ArgumentException)
            {
            }
        }

        return false;
    }

    private static IEnumerable<string> ReadPems(IConfiguration configuration)
    {
        foreach (var key in new[] { "Wise:WebhookPublicKeyPem", "Wise:WebhookPublicKeyPemNext" })
        {
            var value = configuration[key];
            if (string.IsNullOrWhiteSpace(value)) continue;
            foreach (Match m in PemBlock.Matches(value.Replace("\\n", "\n")))
                yield return m.Value;
        }
    }
}
