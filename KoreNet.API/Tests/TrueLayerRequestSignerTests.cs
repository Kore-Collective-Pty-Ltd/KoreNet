using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using KoreNet.API.Services;
using Microsoft.Extensions.Configuration;
using Xunit;

namespace KoreNet.API.Tests;

/// <summary>
/// Guards the TrueLayer <c>Tl-Signature</c> contract. A signature that verifies locally but
/// not at TrueLayer is worse than none: the request fails with an opaque 401 that looks like
/// a credential fault, so these tests reconstruct the detached JWS the way TrueLayer does.
/// </summary>
public class TrueLayerRequestSignerTests
{
    private const string KeyId = "test-kid-001";

    private static (string Pem, ECDsa Verifier) NewP521Key()
    {
        var ecdsa = ECDsa.Create(ECCurve.NamedCurves.nistP521);
        return (ecdsa.ExportECPrivateKeyPem(), ecdsa);
    }

    private static IConfiguration Config(params (string Key, string Value)[] pairs)
    {
        var values = new Dictionary<string, string?>();
        foreach (var (key, value) in pairs)
        {
            values[key] = value;
        }

        return new ConfigurationBuilder().AddInMemoryCollection(values).Build();
    }

    private static IConfiguration ConfigWithKey(string pem) => Config(
        ("OpenBanking:TrueLayer:SigningPrivateKeyPem", pem),
        ("OpenBanking:TrueLayer:SigningKeyId", KeyId));

    private static byte[] Base64UrlDecode(string value)
    {
        var padded = value.Replace('-', '+').Replace('_', '/');
        padded += new string('=', (4 - padded.Length % 4) % 4);
        return Convert.FromBase64String(padded);
    }

    [Fact]
    public void Unprovisioned_signing_fails_closed()
    {
        var signer = new TrueLayerRequestSigner(Config());

        Assert.False(signer.IsConfigured);
        var ex = Assert.Throws<InvalidOperationException>(
            () => signer.Sign("POST", "/v3/payments", [], "{}"));
        Assert.Contains("TRUELAYER-SIGNING-PRIVATE-KEY-PEM", ex.Message);
    }

    [Fact]
    public void Key_without_matching_key_id_fails_closed()
    {
        var (pem, _) = NewP521Key();
        var signer = new TrueLayerRequestSigner(
            Config(("OpenBanking:TrueLayer:SigningPrivateKeyPem", pem)));

        Assert.False(signer.IsConfigured);
        Assert.Throws<InvalidOperationException>(() => signer.Sign("POST", "/v3/payments", [], "{}"));
    }

    [Fact]
    public void Signature_is_a_detached_jws_with_empty_payload_segment()
    {
        var (pem, _) = NewP521Key();
        var signer = new TrueLayerRequestSigner(ConfigWithKey(pem));

        var parts = signer.Sign("POST", "/v3/payments", [], "{}").Split('.');

        Assert.Equal(3, parts.Length);
        Assert.Empty(parts[1]);
    }

    [Fact]
    public void Jws_header_carries_es512_kid_and_signed_header_names()
    {
        var (pem, _) = NewP521Key();
        var signer = new TrueLayerRequestSigner(ConfigWithKey(pem));
        var headers = new[]
        {
            new KeyValuePair<string, string>("Idempotency-Key", "idem-1"),
            new KeyValuePair<string, string>("X-Correlation-Id", "corr-1"),
        };

        var encodedHeader = signer.Sign("POST", "/v3/payments", headers, "{}").Split('.')[0];
        var header = JsonDocument.Parse(Base64UrlDecode(encodedHeader)).RootElement;

        Assert.Equal("ES512", header.GetProperty("alg").GetString());
        Assert.Equal(KeyId, header.GetProperty("kid").GetString());
        Assert.Equal("2", header.GetProperty("tl_version").GetString());
        Assert.Equal("Idempotency-Key,X-Correlation-Id", header.GetProperty("tl_headers").GetString());
    }

