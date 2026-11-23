using System.Security.Cryptography;
using System.Text;
using KoreOracle.Module.Services;
using Microsoft.Extensions.Configuration;
using Xunit;

namespace KoreOracle.Module.Tests;

/// <summary>
/// The integrity envelope is verified by the MCP client, which recomputes
/// <c>HMAC-SHA256(key, "dataId|expectedHash")</c> and fails closed on any
/// divergence. These tests pin that contract so a refactor cannot silently
/// break a signature the .NET side never validates itself.
/// </summary>
public sealed class OracleIntegritySignatureTests
{
    // Produced by Node, the language that actually verifies this:
    //   createHmac('sha256', 'test-lick-key!')
    //     .update('GEN07-EPOCH-42|' + 'a'.repeat(64)).digest('hex')
    private const string NodeReferenceSignature =
        "0dd228f2581e15adf215314e5e915aa8c1a2dcf1b5ac75629f46d977e2372c3a";

    private const string DataId = "GEN07-EPOCH-42";
    private static readonly string ExpectedHash = new('a', 64);

    private static IConfiguration Config(params (string Key, string? Value)[] entries) =>
        new ConfigurationBuilder()
            .AddInMemoryCollection(entries.Select(e => new KeyValuePair<string, string?>(e.Key, e.Value)))
            .Build();

    [Fact]
    public void Signature_MatchesTheNodeClientByteForByte()
    {
        var signature = KoreOracleApiEndpoints.ComputeIntegritySignature(
            Config(("LICK:HmacKey", "test-lick-key!")), DataId, ExpectedHash);

        Assert.Equal(NodeReferenceSignature, signature);
    }

    [Fact]
    public void Signature_SignsTheCallersRawHash_NotANormalisedOne()
    {
        var config = Config(("LICK:HmacKey", "test-lick-key!"));
        var upper = new string('A', 64);

        // The store lower-cases expectedHash when echoing it back. Signing that
        // normalised value instead of what the caller sent would fail the client's
        // fixed-time comparison, so the two must differ here.
        Assert.NotEqual(
            KoreOracleApiEndpoints.ComputeIntegritySignature(config, DataId, upper),
            KoreOracleApiEndpoints.ComputeIntegritySignature(config, DataId, upper.ToLowerInvariant()));
    }

    [Fact]
    public void Signature_DecodesABase64KeyRatherThanUsingItsCharacters()
    {
        var raw = Encoding.UTF8.GetBytes("korenet-lick-secret");
        var base64 = Convert.ToBase64String(raw);

        using var hmac = new HMACSHA256(raw);
        var expected = Convert.ToHexString(
            hmac.ComputeHash(Encoding.UTF8.GetBytes($"{DataId}|{ExpectedHash}"))).ToLowerInvariant();

        Assert.Equal(
            expected,
            KoreOracleApiEndpoints.ComputeIntegritySignature(
                Config(("LICK:HmacKey", base64)), DataId, ExpectedHash));
    }

    [Theory]
    [InlineData("KORE_LICK_HMAC_KEY")]
    [InlineData("Lick:HmacKey")]
    public void Signature_AcceptsEveryConfiguredKeyAlias(string alias)
    {
        Assert.Equal(
            NodeReferenceSignature,
            KoreOracleApiEndpoints.ComputeIntegritySignature(
                Config((alias, "test-lick-key!")), DataId, ExpectedHash));
    }

    [Fact]
    public void Signature_FailsClosedWhenNoKeyIsConfigured()
    {
        // Returning an unsigned envelope would be rejected by the client anyway;
        // failing here routes it to korenet-infrastructure-errors as a 503 instead.
        var exception = Assert.Throws<OracleProviderException>(
            () => KoreOracleApiEndpoints.ComputeIntegritySignature(
                Config(("Unrelated", "value")), DataId, ExpectedHash));

        Assert.Contains("LICK HMAC key is not configured", exception.Message);
    }

    [Fact]
    public void Signature_IsStableAcrossCalls()
    {
        var config = Config(("LICK:HmacKey", "test-lick-key!"));

        Assert.Equal(
            KoreOracleApiEndpoints.ComputeIntegritySignature(config, DataId, ExpectedHash),
            KoreOracleApiEndpoints.ComputeIntegritySignature(config, DataId, ExpectedHash));
    }
}
