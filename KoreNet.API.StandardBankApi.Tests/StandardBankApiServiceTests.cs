using System.Net;
using KoreNet.API.Models;
using KoreNet.API.Services;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging.Abstractions;
using Xunit;

namespace KoreNet.API.StandardBankApi.Tests;

public sealed class StandardBankApiServiceTests
{
    [Fact]
    public void Service_ImplementsEveryInterfaceMethod()
    {
        var map = typeof(StandardBankApiService).GetInterfaceMap(typeof(IStandardBankApiService));
        Assert.Equal(typeof(IStandardBankApiService).GetMethods().Length, map.TargetMethods.Length);
        Assert.All(map.TargetMethods, method => Assert.False(method.IsAbstract));
    }

    [Theory]
    [InlineData(StandardBankRail.Production)]
    [InlineData(StandardBankRail.Sandbox)]
    public async Task SubmitH2H_RejectsNonH2HRailWithoutNetworkCall(StandardBankRail rail)
    {
        var handler = new CountingHandler();
        var service = CreateService(handler);
        var request = new StandardBankIso20022InitiationRequest
        {
            Uetr = "11111111-1111-4111-8111-111111111111"
        };

        var result = await service.SubmitH2HPain001Async(request, rail);

        Assert.False(result.Success);
        Assert.Contains("requires the H2H rail", result.Error, StringComparison.Ordinal);
        Assert.Equal(0, handler.CallCount);
    }

    [Theory]
    [InlineData(StandardBankRail.Production)]
    [InlineData(StandardBankRail.Sandbox)]
    public async Task PollH2H_RejectsNonH2HRailWithoutNetworkCall(StandardBankRail rail)
    {
        var handler = new CountingHandler();
        var service = CreateService(handler);

        var result = await service.PollH2HStatusesAsync(
            "11111111-1111-4111-8111-111111111111",
            null,
            rail);

        Assert.Empty(result);
        Assert.Equal(0, handler.CallCount);
    }

    private static StandardBankApiService CreateService(CountingHandler handler)
    {
        var configuration = new ConfigurationBuilder()
            .AddInMemoryCollection(new Dictionary<string, string?>
            {
                ["StandardBankApi:BaseUrl"] = "https://standardbank.test"
            })
            .Build();
        return new StandardBankApiService(
            new HttpClient(handler),
            configuration,
            NullLogger<StandardBankApiService>.Instance);
    }

    private sealed class CountingHandler : HttpMessageHandler
    {
        public int CallCount { get; private set; }

        protected override Task<HttpResponseMessage> SendAsync(
            HttpRequestMessage request,
            CancellationToken cancellationToken)
        {
            CallCount++;
            return Task.FromResult(new HttpResponseMessage(HttpStatusCode.InternalServerError));
        }
    }
}