    /// <summary>Reconstructs TrueLayer's signing payload and verifies against the public key.</summary>
    [Fact]
    public void Signature_verifies_over_method_path_headers_and_body()
    {
        var (pem, verifier) = NewP521Key();
        var signer = new TrueLayerRequestSigner(ConfigWithKey(pem));
        var headers = new[] { new KeyValuePair<string, string>("Idempotency-Key", "idem-1") };
        const string body = """{"amount_in_minor":100,"currency":"GBP"}""";

        var parts = signer.Sign("POST", "/v3/payments", headers, body).Split('.');
        var expectedPayload = $"POST /v3/payments\nIdempotency-Key: idem-1\n{body}";
        var signingInput = Encoding.ASCII.GetBytes(
            $"{parts[0]}.{Convert.ToBase64String(Encoding.UTF8.GetBytes(expectedPayload)).TrimEnd('=').Replace('+', '-').Replace('/', '_')}");

        Assert.True(verifier.VerifyData(
            signingInput,
            Base64UrlDecode(parts[2]),
            HashAlgorithmName.SHA512,
            DSASignatureFormat.IeeeP1363FixedFieldConcatenation));
    }

    [Fact]
    public void Signature_is_raw_r_s_not_der()
    {
        var (pem, _) = NewP521Key();
        var signer = new TrueLayerRequestSigner(ConfigWithKey(pem));

        var signature = Base64UrlDecode(signer.Sign("POST", "/v3/payments", [], "{}").Split('.')[2]);

        // P-521 => two 66-byte integers. DER encoding would be variable-length.
        Assert.Equal(132, signature.Length);
    }

    [Fact]
    public void Tampering_with_the_body_invalidates_the_signature()
    {
        var (pem, verifier) = NewP521Key();
        var signer = new TrueLayerRequestSigner(ConfigWithKey(pem));

        var parts = signer.Sign("POST", "/v3/payments", [], """{"amount_in_minor":100}""").Split('.');
        var tampered = $"POST /v3/payments\n{{\"amount_in_minor\":999999}}";
        var signingInput = Encoding.ASCII.GetBytes(
            $"{parts[0]}.{Convert.ToBase64String(Encoding.UTF8.GetBytes(tampered)).TrimEnd('=').Replace('+', '-').Replace('/', '_')}");

        Assert.False(verifier.VerifyData(
            signingInput,
            Base64UrlDecode(parts[2]),
            HashAlgorithmName.SHA512,
            DSASignatureFormat.IeeeP1363FixedFieldConcatenation));
    }

    [Fact]
    public void Wrong_curve_is_rejected_rather_than_signed_with_the_wrong_algorithm()
    {
        var p256 = ECDsa.Create(ECCurve.NamedCurves.nistP256);
        var signer = new TrueLayerRequestSigner(ConfigWithKey(p256.ExportECPrivateKeyPem()));

        var ex = Assert.Throws<InvalidOperationException>(
            () => signer.Sign("POST", "/v3/payments", [], "{}"));
        Assert.Contains("P-521", ex.Message);
    }

    [Theory]
    [InlineData("")]
    [InlineData("v3/payments")]
    public void Relative_or_missing_path_is_rejected(string path)
    {
        var (pem, _) = NewP521Key();
        var signer = new TrueLayerRequestSigner(ConfigWithKey(pem));

        Assert.Throws<ArgumentException>(() => signer.Sign("POST", path, [], "{}"));
    }

    [Fact]
    public void Malformed_key_material_fails_closed()
    {
        var signer = new TrueLayerRequestSigner(ConfigWithKey("-----BEGIN EC PRIVATE KEY-----\nnope\n-----END EC PRIVATE KEY-----"));

        Assert.Throws<InvalidOperationException>(() => signer.Sign("POST", "/v3/payments", [], "{}"));
    }
}
