using System.Net;
using System.Text.Json;
using Azure.Core;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging.Abstractions;
using MSTeamsNotification.Module.Services;
using Xunit;

namespace MSTeamsNotification.Module.Tests;

public sealed class KoreOpsCommsNotifierTests
{
    [Fact]
    public async Task SendAdaptiveCard_UsesBotConnectorActivityContract()
    {
        var handler = new RecordingHandler();
        var configuration = new ConfigurationBuilder()
            .AddInMemoryCollection(new Dictionary<string, string?>
            {
                ["TeamsEventBus:BotAppId"] = "00000000-0000-0000-0000-000000000001",
                ["TeamsEventBus:BotAppPassword"] = "test-password",
                ["TeamsEventBus:BotTenantId"] = "00000000-0000-0000-0000-000000000002",
                ["TeamsEventBus:BotServiceUrl"] = "https://smba.trafficmanager.net/amer/",
            })
            .Build();
        var notifier = new KoreOpsCommsNotifier(
            new HttpClient(handler),
            configuration,
            NullLogger<KoreOpsCommsNotifier>.Instance,
            tokenCredential: new StubTokenCredential());

        var result = await notifier.SendAdaptiveCardToChannelAsync(
            "team-id",
            "19:channel@thread.tacv2",
            new { type = "AdaptiveCard", version = "1.5", body = Array.Empty<object>() },
            "summary",
            "corr-1");

        Assert.True(result.Sent);
        Assert.Equal(HttpStatusCode.Created, handler.Request!.Method == HttpMethod.Post
            ? handler.ResponseStatus
            : HttpStatusCode.BadRequest);
        Assert.Equal(
            "https://smba.trafficmanager.net/amer/v3/conversations/19%3Achannel%40thread.tacv2/activities",
            handler.Request.RequestUri!.AbsoluteUri);
        Assert.Equal("Bearer", handler.Request.Headers.Authorization!.Scheme);
        Assert.Equal("corr-1", handler.Request.Headers.GetValues("client-request-id").Single());

        using var payload = JsonDocument.Parse(handler.Body!);
        Assert.Equal("message", payload.RootElement.GetProperty("type").GetString());
        Assert.Equal("msteams", payload.RootElement.GetProperty("channelId").GetString());
        Assert.Equal(
            "00000000-0000-0000-0000-000000000002",
            payload.RootElement.GetProperty("conversation").GetProperty("tenantId").GetString());
        Assert.Equal(
            "AdaptiveCard",
            payload.RootElement.GetProperty("attachments")[0].GetProperty("content").GetProperty("type").GetString());
    }

    private sealed class StubTokenCredential : TokenCredential
    {
        public override AccessToken GetToken(TokenRequestContext requestContext, CancellationToken cancellationToken) =>
            new("test-token", DateTimeOffset.UtcNow.AddMinutes(5));

        public override ValueTask<AccessToken> GetTokenAsync(
            TokenRequestContext requestContext,
            CancellationToken cancellationToken) =>
            ValueTask.FromResult(GetToken(requestContext, cancellationToken));
    }

    private sealed class RecordingHandler : HttpMessageHandler
    {
        public HttpRequestMessage? Request { get; private set; }
        public string? Body { get; private set; }
        public HttpStatusCode ResponseStatus { get; } = HttpStatusCode.Created;

        protected override async Task<HttpResponseMessage> SendAsync(
            HttpRequestMessage request,
            CancellationToken cancellationToken)
        {
            Request = request;
            Body = await request.Content!.ReadAsStringAsync(cancellationToken);
            return new HttpResponseMessage(ResponseStatus)
            {
                Content = new StringContent("{\"id\":\"activity-1\"}"),
            };
        }
    }
}