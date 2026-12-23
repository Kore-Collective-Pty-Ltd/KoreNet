using System.Net;
using System.Text.Json;
using Azure.Core;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging.Abstractions;
using MSTeamsNotification.Module.Services;
using Xunit;

namespace MSTeamsNotification.Module.Tests;

public sealed class GraphTeamsChannelNotifierTests
{
    [Fact]
    public async Task SendAdaptiveCard_UsesGraphChannelMessageContractAndReturnsDeliveryReceipt()
    {
        var handler = new RecordingHandler(
            HttpStatusCode.Created,
            "{\"id\":\"1700000000001\",\"createdDateTime\":\"2026-10-02T10:00:00Z\",\"webUrl\":\"https://teams.microsoft.com/l/message/1\"}",
            ("request-id", "graph-request-1"));
        var notifier = CreateNotifier(handler);

        var result = await notifier.SendAdaptiveCardToChannelAsync(
            "team-id",
            "19:payment-errors@thread.tacv2",
            new { type = "AdaptiveCard", version = "1.5", body = Array.Empty<object>() },
            "payment incident",
            "corr-graph-1");

        Assert.True(result.Sent);
        Assert.Equal("MicrosoftGraph", result.DeliveryProvider);
        Assert.Equal("1700000000001", result.DeliveryReceiptId);
        Assert.Equal("GRAPH_ACCEPTED", result.DeliveryReceiptStatus);
        Assert.Equal("2026-10-02T10:00:00Z", result.DeliveryReceiptTimestampUtc);
        Assert.Equal("https://teams.microsoft.com/l/message/1", result.DeliveryReceiptWebUrl);
        Assert.Equal("graph-request-1", result.DeliveryRequestId);
        Assert.Equal(
            "https://graph.microsoft.com/v1.0/teams/team-id/channels/19%3Apayment-errors%40thread.tacv2/messages",
            handler.Request!.RequestUri!.AbsoluteUri);
        Assert.Equal("Bearer", handler.Request.Headers.Authorization!.Scheme);
        Assert.Equal("corr-graph-1", handler.Request.Headers.GetValues("client-request-id").Single());

        using var payload = JsonDocument.Parse(handler.Body!);
        var attachment = payload.RootElement.GetProperty("attachments")[0];
        Assert.Equal("application/vnd.microsoft.card.adaptive", attachment.GetProperty("contentType").GetString());
        Assert.Equal(JsonValueKind.String, attachment.GetProperty("content").ValueKind);
        Assert.Contains("AdaptiveCard", attachment.GetProperty("content").GetString());
        var attachmentId = attachment.GetProperty("id").GetString();
        Assert.Contains($"<attachment id=\"{attachmentId}\"></attachment>", payload.RootElement.GetProperty("body").GetProperty("content").GetString());
    }

    [Fact]
    public async Task SendAdaptiveCard_TwoHundredWithoutGraphMessageIdIsUnverifiedFailure()
    {
        var handler = new RecordingHandler(HttpStatusCode.Created, "{}");
        var notifier = CreateNotifier(handler);

        var result = await notifier.SendAdaptiveCardToChannelAsync(
            "team-id",
            "19:settlement-errors@thread.tacv2",
            new { type = "AdaptiveCard", version = "1.5", body = Array.Empty<object>() },
            "settlement incident",
            "corr-graph-2");

        Assert.False(result.Sent);
        Assert.Contains("delivery receipt id", result.Detail, StringComparison.OrdinalIgnoreCase);
    }

    private static GraphTeamsChannelNotifier CreateNotifier(RecordingHandler handler)
    {
        var configuration = new ConfigurationBuilder()
            .AddInMemoryCollection(new Dictionary<string, string?>
            {
                ["TeamsEventBus:GraphClientId"] = "00000000-0000-0000-0000-000000000001",
                ["TeamsEventBus:GraphClientSecret"] = "test-password",
                ["TeamsEventBus:GraphTenantId"] = "00000000-0000-0000-0000-000000000002",
            })
            .Build();
        return new GraphTeamsChannelNotifier(
            new HttpClient(handler),
            configuration,
            NullLogger<GraphTeamsChannelNotifier>.Instance,
            tokenCredential: new StubTokenCredential());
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
        private readonly HttpStatusCode _status;
        private readonly string _body;
        private readonly (string Name, string Value)? _header;

        public RecordingHandler(HttpStatusCode status, string body, (string Name, string Value)? header = null)
        {
            _status = status;
            _body = body;
            _header = header;
        }

        public HttpRequestMessage? Request { get; private set; }
        public string? Body { get; private set; }

        protected override async Task<HttpResponseMessage> SendAsync(
            HttpRequestMessage request,
            CancellationToken cancellationToken)
        {
            Request = request;
            Body = await request.Content!.ReadAsStringAsync(cancellationToken);
            var response = new HttpResponseMessage(_status)
            {
                Content = new StringContent(_body),
            };
            if (_header.HasValue)
            {
                response.Headers.TryAddWithoutValidation(_header.Value.Name, _header.Value.Value);
            }
            return response;
        }
    }
}
