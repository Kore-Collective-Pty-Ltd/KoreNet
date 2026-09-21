using Xunit;

namespace KoreOracle.Module.Tests;

public sealed class NoFabricatedOracleSurfaceTests
{
    [Fact]
    public void DeployableSourceContainsNoFabricatedGenericOracleResponse()
    {
        var root = Path.GetFullPath(Path.Combine(AppContext.BaseDirectory, "..", "..", "..", "..", ".."));
        var servicePath = Path.Combine(root, "KoreOracle.Module", "Services", "OracleDataService.cs");
        var program = File.ReadAllText(Path.Combine(root, "KoreOracle.Module", "Program.cs"));

        Assert.False(File.Exists(servicePath));
        Assert.DoesNotContain("MapGrpcService<OracleDataService>", program, StringComparison.Ordinal);
        Assert.DoesNotContain("Oracle data for query", program, StringComparison.Ordinal);
    }

    [Fact]
    public void AuthenticatedRestSurfaceRegistersEveryAdvertisedReadCapability()
    {
        var root = Path.GetFullPath(Path.Combine(AppContext.BaseDirectory, "..", "..", "..", "..", ".."));
        var endpoints = File.ReadAllText(Path.Combine(root, "KoreOracle.Module", "KoreOracleApiEndpoints.cs"));

        Assert.Contains("/price-feed/batch", endpoints, StringComparison.Ordinal);
        Assert.Contains("/fx/rate", endpoints, StringComparison.Ordinal);
        Assert.Contains("/market/{symbol}", endpoints, StringComparison.Ordinal);
        Assert.Contains("/chain/{network}/{dataType}", endpoints, StringComparison.Ordinal);
        Assert.Contains("/integrity/verify", endpoints, StringComparison.Ordinal);
        Assert.Contains("/provenance/{dataId}", endpoints, StringComparison.Ordinal);
        Assert.DoesNotContain("UnavailableAsync", endpoints, StringComparison.Ordinal);
    }

    [Fact]
    public void DockerfileStagesEveryDirectProjectReference()
    {
        var root = Path.GetFullPath(Path.Combine(AppContext.BaseDirectory, "..", "..", "..", "..", ".."));
        var dockerfile = File.ReadAllText(Path.Combine(root, "KoreOracle.Module", "Dockerfile"));

        Assert.Contains("KoreChain.Validators/KoreChain.Validators.csproj", dockerfile, StringComparison.Ordinal);
        Assert.Contains("src/KoreNet.Messaging/KoreNet.Messaging.csproj", dockerfile, StringComparison.Ordinal);
    }
}