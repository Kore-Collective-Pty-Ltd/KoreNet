using Common.Fabric.Security;
using Xunit;

namespace Common.Fabric.Tests.Security;

public sealed class LickKeyServiceTests : IDisposable
{
    private static readonly string[] KeyVariables =
    {
        "LICK__HmacKey",
        "UNIVERSAL_LICK_HMAC_KEY",
        "KORE_LICK_HMAC_KEY",
        "LICK_HMAC_KEY",
        "VECTOR_ZULU_LICK_KEY",
    };

    private readonly Dictionary<string, string?> _originalValues =
        KeyVariables.ToDictionary(name => name, Environment.GetEnvironmentVariable);

    [Fact]
    public async Task ValidateLickSignatureAcceptsAnyConfiguredRotationSlot()
    {
        var universalKey = Convert.ToBase64String("universal-key-material"u8.ToArray());
        var standardKeyBytes = "standard-key-material"u8.ToArray();
        Environment.SetEnvironmentVariable("LICK__HmacKey", universalKey);
        Environment.SetEnvironmentVariable(
            "KORE_LICK_HMAC_KEY",
            Convert.ToBase64String(standardKeyBytes));

        const string payload = "{\"currency\":\"BTC\",\"method\":\"ONCHAIN\"}";
        const string timestamp = "1784100000";
        var canonical = LickHmac.Canonicalize(payload);
        var signature = LickHmac.ComputeHexHmac(canonical, timestamp, standardKeyBytes);
        var service = new LickKeyService();

        var valid = await service.ValidateLickSignatureAsync(
            payload,
            signature,
            timestamp,
            "vector-zulu");

        Assert.True(valid);
    }

    [Fact]
    public async Task ValidateLickSignatureRejectsUnknownKey()
    {
        var configuredKey = "configured-key-material"u8.ToArray();
        Environment.SetEnvironmentVariable(
            "KORE_LICK_HMAC_KEY",
            Convert.ToBase64String(configuredKey));

        const string payload = "{\"currency\":\"BTC\"}";
        const string timestamp = "1784100000";
        var signature = LickHmac.ComputeHexHmac(
            LickHmac.Canonicalize(payload),
            timestamp,
            "unknown-key-material"u8.ToArray());
        var service = new LickKeyService();

        var valid = await service.ValidateLickSignatureAsync(
            payload,
            signature,
            timestamp,
            "vector-zulu");

        Assert.False(valid);
    }

    [Fact]
    public async Task ValidateLickSignatureAcceptsVectorZuluTenantKeyAlongsideGlobalKey()
    {
        var tenantKeyBytes = "vector-zulu-tenant-key-material"u8.ToArray();
        Environment.SetEnvironmentVariable(
            "VECTOR_ZULU_LICK_KEY",
            Convert.ToBase64String(tenantKeyBytes));
        Environment.SetEnvironmentVariable(
            "KORE_LICK_HMAC_KEY",
            Convert.ToBase64String("global-key-material"u8.ToArray()));

        const string payload = "{\"currency\":\"USD\",\"operation\":\"prepare\"}";
        const string timestamp = "1784100000";
        var signature = LickHmac.ComputeHexHmac(
            LickHmac.Canonicalize(payload),
            timestamp,
            tenantKeyBytes);
        var service = new LickKeyService();

        var valid = await service.ValidateLickSignatureAsync(
            payload,
            signature,
            timestamp,
            "vector-zulu");

        Assert.True(valid);
    }

    [Fact]
    public async Task ValidateLickSignatureDoesNotTrustVectorZuluKeyForOtherSigners()
    {
        var tenantKeyBytes = "vector-zulu-tenant-key-material"u8.ToArray();
        Environment.SetEnvironmentVariable(
            "VECTOR_ZULU_LICK_KEY",
            Convert.ToBase64String(tenantKeyBytes));
        Environment.SetEnvironmentVariable(
            "KORE_LICK_HMAC_KEY",
            Convert.ToBase64String("global-key-material"u8.ToArray()));

        const string payload = "{\"currency\":\"USD\"}";
        const string timestamp = "1784100000";
        var signature = LickHmac.ComputeHexHmac(
            LickHmac.Canonicalize(payload),
            timestamp,
            tenantKeyBytes);
        var service = new LickKeyService();

        var valid = await service.ValidateLickSignatureAsync(
            payload,
            signature,
            timestamp,
            "another-signer");

        Assert.False(valid);
    }

    [Fact]
    public async Task ValidateLickSignatureDoesNotTrustGlobalKeyWhenVectorZuluKeyIsConfigured()
    {
        var tenantKeyBytes = "vector-zulu-tenant-key-material"u8.ToArray();
        var globalKeyBytes = "global-key-material"u8.ToArray();
        Environment.SetEnvironmentVariable(
            "VECTOR_ZULU_LICK_KEY",
            Convert.ToBase64String(tenantKeyBytes));
        Environment.SetEnvironmentVariable(
            "KORE_LICK_HMAC_KEY",
            Convert.ToBase64String(globalKeyBytes));

        const string payload = "{\"currency\":\"USD\"}";
        const string timestamp = "1784100000";
        var signature = LickHmac.ComputeHexHmac(
            LickHmac.Canonicalize(payload),
            timestamp,
            globalKeyBytes);
        var service = new LickKeyService();

        var valid = await service.ValidateLickSignatureAsync(
            payload,
            signature,
            timestamp,
            "vector-zulu");

        Assert.False(valid);
    }

    public void Dispose()
    {
        foreach (var (name, value) in _originalValues)
            Environment.SetEnvironmentVariable(name, value);
    }
}