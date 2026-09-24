using System.Security.Cryptography;
using System.Text;

namespace KoreNet.API.Services;

/// <summary>
/// Produces the <c>Tl-Signature</c> header TrueLayer requires on payment requests
/// (detached-payload JWS, ES512 over NIST P-521).
///
/// The signature proves the request body and the listed headers were not altered in
/// transit. It is NOT an authorisation: a valid signature on an unauthorised payment is
/// still an unauthorised payment. Signing happens only after the caller has satisfied
/// its own approval gate.
///
/// Fail-closed: if the signing key or key id is not provisioned, signing raises rather
/// than emitting an unsigned request, because TrueLayer would reject it with an opaque
/// 401 that is easily mistaken for a credential problem.
/// </summary>
public sealed class TrueLayerRequestSigner
{
    private static readonly string[] PrivateKeyKeys =
    [
        "OpenBanking:TrueLayer:SigningPrivateKeyPem",
        "OpenBanking__TrueLayer__SigningPrivateKeyPem",
        "TRUELAYER-SIGNING-PRIVATE-KEY-PEM",
    ];

    private static readonly string[] KeyIdKeys =
    [
        "OpenBanking:TrueLayer:SigningKeyId",
        "OpenBanking__TrueLayer__SigningKeyId",
        "TRUELAYER-SIGNING-KEY-ID",
    ];

    private readonly IConfiguration _configuration;

    public TrueLayerRequestSigner(IConfiguration configuration) => _configuration = configuration;

    public bool IsConfigured =>
        !string.IsNullOrWhiteSpace(Resolve(PrivateKeyKeys))
        && !string.IsNullOrWhiteSpace(Resolve(KeyIdKeys));

    /// <summary>
    /// Builds the detached JWS for a request. <paramref name="signedHeaders"/> are included
    /// in the signature in the order supplied and echoed in the <c>tl_headers</c> claim;
    /// TrueLayer verifies only those, so anything security-relevant must be listed.
    /// </summary>
    public string Sign(
        string httpMethod,
        string path,
        IReadOnlyList<KeyValuePair<string, string>> signedHeaders,
        string body)
    {
        if (string.IsNullOrWhiteSpace(httpMethod))
        {
            throw new ArgumentException("HTTP method is required.", nameof(httpMethod));
        }

        if (string.IsNullOrWhiteSpace(path) || !path.StartsWith('/'))
        {
            throw new ArgumentException("Path must be absolute, e.g. /v3/payments.", nameof(path));
        }

        var pem = Resolve(PrivateKeyKeys);
        var keyId = Resolve(KeyIdKeys);
        if (string.IsNullOrWhiteSpace(pem) || string.IsNullOrWhiteSpace(keyId))
        {
            throw new InvalidOperationException(
                "TrueLayer request signing is not provisioned. Supply the EC P-521 private key "
                + "(TRUELAYER-SIGNING-PRIVATE-KEY-PEM) and the console-issued key id "
                + "(TRUELAYER-SIGNING-KEY-ID). Refusing to send an unsigned payment request.");
        }

        signedHeaders ??= [];
        var headerNames = string.Join(",", signedHeaders.Select(h => h.Key));

        var jwsHeader = new
        {
            alg = "ES512",
            kid = keyId,
            tl_version = "2",
            tl_headers = headerNames,
        };

        var encodedHeader = Base64Url(
            Encoding.UTF8.GetBytes(System.Text.Json.JsonSerializer.Serialize(jwsHeader)));

        var payload = new StringBuilder()
            .Append(httpMethod.ToUpperInvariant())
            .Append(' ')
            .Append(path)
            .Append('\n');
        foreach (var header in signedHeaders)
        {
            payload.Append(header.Key).Append(": ").Append(header.Value).Append('\n');
        }
        payload.Append(body ?? string.Empty);

        var encodedPayload = Base64Url(Encoding.UTF8.GetBytes(payload.ToString()));
        var signingInput = Encoding.ASCII.GetBytes($"{encodedHeader}.{encodedPayload}");

        using var ecdsa = ECDsa.Create();
        try
        {
            ecdsa.ImportFromPem(pem);
        }
        catch (Exception ex)
        {
            throw new InvalidOperationException(
                "TrueLayer signing key is not a valid PEM-encoded EC private key.", ex);
        }

        if (ecdsa.KeySize != 521)
        {
            throw new InvalidOperationException(
                $"TrueLayer requires ES512 (NIST P-521); the provisioned key is {ecdsa.KeySize}-bit.");
        }

        // IeeeP1363 gives the raw r||s concatenation JWS expects, not DER.
        var signature = ecdsa.SignData(
            signingInput, HashAlgorithmName.SHA512, DSASignatureFormat.IeeeP1363FixedFieldConcatenation);

        return $"{encodedHeader}..{Base64Url(signature)}";
    }

    private string? Resolve(string[] keys)
    {
        foreach (var key in keys)
        {
            var value = _configuration[key];
            if (!string.IsNullOrWhiteSpace(value))
            {
                return value.Trim();
            }

            var env = Environment.GetEnvironmentVariable(key);
            if (!string.IsNullOrWhiteSpace(env))
            {
                return env.Trim();
            }
        }

        return null;
    }

    private static string Base64Url(byte[] bytes) =>
        Convert.ToBase64String(bytes).TrimEnd('=').Replace('+', '-').Replace('/', '_');
}
