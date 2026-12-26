using Azure.Messaging.ServiceBus;
using EternalGateway.Module.Services;
using Fabric.Data.Data;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging.Abstractions;
using Xunit;

namespace EternalGateway.Module.Tests;

/// <summary>
/// Per-person product entitlement registration: idempotent seeding, scoped reads,
/// and revoke-then-re-register behavior for KoreID/passport/eSIM/vault/card/benefits.
/// </summary>
public sealed class ProductRegistryServiceTests : IDisposable
{
    private readonly FabricDbContext _db;
    private readonly ProductRegistryService _service;
    private readonly ServiceBusClient _client;

    public ProductRegistryServiceTests()
    {
        var options = new DbContextOptionsBuilder<FabricDbContext>()
            .UseInMemoryDatabase($"products-{Guid.NewGuid()}")
            .Options;
        _db = new FabricDbContext(options);

        // Never reachable; ProductRegistryService catches and logs publish failures.
        _client = new ServiceBusClient(
            "Endpoint=sb://unit-test.servicebus.windows.net/;SharedAccessKeyName=t;SharedAccessKey=dGVzdA==");
        _service = new ProductRegistryService(
            _db,
            _client.CreateSender("korenet-treaty-events"),
            NullLogger<ProductRegistryService>.Instance);
    }

    private Task<Fabric.Data.Data.Models.SovereignProductEntitlement> RegisterAsync(
        string person = "sovereign/payroll/EMP-001",
        string product = "KOREID",
        string productSovereign = "sovereign/product/koreid") =>
        _service.RegisterAsync(
            person, product, productSovereign, "sovereign/korenet",
            null, null, null, null, CancellationToken.None);

    [Fact]
    public async Task Full_product_set_registers_for_one_person()
    {
        foreach (var code in Fabric.Data.Data.Models.SovereignProductEntitlement.ProductCodes)
            await RegisterAsync(product: code, productSovereign: $"sovereign/product/{code.ToLowerInvariant()}");

        var all = await _service.GetByPersonAsync("sovereign/payroll/EMP-001", CancellationToken.None);
        Assert.Equal(6, all.Count);
        foreach (var code in Fabric.Data.Data.Models.SovereignProductEntitlement.ProductCodes)
            Assert.True(await _service.IsEntitledAsync("sovereign/payroll/EMP-001", code, CancellationToken.None));
    }

    [Fact]
    public async Task Repeat_registration_is_idempotent()
    {
        var first = await RegisterAsync();
        var second = await RegisterAsync();

        Assert.Equal(first.EntitlementId, second.EntitlementId);
        Assert.Equal(1, await _db.EternalGatewayProductEntitlements.CountAsync());
    }

    [Fact]
    public async Task Product_code_is_normalized_to_uppercase()
    {
        await RegisterAsync(product: "koreid");
        Assert.True(await _service.IsEntitledAsync("sovereign/payroll/EMP-001", "KoreId", CancellationToken.None));
        Assert.Equal("KOREID", (await _db.EternalGatewayProductEntitlements.SingleAsync()).ProductCode);
    }

    [Fact]
    public async Task Entitlements_are_scoped_per_person()
    {
        await RegisterAsync(person: "sovereign/payroll/EMP-001");
        await RegisterAsync(person: "sovereign/payroll/EMP-002", product: "CARD", productSovereign: "sovereign/product/card");

        Assert.True(await _service.IsEntitledAsync("sovereign/payroll/EMP-001", "KOREID", CancellationToken.None));
        Assert.False(await _service.IsEntitledAsync("sovereign/payroll/EMP-001", "CARD", CancellationToken.None));
        Assert.True(await _service.IsEntitledAsync("sovereign/payroll/EMP-002", "CARD", CancellationToken.None));
    }

    [Fact]
    public async Task Revoked_entitlement_allows_fresh_registration()
    {
        var original = await RegisterAsync();
        await _service.RevokeAsync(original.EntitlementId, "reissue", CancellationToken.None);

        Assert.False(await _service.IsEntitledAsync("sovereign/payroll/EMP-001", "KOREID", CancellationToken.None));

        var replacement = await RegisterAsync();
        Assert.NotEqual(original.EntitlementId, replacement.EntitlementId);
        Assert.Equal(2, await _db.EternalGatewayProductEntitlements.CountAsync());
    }

    public void Dispose() => _db.Dispose();
}
