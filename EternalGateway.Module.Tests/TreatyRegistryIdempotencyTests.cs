using Azure.Messaging.ServiceBus;
using EternalGateway.Module.Services;
using Fabric.Data.Data;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging.Abstractions;
using Xunit;

namespace EternalGateway.Module.Tests;

/// <summary>
/// Registration must be idempotent: re-running the seeder previously created a second
/// ACTIVE treaty for the same sovereign pair, so the registry reported duplicates.
/// </summary>
public sealed class TreatyRegistryIdempotencyTests : IDisposable
{
    private readonly FabricDbContext _db;
    private readonly TreatyRegistryService _service;
    private readonly ServiceBusClient _client;

    public TreatyRegistryIdempotencyTests()
    {
        var options = new DbContextOptionsBuilder<FabricDbContext>()
            .UseInMemoryDatabase($"treaty-{Guid.NewGuid()}")
            .Options;
        _db = new FabricDbContext(options);

        // Never reachable; TreatyRegistryService catches and logs publish failures.
        _client = new ServiceBusClient(
            "Endpoint=sb://unit-test.servicebus.windows.net/;SharedAccessKeyName=t;SharedAccessKey=dGVzdA==");
        _service = new TreatyRegistryService(
            _db,
            _client.CreateSender("korenet-treaty-events"),
            NullLogger<TreatyRegistryService>.Instance);
    }

    private Task<Fabric.Data.Data.Models.SovereignTreaty> RegisterAsync(
        string treatyName = "KoreNet-Sovereign-Accord",
        string partAId = "SOV-ZA",
        string partBId = "SOV-UK",
        string scopes = "SETTLEMENT,IDENTITY") =>
        _service.RegisterAsync(
            treatyName,
            partAId, "ZA", "hash-a",
            partBId, "UK", "hash-b",
            scopes, null, 90,
            CancellationToken.None);

    [Fact]
    public async Task Repeat_registration_returns_the_existing_treaty()
    {
        var first = await RegisterAsync();
        var second = await RegisterAsync();

        Assert.Equal(first.TreatyId, second.TreatyId);
        Assert.Equal(1, await _db.EternalGatewayTreaties.CountAsync());
    }

    [Fact]
    public async Task Reversed_participant_order_is_the_same_treaty()
    {
        var first = await RegisterAsync(partAId: "SOV-ZA", partBId: "SOV-UK");
        var reversed = await RegisterAsync(partAId: "SOV-UK", partBId: "SOV-ZA");

        Assert.Equal(first.TreatyId, reversed.TreatyId);
        Assert.Equal(1, await _db.EternalGatewayTreaties.CountAsync());
    }

    [Fact]
    public async Task Scope_order_and_casing_do_not_create_a_duplicate()
    {
        var first = await RegisterAsync(scopes: "SETTLEMENT,IDENTITY");
        var second = await RegisterAsync(scopes: " identity , settlement ");

        Assert.Equal(first.TreatyId, second.TreatyId);
        Assert.Equal(1, await _db.EternalGatewayTreaties.CountAsync());
    }

    [Fact]
    public async Task Conflicting_scopes_fail_closed_instead_of_duplicating()
    {
        await RegisterAsync(scopes: "SETTLEMENT");

        var error = await Assert.ThrowsAsync<InvalidOperationException>(
            () => RegisterAsync(scopes: "SETTLEMENT,RESERVE_SYNC"));

        Assert.Contains("different permitted scopes", error.Message);
        Assert.Equal(1, await _db.EternalGatewayTreaties.CountAsync());
    }

    [Fact]
    public async Task Distinct_pairs_and_names_still_register()
    {
        await RegisterAsync(partBId: "SOV-UK");
        await RegisterAsync(partBId: "SOV-US");
        await RegisterAsync(treatyName: "KoreNet-Reserve-Accord");

        Assert.Equal(3, await _db.EternalGatewayTreaties.CountAsync());
    }

    [Fact]
    public async Task Withdrawn_treaty_does_not_block_a_fresh_registration()
    {
        var original = await RegisterAsync();
        await _service.WithdrawAsync(original.TreatyId, "superseded", CancellationToken.None);

        var replacement = await RegisterAsync();

        Assert.NotEqual(original.TreatyId, replacement.TreatyId);
        Assert.Equal(2, await _db.EternalGatewayTreaties.CountAsync());
    }

    public void Dispose() => _db.Dispose();
}
