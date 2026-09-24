using System.Net;
using KoreOracle.Module.Services;
using Microsoft.Extensions.Configuration;
using Xunit;

namespace KoreOracle.Module.Tests;

public sealed class BlockchainReadClientTests
{
    [Fact]
    public async Task GasPrice_UsesConfiguredRpcAndConvertsWeiToGwei()
    {
        var configuration = new ConfigurationBuilder().AddInMemoryCollection(new Dictionary<string, string?>
        {
            ["KoreOracle:BlockchainRpcEndpoints:ethereum"] = "https://rpc.test/"
        }).Build();
        var client = new BlockchainReadClient(new Factory(new HttpClient(new Handler("{\"jsonrpc\":\"2.0\",\"id\":1,\"result\":\"0x3b9aca00\"}"))), configuration);

        var result = await client.GetDataAsync("ethereum", "gas", CancellationToken.None);

        Assert.Equal(1m, result.Value);
        Assert.Equal("gwei", result.Unit);
        Assert.Equal("eth_gasPrice", result.AdditionalData["rpcMethod"]);
    }

    [Fact]
    public async Task MissingRpcConfiguration_FailsClosed()
    {
        var client = new BlockchainReadClient(new Factory(new HttpClient(new Handler("{}"))), new ConfigurationBuilder().Build());

        await Assert.ThrowsAsync<OracleProviderException>(() => client.GetDataAsync("ethereum", "gas", CancellationToken.None));
    }

    private sealed class Factory(HttpClient client) : IHttpClientFactory { public HttpClient CreateClient(string name) => client; }
    private sealed class Handler(string payload) : HttpMessageHandler
    {
        protected override Task<HttpResponseMessage> SendAsync(HttpRequestMessage request, CancellationToken cancellationToken) => Task.FromResult(new HttpResponseMessage(HttpStatusCode.OK) { Content = new StringContent(payload) });
    }
}