using KoreNet.API.Services.AbnAmro;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging.Abstractions;
using Xunit;

namespace KoreNet.API.Tests;

public sealed class AbnAmroIso20022Tests
{
    [Theory]
    [InlineData(null, AbnAmroRail.Production)]
    [InlineData("production", AbnAmroRail.Production)]
    [InlineData("sandbox", AbnAmroRail.Sandbox)]
    [InlineData("SANDBOX", AbnAmroRail.Sandbox)]
    public void ParseRail_SelectsExpectedRail(string? value, AbnAmroRail expected)
    {
        Assert.Equal(expected, AbnAmroApiCredentialResolver.ParseRail(value));
    }

    [Fact]
    public void SecretNames_IsolatesProductionAndSandbox()
    {
        var production = AbnAmroApiCredentialResolver.SecretNames(AbnAmroRail.Production);
        var sandbox = AbnAmroApiCredentialResolver.SecretNames(AbnAmroRail.Sandbox);

        Assert.All(production, name => Assert.StartsWith("ABN-AMRO-", name, StringComparison.Ordinal));
        Assert.All(sandbox, name => Assert.StartsWith("ABN-AMRO-SANDBOX-", name, StringComparison.Ordinal));
        Assert.Empty(production.Intersect(sandbox, StringComparer.Ordinal));
    }

    [Fact]
    public async Task Initiate_WhenLiveGateDisabled_DoesNotTransmit()
    {
        var configuration = new ConfigurationBuilder().AddInMemoryCollection().Build();
        using var httpClient = new HttpClient(new FailIfCalledHandler());
        var service = new AbnAmroApiService(
            httpClient,
            configuration,
            new StaticCredentialProvider(),
            NullLogger<AbnAmroApiService>.Instance);

        var result = await service.InitiateAsync(new AbnAmroIso20022InitiationRequest
        {
            Uetr = Guid.NewGuid().ToString(),
            MessageId = "MSG-1",
            Iso20022Xml = "<Document />",
        });

        Assert.False(result.Success);
        Assert.False(result.Transmitted);
        Assert.Contains("disabled", result.Error, StringComparison.OrdinalIgnoreCase);
    }

    private sealed class StaticCredentialProvider : IAbnAmroCredentialProvider
    {
        public Task<AbnAmroCredentialSnapshot> GetAsync(
            AbnAmroRail rail,
            CancellationToken cancellationToken = default) =>
            Task.FromResult(new AbnAmroCredentialSnapshot(
                "client",
                "secret",
                "api-key",
                "https://api.example.invalid"));

        public Task<string[]> StoreAsync(
            AbnAmroRail rail,
            string clientId,
            string clientSecret,
            string apiKey,
            string baseUrl,
            CancellationToken cancellationToken = default) =>
            throw new NotSupportedException();

        public void Invalidate(AbnAmroRail rail)
        {
        }
    }

    private sealed class FailIfCalledHandler : HttpMessageHandler
    {
        protected override Task<HttpResponseMessage> SendAsync(
            HttpRequestMessage request,
            CancellationToken cancellationToken) =>
            throw new Xunit.Sdk.XunitException("HTTP must not be called while the live gate is disabled.");
    }
}
