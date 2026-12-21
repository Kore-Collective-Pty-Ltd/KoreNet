using System;
using System.Threading.Tasks;
using Fabric.Data.Data;
using Fabric.Data.Entities.CorePlatform;
using KoreNet.API.Services.CorePlatform;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging.Abstractions;
using Xunit;

namespace KoreNet.API.Tests;

/// <summary>
/// Unit tests for TenantProvisioningService (EF InMemory).
/// </summary>
public sealed class TenantProvisioningServiceTests : IDisposable
{
    private readonly FabricDbContext _context;
    private readonly TenantProvisioningService _sut;

    public TenantProvisioningServiceTests()
    {
        var options = new DbContextOptionsBuilder<FabricDbContext>()
            .UseInMemoryDatabase(Guid.NewGuid().ToString())
            .Options;

        _context = new FabricDbContext(options);
        _sut = new TenantProvisioningService(_context, NullLogger<TenantProvisioningService>.Instance);
    }

    public void Dispose() => _context.Dispose();

    [Fact]
    public async Task ProvisionTenantAsync_CreatesTenant_WithExpectedDomains()
    {
        var tenant = await _sut.ProvisionTenantAsync(
            "BANK-ONBOARD-MSNYUS33",
            "Morgan Stanley",
            "morgan-stanley",
            "test-operator");

        Assert.StartsWith("TNT-", tenant.TenantId);
        Assert.Equal("BANK-ONBOARD-MSNYUS33", tenant.ApplicationId);
        Assert.Equal("morgan-stanley", tenant.BankSlug);
        Assert.Equal("test-operator", tenant.ProvisionedBy);
        Assert.Equal("morgan-stanley.korenet.cloud", tenant.PrimaryDomain);
        Assert.Equal("morgan-stanleyadmin.korenet.cloud", tenant.AdminDomain);
        Assert.Equal("provisioning", tenant.Status);

        var persisted = await _context.Set<TenantProvisionEntity>().FindAsync(tenant.TenantId);
        Assert.NotNull(persisted);
    }

    [Fact]
    public async Task ProvisionTenantAsync_CreatesPrologisTenant_WithRequestedOperator()
    {
        var tenant = await _sut.ProvisionTenantAsync(
            "TENANT-PROLOGIS",
            "Prologis",
            "prologis",
            "shaun@korenet.cloud");

        Assert.Equal("Prologis", tenant.InstitutionName);
        Assert.Equal("prologis", tenant.BankSlug);
        Assert.Equal("shaun@korenet.cloud", tenant.ProvisionedBy);
        Assert.Equal("prologis.korenet.cloud", tenant.PrimaryDomain);
        Assert.Contains("shaun@korenet.cloud", tenant.DirectoryListing);
    }

    [Fact]
    public async Task ProvisionTenantAsync_IsIdempotent_ForSameApplicationId()
    {
        var first = await _sut.ProvisionTenantAsync("APP-IDEMPOTENT", "Test Bank", "test-bank", "test");
        var second = await _sut.ProvisionTenantAsync("APP-IDEMPOTENT", "Test Bank", "test-bank", "test");

        Assert.Equal(first.TenantId, second.TenantId);
        Assert.Equal(1, await _context.Set<TenantProvisionEntity>().CountAsync(t => t.ApplicationId == "APP-IDEMPOTENT"));
    }

    [Fact]
    public async Task ActivateTenantAsync_SetsStatusActive()
    {
        var tenant = await _sut.ProvisionTenantAsync("APP-1", "Test Bank", "test-bank", "test");
        var activated = await _sut.ActivateTenantAsync(tenant.TenantId, "admin");

        Assert.Equal("active", activated.Status);
        Assert.NotNull(activated.ActivatedAt);
    }
}
