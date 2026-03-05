using Xunit;
using CoreBankingAdapters.Core;
using CoreBankingAdapters.Core.Adapters;
using Microsoft.Extensions.Logging.Abstractions;

namespace CoreBankingAdapters.UnitTests;

public class CoreAdapterConformanceTests
{
    [Theory]
    [InlineData("Flexcube")]
    [InlineData("Finacle")]
    [InlineData("Temenos")]
    [InlineData("Hogan")]
    [InlineData("SAP")]
    [InlineData("FIS")]
    [InlineData("Fiserv")]
    [InlineData("BaNCS")]
    [InlineData("Avaloq")]
    [InlineData("GenericDSL")]
    public async Task UnconfiguredAdapter_FailsClosed_OnHealthCheck(string adapterName)
    {
        var adapter = CreateAdapter(adapterName);
        var health = await adapter.HealthCheckAsync();
        Assert.False(health.IsHealthy);
        Assert.Contains("Not configured", health.ErrorMessage);
    }

    [Theory]
    [InlineData("Flexcube")]
    [InlineData("Finacle")]
    public async Task UnconfiguredAdapter_FailsClosed_OnPosting(string adapterName)
    {
        var adapter = CreateAdapter(adapterName);
        await Assert.ThrowsAsync<InvalidOperationException>(() =>
            adapter.PostTransactionAsync(new PostingRequest("ACC1", 100, "USD", "REF1", "Test")));
    }

    private static ICoreAdapter CreateAdapter(string name) => name switch
    {
        "Flexcube" => new FlexcubeAdapter(NullLogger<FlexcubeAdapter>.Instance),
        "Finacle" => new FinacleAdapter(NullLogger<FinacleAdapter>.Instance),
        "Temenos" => new TemenosAdapter(NullLogger<TemenosAdapter>.Instance),
        "Hogan" => new HoganAdapter(NullLogger<HoganAdapter>.Instance),
        "SAP" => new SAPAdapter(NullLogger<SAPAdapter>.Instance),
        "FIS" => new FISAdapter(NullLogger<FISAdapter>.Instance),
        "Fiserv" => new FiservAdapter(NullLogger<FiservAdapter>.Instance),
        "BaNCS" => new BaNCSAdapter(NullLogger<BaNCSAdapter>.Instance),
        "Avaloq" => new AvaloqAdapter(NullLogger<AvaloqAdapter>.Instance),
        "GenericDSL" => new GenericDSLAdapter(NullLogger<GenericDSLAdapter>.Instance),
        _ => throw new ArgumentException($"Unknown adapter: {name}")
    };
}
