using System.Net;
using System.Text.Json;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using MessagingRail.Adapters.Module.Abstractions;
using MessagingRail.Adapters.Module.Adapters;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging.Abstractions;
using Xunit;

namespace MessagingRail.Adapters.Module.Tests;

public sealed class AdapterReadTests
{
    private const string Uetr = "23841fca-d342-43d6-ad64-efbc0816bfce";
    private sealed class Handler(HttpStatusCode status, string body) : HttpMessageHandler
    {
        protected override Task<HttpResponseMessage> SendAsync(HttpRequestMessage request, CancellationToken cancellationToken)
        {
            Assert.Equal(HttpMethod.Get, request.Method);
            return Task.FromResult(new HttpResponseMessage(status) { Content = new StringContent(body) });
        }
    }

    private sealed class Audit : IAuditTrail
    {
        public Task LogAsync(string action, object data) => Task.CompletedTask;
        public Task LogAsync(AuditEntry entry) => Task.CompletedTask;
        public Task LogSecurityEventAsync(string eventType, string userId, object details) => Task.CompletedTask;
        public Task LogVaultOperationAsync(string vaultId, string operation, object details) => Task.CompletedTask;
        public Task LogComplianceEventAsync(string complianceType, object data) => Task.CompletedTask;
    }

    private sealed class Signer : ILickSigner
    {
        public string Sign(string body, long timestamp) => throw new InvalidOperationException("Read test must not sign");
        public bool Verify(string body, long timestamp, string signature) => throw new InvalidOperationException("Read test must not verify");
    }

    private static IMessagingRailAdapter Adapter(bool pasa, HttpClient client)
    {
        var config = new ConfigurationBuilder().AddInMemoryCollection(new Dictionary<string, string?>
        {
            ["MessagingRails:PASA:GatewayUrl"] = "https://gateway.example.test/PASA",
            ["MessagingRails:RTGS:GatewayUrl"] = "https://gateway.example.test/RTGS",
        }).Build();
        return pasa ? new PASAAdapter(NullLogger<PASAAdapter>.Instance, new Audit(), new Signer(), client, config)
            : new RTGSAdapter(NullLogger<RTGSAdapter>.Instance, new Audit(), new Signer(), client, config);
    }

    [Theory]
    [InlineData(true, HttpStatusCode.Unauthorized)]
    [InlineData(false, HttpStatusCode.Unauthorized)]
    [InlineData(true, HttpStatusCode.ServiceUnavailable)]
    [InlineData(false, HttpStatusCode.ServiceUnavailable)]
    public async Task ReadErrorsReachCaller(bool pasa, HttpStatusCode status)
    {
        using var client = new HttpClient(new Handler(status, "{}"));
        var adapter = Adapter(pasa, client);
        await Assert.ThrowsAsync<HttpRequestException>(() => adapter.QueryMessagesAsync(new RailMessageQuery()));
        await Assert.ThrowsAsync<HttpRequestException>(() => adapter.CorrelateByUetrAsync(Uetr));
    }

    [Theory]
    [InlineData(true)]
    [InlineData(false)]
    public async Task EmptyListsRemainValidButNullDoesNot(bool pasa)
    {
        using var emptyClient = new HttpClient(new Handler(HttpStatusCode.OK, "[]"));
        Assert.Empty(await Adapter(pasa, emptyClient).QueryMessagesAsync(new RailMessageQuery()));
        using var nullClient = new HttpClient(new Handler(HttpStatusCode.OK, "null"));
        await Assert.ThrowsAsync<JsonException>(() => Adapter(pasa, nullClient).QueryMessagesAsync(new RailMessageQuery()));
    }

    [Theory]
    [InlineData(true)]
    [InlineData(false)]
    public async Task ExplicitNotFoundRemainsValid(bool pasa)
    {
        using var client = new HttpClient(new Handler(HttpStatusCode.OK, JsonSerializer.Serialize(new { found = false, uetr = Uetr, messages = Array.Empty<object>() })));
        var result = await Adapter(pasa, client).CorrelateByUetrAsync(Uetr);
        Assert.False(result.Found);
        Assert.Empty(result.Messages);
    }

    [Theory]
    [InlineData(true, "null")]
    [InlineData(false, "null")]
    [InlineData(true, "{}")]
    [InlineData(false, "{}")]
    [InlineData(true, "{\"found\":true,\"uetr\":\"23841fca-d342-43d6-ad64-efbc0816bfce\",\"messages\":[]}")]
    [InlineData(false, "{\"found\":true,\"uetr\":\"23841fca-d342-43d6-ad64-efbc0816bfce\",\"messages\":[]}")]
    public async Task IncompleteCorrelationIsNotReportedAsAbsence(bool pasa, string body)
    {
        using var client = new HttpClient(new Handler(HttpStatusCode.OK, body));
        await Assert.ThrowsAsync<JsonException>(() => Adapter(pasa, client).CorrelateByUetrAsync(Uetr));
    }
}