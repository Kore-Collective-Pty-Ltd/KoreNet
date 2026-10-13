using Common.Fabric.Audit;
using Common.Fabric.Logging;
using Common.Fabric.Messaging;
using System.Text.Json;
using KoreID.Module.Services;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging.Abstractions;
using Microsoft.Data.SqlClient;
using Moq;
using System.Security.Cryptography;
using System.Text;
using Xunit;
using System.Data.Common;
using KoreNet.Common.Persistence;

namespace KoreID.Module.Tests;

public sealed class KoreIdEntanglementServiceTests
{
    private static IKoreIdEntanglementService CreateService(string? hmacKey = "test-hmac-key-0123456789",
        IKoreIdEntanglementStore? store = null)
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
            configuration,
            store ?? new TestPairingStore());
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
        Assert.Equal(2, record.TokenVersion);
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
    public async Task RevokeEntanglementAsync_PreservesOriginalRevocationEvidence()
    {
        var service = CreateService();
        var record = await service.EntangleAsync("KORE-ID-AAAA", "KORE-ID-BBBB", "device-pairing");
        Assert.True(await service.RevokeEntanglementAsync(record.PairingId, "original reason"));
        var original = await service.GetEntanglementAsync(record.PairingId);
        Assert.True(await service.RevokeEntanglementAsync(record.PairingId, "retry reason"));
        Assert.Equal(original, await service.GetEntanglementAsync(record.PairingId));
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

    [Fact]
    public async Task NewServiceInstanceReadsPairingAndRevocationFromStore()
    {
        var store = new TestPairingStore();
        var first = CreateService(store: store);
        var record = await first.EntangleAsync("KORE-ID-AAAA", "KORE-ID-BBBB", "device-pairing");
        var second = CreateService(store: store);
        Assert.True(await second.VerifyEntanglementAsync(record.PairingId, record.KoreIdA, record.KoreIdB, record.Token));
        await second.RevokeEntanglementAsync(record.PairingId, "revoked");
        Assert.False(await first.VerifyEntanglementAsync(record.PairingId, record.KoreIdA, record.KoreIdB, record.Token));
    }

    [Fact]
    public async Task StorageFailureDoesNotCreateLocalPairing()
    {
        var store = new Mock<IKoreIdEntanglementStore>();
        store.Setup(value => value.CreateAsync(It.IsAny<KoreIdEntanglementRecord>(), It.IsAny<CancellationToken>()))
            .ThrowsAsync(new InvalidOperationException("Storage unavailable"));
        await Assert.ThrowsAsync<InvalidOperationException>(() => CreateService(store: store.Object)
            .EntangleAsync("KORE-ID-AAAA", "KORE-ID-BBBB", "device-pairing"));
    }

    [Theory]
    [InlineData(null, null, null)]
    [InlineData("Host=localhost;Database=test", null, null)]
    [InlineData("Host=localhost;Database=test", "not-a-tenant", "service-koreid")]
    [InlineData("Host=localhost;Database=test", "00000000-0000-0000-0000-000000000000", "service-koreid")]
    [InlineData("Host=localhost;Database=test", "c44685be-fd01-4433-a3b6-c46d3e11b82c", null)]
    public void DurableStoreRejectsMissingConfiguration(string? connection, string? tenant, string? sender)
    {
        var configuration = new ConfigurationBuilder().AddInMemoryCollection(new Dictionary<string, string?>
        {
            ["ConnectionStrings:KoreId"] = connection,
            ["KoreId:TenantId"] = tenant,
            ["KoreId:ServiceKoreId"] = sender,
        }).Build();
        Assert.Throws<InvalidOperationException>(() => new SqlKoreIdEntanglementStore(configuration));
    }

    private const string UnreachableSqlServer =
        "Server=localhost,1;Initial Catalog=koreid_isolated_test;Connect Timeout=1;Encrypt=False;TrustServerCertificate=True";

    private static SqlKoreIdEntanglementStore SqlServerStore() => new(new ConfigurationBuilder()
        .AddInMemoryCollection(new Dictionary<string, string?>
        {
            ["KoreDb:Provider"] = "sqlserver",
            ["ConnectionStrings:KoreId"] = UnreachableSqlServer,
            ["KoreId:TenantId"] = "c44685be-fd01-4433-a3b6-c46d3e11b82c",
            ["KoreId:ServiceKoreId"] = "test-publishing-service-koreid",
        }).Build());

    [Fact]
    public async Task DurableStoreUsesSqlClientUnderSqlServerProvider()
    {
        var store = SqlServerStore();
        var record = new KoreIdEntanglementRecord("pairing", "entity-a", "entity-b",
            "test-purpose", "test-nonce", "token", DateTimeOffset.UtcNow, false, null, null);
        await Assert.ThrowsAsync<SqlException>(() => store.CheckReadyAsync());
        await Assert.ThrowsAsync<SqlException>(() => store.GetAsync(record.PairingId));
        await Assert.ThrowsAsync<SqlException>(() => store.CreateAsync(record));
        await Assert.ThrowsAsync<SqlException>(() => store.RevokeAsync(record.PairingId, "reason"));
        await Assert.ThrowsAsync<SqlException>(() => store.ClaimEventAsync());
        await Assert.ThrowsAsync<SqlException>(() => store.RetryEventAsync(
            new KoreIdOutboxDelivery("event", Guid.NewGuid(), 1, null!), "SyntheticBrokerOutage"));
    }

    [Fact]
    public void DurableStoreRejectsInvalidProviderSelection()
    {
        var configuration = new ConfigurationBuilder().AddInMemoryCollection(new Dictionary<string, string?>
        {
            ["KoreDb:Provider"] = "sqlsever",
            ["ConnectionStrings:KoreId"] = UnreachableSqlServer,
            ["KoreId:TenantId"] = "c44685be-fd01-4433-a3b6-c46d3e11b82c",
            ["KoreId:ServiceKoreId"] = "test-publishing-service-koreid",
        }).Build();
        Assert.Throws<InvalidOperationException>(() => new SqlKoreIdEntanglementStore(configuration));
    }

    [Fact]
    public async Task VerificationStorageFailureDoesNotReturnSuccess()
    {
        var store = new Mock<IKoreIdEntanglementStore>();
        store.Setup(value => value.GetAsync(It.IsAny<string>(), It.IsAny<CancellationToken>()))
            .ThrowsAsync(new InvalidOperationException("Storage unavailable"));
        await Assert.ThrowsAsync<InvalidOperationException>(() => CreateService(store: store.Object)
            .VerifyEntanglementAsync("pairing", "entity-a", "entity-b", "token"));
    }

    [Fact]
    public async Task CancelledCreateDoesNotReachStorage()
    {
        var store = new Mock<IKoreIdEntanglementStore>(MockBehavior.Strict);
        await Assert.ThrowsAnyAsync<OperationCanceledException>(() => CreateService(store: store.Object)
            .EntangleAsync("entity-a", "entity-b", "test", new CancellationToken(true)));
        store.VerifyNoOtherCalls();
    }

    [Fact]
    public async Task ExistingVersionOneTokensRemainVerifiable()
    {
        var created = DateTimeOffset.UtcNow;
        var payload = $"legacy-pair|entity-a|entity-b|test-purpose|test-nonce|{created:O}";
        var token = Convert.ToHexString(HMACSHA256.HashData(
            Encoding.UTF8.GetBytes("test-hmac-key-0123456789"), Encoding.UTF8.GetBytes(payload)));
        var record = new KoreIdEntanglementRecord("legacy-pair", "entity-a", "entity-b",
            "test-purpose", "test-nonce", token, created, false, null, null);
        var store = new TestPairingStore();
        await store.CreateAsync(record);
        Assert.True(await CreateService(store: store).VerifyEntanglementAsync(
            record.PairingId, record.KoreIdA, record.KoreIdB, token));
    }

    [Fact]
    public async Task VersionTwoTokensRejectDelimiterBoundaryTampering()
    {
        var original = await CreateService().EntangleAsync("entity-a", "entity-b|suffix", "purpose");
        var tampered = original with { KoreIdB = "entity-b", Purpose = "suffix|purpose" };
        var store = new TestPairingStore();
        await store.CreateAsync(tampered);
        Assert.False(await CreateService(store: store).VerifyEntanglementAsync(
            original.PairingId, tampered.KoreIdA, tampered.KoreIdB, original.Token));
    }

    [Fact]
    public async Task UnknownTokenVersionFailsClosed()
    {
        var original = await CreateService().EntangleAsync("entity-a", "entity-b", "purpose");
        var store = new TestPairingStore();
        await store.CreateAsync(original with { TokenVersion = 99 });
        Assert.False(await CreateService(store: store).VerifyEntanglementAsync(
            original.PairingId, original.KoreIdA, original.KoreIdB, original.Token));
    }


    private sealed class TestPairingStore : IKoreIdEntanglementStore
    {
        private readonly Dictionary<string, KoreIdEntanglementRecord> _records = new();

        public Task CheckReadyAsync(CancellationToken ct = default)
        {
            ct.ThrowIfCancellationRequested();
            return Task.CompletedTask;
        }

        public Task CreateAsync(KoreIdEntanglementRecord record, CancellationToken ct = default)
        {
            ct.ThrowIfCancellationRequested();
            _records.Add(record.PairingId, record);
            return Task.CompletedTask;
        }

        public Task<KoreIdEntanglementRecord?> GetAsync(string pairingId, CancellationToken ct = default)
        {
            ct.ThrowIfCancellationRequested();
            return Task.FromResult(_records.GetValueOrDefault(pairingId));
        }

        public Task<(KoreIdEntanglementRecord? Record, bool Changed)> RevokeAsync(
            string pairingId, string reason, CancellationToken ct = default)
        {
            ct.ThrowIfCancellationRequested();
            lock (_records)
            {
                var record = _records.GetValueOrDefault(pairingId);
                if (record is null || record.Revoked)
                    return Task.FromResult<(KoreIdEntanglementRecord?, bool)>((record, false));
                var revoked = record with { Revoked = true, RevokedAtUtc = DateTimeOffset.UtcNow, RevokedReason = reason };
                _records[pairingId] = revoked;
                return Task.FromResult<(KoreIdEntanglementRecord?, bool)>((revoked, true));
            }
        }
    }
}
