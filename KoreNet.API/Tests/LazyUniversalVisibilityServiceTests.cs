using Common.Fabric.Services;
using KoreNet.API.Controllers;
using KoreNet.API.Services;
using KoreNet.API.Services.CorePlatform;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.DependencyInjection;
using Xunit;

namespace KoreNet.API.Tests;

public sealed class LazyUniversalVisibilityServiceTests
{
    [Fact]
    public void ResolvingInterfaceDoesNotConstructInnerVisibilityGraph()
    {
        var services = new ServiceCollection();
        services.AddScoped<IUniversalVisibilityService, LazyUniversalVisibilityService>();

        using var provider = services.BuildServiceProvider();
        using var scope = provider.CreateScope();

        Assert.IsType<LazyUniversalVisibilityService>(
            scope.ServiceProvider.GetRequiredService<IUniversalVisibilityService>());
    }

    [Fact]
    public void ResolvingLickInterfaceDoesNotConstructInnerLickGraph()
    {
        var services = new ServiceCollection();
        services.AddScoped<IUniversalLickService, LazyUniversalLickService>();

        using var provider = services.BuildServiceProvider();
        using var scope = provider.CreateScope();

        Assert.IsType<LazyUniversalLickService>(
            scope.ServiceProvider.GetRequiredService<IUniversalLickService>());
    }

    [Fact]
    public void ResolvingHealthControllersDoesNotConstructOperationalGraphs()
    {
        var services = new ServiceCollection();
        services.AddLogging();
        services.AddScoped<IUniversalVisibilityService, LazyUniversalVisibilityService>();
        services.AddScoped<IUniversalLickService, LazyUniversalLickService>();
        services.AddScoped<IRailsProvisioningService, LazyRailsProvisioningService>();
        services.AddScoped<IRailsSyncService, LazyRailsSyncService>();
        services.AddScoped<IUllBroadcastOrchestrator, LazyUllBroadcastOrchestrator>();
        services.AddSingleton<Microsoft.Extensions.Configuration.IConfiguration>(
            new Microsoft.Extensions.Configuration.ConfigurationBuilder().Build());
        services.AddSingleton<IM1SettlementStore, M1SettlementStore>();
        services.AddTransient<RailsController>();
        services.AddTransient<UllController>();

        using var provider = services.BuildServiceProvider();
        using var scope = provider.CreateScope();

        var railsController = scope.ServiceProvider.GetRequiredService<RailsController>();
        var ullController = scope.ServiceProvider.GetRequiredService<UllController>();

        Assert.Equal(200, Assert.IsType<OkObjectResult>(railsController.Health()).StatusCode);
        Assert.Equal(200, Assert.IsType<OkObjectResult>(ullController.Health()).StatusCode);
    }
}