using Common.Fabric.Audit;
using Common.Fabric.Logging;
using KoreID.Module.Services;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging.Abstractions;
using Moq;
using Xunit;

namespace KoreID.Module.Tests;

public sealed class KoreIdEntanglementServiceTests
{
    private static IKoreIdEntanglementService CreateService(string? hmacKey = "test-hmac-key-0123456789")
    {
        var configData = new Dictionary<string, string?>();
        if (hmacKey is not null)
        {
            configData["KoreId:EntanglementHmacKey"] = hmacKey;
        }

        var configuration = new ConfigurationBuilder().AddInMemoryCollection(configData).Build();

        return new KoreIdEntanglementService(
            NullLogger<KoreIdEntanglementService>.Instance,
            Mock.Of<IAuditTrail>(),
            Mock.Of<IStructuredLogger>(),
            configuration);
    }

    [Fact]
    public void Constructor_ThrowsWhenHmacKeyMissing()
    {
        Assert.Throws<InvalidOperationException>(() => CreateService(hmacKey: null));
    }

    [Fact]
    public async Task EntangleAsync_ThenVerify_Succeeds()
    {
        var service = CreateService();

        var record = await service.EntangleAsync("KORE-ID-AAAA", "KORE-ID-BBBB", "device-pairing");

        Assert.False(record.Revoked);
        Assert.NotEqual(Guid.Empty.ToString("N"), record.PairingId);

        var isValid = await service.VerifyEntanglementAsync(
            record.PairingId, "KORE-ID-AAAA", "KORE-ID-BBBB", record.Token);

        Assert.True(isValid);
    }

    [Fact]
    public async Task VerifyEntanglementAsync_ReturnsTrue_WhenIdOrderReversed()
    {
        var service = CreateService();
        var record = await service.EntangleAsync("KORE-ID-AAAA", "KORE-ID-BBBB", "device-pairing");

        var isValid = await service.VerifyEntanglementAsync(
            record.PairingId, "KORE-ID-BBBB", "KORE-ID-AAAA", record.Token);

        Assert.True(isValid); // order-independent by design
    }

    [Fact]
    public async Task VerifyEntanglementAsync_ReturnsFalse_ForWrongToken()
    {
        var service = CreateService();
        var record = await service.EntangleAsync("KORE-ID-AAAA", "KORE-ID-BBBB", "device-pairing");

        var isValid = await service.VerifyEntanglementAsync(
            record.PairingId, "KORE-ID-AAAA", "KORE-ID-BBBB", "not-the-real-token");

        Assert.False(isValid);
    }

    [Fact]
    public async Task VerifyEntanglementAsync_ReturnsFalse_ForUnknownPairing()
    {
        var service = CreateService();

        var isValid = await service.VerifyEntanglementAsync(
            "unknown-pairing-id", "KORE-ID-AAAA", "KORE-ID-BBBB", "irrelevant-token");

        Assert.False(isValid);
    }

    [Fact]
    public async Task RevokeEntanglementAsync_InvalidatesFutureVerification()
    {
        var service = CreateService();
        var record = await service.EntangleAsync("KORE-ID-AAAA", "KORE-ID-BBBB", "device-pairing");

        var revoked = await service.RevokeEntanglementAsync(record.PairingId, "device lost");
        Assert.True(revoked);

        var isValid = await service.VerifyEntanglementAsync(
            record.PairingId, "KORE-ID-AAAA", "KORE-ID-BBBB", record.Token);
        Assert.False(isValid);

        var stored = await service.GetEntanglementAsync(record.PairingId);
        Assert.NotNull(stored);
        Assert.True(stored!.Revoked);
        Assert.Equal("device lost", stored.RevokedReason);
    }

    [Fact]
    public async Task RevokeEntanglementAsync_ReturnsFalse_ForUnknownPairing()
    {
        var service = CreateService();

        var revoked = await service.RevokeEntanglementAsync("unknown-pairing-id", "reason");

        Assert.False(revoked);
    }

    [Fact]
    public async Task EntangleAsync_RejectsSelfEntanglement()
    {
        var service = CreateService();

        await Assert.ThrowsAsync<InvalidOperationException>(
            () => service.EntangleAsync("KORE-ID-AAAA", "KORE-ID-AAAA", "device-pairing"));
    }

    [Theory]
    [InlineData("", "KORE-ID-BBBB")]
    [InlineData("KORE-ID-AAAA", "")]
    public async Task EntangleAsync_RejectsBlankKoreIds(string koreIdA, string koreIdB)
    {
        var service = CreateService();

        await Assert.ThrowsAsync<ArgumentException>(
            () => service.EntangleAsync(koreIdA, koreIdB, "device-pairing"));
    }
}
