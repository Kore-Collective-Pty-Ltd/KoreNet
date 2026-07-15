using Common.Fabric.Services;
using KoreNet.API.Services;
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
}