using Xunit;
using KoreNet.Config.Core.Models;
using KoreNet.Config.Core.Services;

namespace KoreNet.Config.UnitTests;

public class ConfigurationServiceTests
{
    [Fact]
    public void Register_And_Resolve_ReturnsConfig()
    {
        var svc = new ConfigurationService();
        svc.Register(new ServiceConfiguration
        {
            ServiceName = "LICK", Environment = "Production", Version = "1.0.0"
        });
        var result = svc.Resolve("LICK", "Production");
        Assert.NotNull(result);
        Assert.Equal("1.0.0", result!.Version);
    }

    [Fact]
    public void Resolve_FallsBackToDefault()
    {
        var svc = new ConfigurationService();
        svc.Register(new ServiceConfiguration
        {
            ServiceName = "LICK", Environment = "Default", Version = "0.9.0"
        });
        var result = svc.Resolve("LICK", "Staging");
        Assert.NotNull(result);
        Assert.Equal("0.9.0", result!.Version);
    }

    [Fact]
    public void Resolve_ReturnsNullWhenNotFound()
    {
        var svc = new ConfigurationService();
        var result = svc.Resolve("Unknown", "Production");
        Assert.Null(result);
    }

    [Fact]
    public void GetEndpoint_ReturnsMatchingEndpoint()
    {
        var svc = new ConfigurationService();
        svc.Register(new ServiceConfiguration
        {
            ServiceName = "KoreAudit", Environment = "Production", Version = "1.0.0",
            DependencyEndpoints = new[]
            {
                new EndpointConfiguration { Name = "LICK", Url = "https://lick.kore.korenet.cloud" },
                new EndpointConfiguration { Name = "Toggle", Url = "https://toggles.kore.korenet.cloud" }
            }
        });
        var ep = svc.GetEndpoint("KoreAudit", "Production", "LICK");
        Assert.NotNull(ep);
        Assert.Equal("https://lick.kore.korenet.cloud", ep!.Url);
    }
}
