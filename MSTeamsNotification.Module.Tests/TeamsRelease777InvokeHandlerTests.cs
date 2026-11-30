using System.Net;
using System.Security.Claims;
using Common.Fabric.Security;
using Microsoft.Bot.Builder;
using Microsoft.Bot.Connector.Authentication;
using Microsoft.Bot.Schema;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging.Abstractions;
using Moq;
using MSTeamsNotification.Module.Services;
using Newtonsoft.Json.Linq;
using Xunit;

namespace MSTeamsNotification.Module.Tests;

public sealed class TeamsRelease777InvokeHandlerTests
{
    private const string Tenant = "22222222-2222-4222-8222-222222222222";
    private const string Actor = "11111111-1111-4111-8111-111111111111";

    private sealed class TestLickSigner : ILickSigner
    {
        public string Sign(string body, long ts) => $"signed:{ts}";
        public bool Verify(string body, long ts, string hexSignature) => hexSignature == Sign(body, ts);
    }

    private sealed class CaptureHandler : HttpMessageHandler
    {
        public string? Authorization { get; private set; }
        public string? Body { get; private set; }
        public string? LickSignature { get; private set; }
        public string? LickTimestamp { get; private set; }
        public string? CorrelationId { get; private set; }
        public Uri? RequestUri { get; private set; }
        protected override async Task<HttpResponseMessage> SendAsync(HttpRequestMessage request, CancellationToken cancellationToken)
        {
            RequestUri = request.RequestUri;
            Authorization = request.Headers.Authorization?.ToString();
            LickSignature = request.Headers.TryGetValues("x-lick-sig", out var sig) ? sig.Single() : null;
            LickTimestamp = request.Headers.TryGetValues("x-lick-ts", out var ts) ? ts.Single() : null;
            CorrelationId = request.Headers.TryGetValues("X-Correlation-ID", out var correlation) ? correlation.Single() : null;
            Body = await request.Content!.ReadAsStringAsync(cancellationToken);
            return new HttpResponseMessage(HttpStatusCode.OK)
            {
                Content = new StringContent("{\"statusCode\":200,\"type\":\"application/vnd.microsoft.card.adaptive\",\"value\":{\"type\":\"AdaptiveCard\"}}")
            };
        }
    }

    [Fact]
    public async Task Forwards777InvokeWithTenantBoundActorAndLickServiceAuthentication()
    {
        var config = Configuration("https://example.invalid/api/korenet/orchestrator/release777/invoke");
        using var capture = new CaptureHandler();
        var handler = CreateHandler(config, capture, out var turn);

        var response = await handler.TryHandleAsync(turn.Object, CancellationToken.None);

        Assert.NotNull(response);
        Assert.Null(capture.Authorization);
        Assert.False(string.IsNullOrWhiteSpace(capture.LickSignature));
        Assert.False(string.IsNullOrWhiteSpace(capture.LickTimestamp));
        Assert.True(Guid.TryParse(capture.CorrelationId, out _));
        var forwardedValue = JObject.Parse(capture.Body!)["value"]!;
        var data = forwardedValue["action"]!["data"]!;
        Assert.Equal(Actor, data["actorAadId"]!.Value<string>());
        Assert.Equal(Actor, forwardedValue["actorAadId"]!.Value<string>());
        Assert.Equal(capture.CorrelationId, data["correlationId"]!.Value<string>());
        Assert.Equal(capture.CorrelationId, forwardedValue["correlationId"]!.Value<string>());
        Assert.Null(data["actorGroups"]);
        Assert.Null(data["actorUpn"]);
        Assert.Null(forwardedValue["actorGroups"]);
        Assert.Null(forwardedValue["actorUpn"]);
    }

    [Theory]
    [InlineData("https://example.invalid/api/korenet/orchestrator/release777/invoke", true)]
    [InlineData("http://example.invalid/api/korenet/orchestrator/release777/invoke", false)]
    [InlineData("https://example.invalid/api/korenet/orchestrator/release777", false)]
    [InlineData("https://example.invalid/api/korenet/orchestrator/release777/invoke?to=elsewhere", false)]
    [InlineData("https://user:pass@example.invalid/api/korenet/orchestrator/release777/invoke", false)]
    public async Task SendsServiceCredentialsOnlyToTheExactRelease777Endpoint(string endpoint, bool forwarded)
    {
        var config = Configuration(endpoint);
        using var capture = new CaptureHandler();
        var handler = CreateHandler(config, capture, out var turn);

        var response = await handler.TryHandleAsync(turn.Object, CancellationToken.None);

        Assert.NotNull(response);
        var body = JObject.FromObject(response!.Body);
        Assert.Equal(forwarded ? 200 : 503, body["statusCode"]!.Value<int>());
        Assert.Equal(forwarded, capture.Body is not null);
    }

    [Fact]
    public async Task UsesRootBotTenantWhenRelease777TenantOverrideIsAbsent()
    {
        var config = Configuration("https://example.invalid/api/korenet/orchestrator/release777/invoke", useRootTenantFallback: true);
        using var capture = new CaptureHandler();
        var handler = CreateHandler(config, capture, out var turn);

        var response = await handler.TryHandleAsync(turn.Object, CancellationToken.None);

        Assert.NotNull(response);
        Assert.NotNull(capture.Body);
    }

    [Fact]
    public async Task IgnoresNon777AdaptiveCardVerbs()
    {
        var config = Configuration("https://example.invalid/api/korenet/orchestrator/release777/invoke");
        using var capture = new CaptureHandler();
        var handler = CreateHandler(config, capture, out var turn, verb: "approve");

        var response = await handler.TryHandleAsync(turn.Object, CancellationToken.None);

        Assert.Null(response);
        Assert.Null(capture.Body);
    }

    [Theory]
    [InlineData("korenet.sas.evidencepac.evaluate")]
    [InlineData("korenet.sas.evidencepac.go_live")]
    [InlineData("korenet.sas.transaction.execute")]
    [InlineData("korenet.sas.transaction.receipt")]
    public async Task ForwardsSasCardActionsThroughTheRelease777EvidenceBridge(string verb)
    {
        var config = Configuration("https://example.invalid/api/korenet/orchestrator/release777/invoke");
        using var capture = new CaptureHandler();
        var handler = CreateHandler(config, capture, out var turn, verb);

        var response = await handler.TryHandleAsync(turn.Object, CancellationToken.None);

        Assert.NotNull(response);
        Assert.NotNull(capture.Body);
        var forwarded = JObject.Parse(capture.Body!)["value"]!;
        Assert.Equal(verb, forwarded["action"]!["verb"]!.Value<string>());
        Assert.Equal(Actor, forwarded["actorAadId"]!.Value<string>());
        Assert.Equal(capture.CorrelationId, forwarded["correlationId"]!.Value<string>());
        Assert.Null(capture.Authorization);
    }

    [Theory]
    [InlineData("SOVEREIGN_PLANE_VALIDATE")]
    [InlineData("MS_APIM_PAIR")]
    [InlineData("CERTIFICATE_FACTORY_GENERATE")]
    [InlineData("BANK_GATEWAY_PROVISION")]
    [InlineData("PRODUCTION_CERTIFY")]
    public async Task ForwardsSovereignBankCardActionsToTheSovereignBankEndpoint(string verb)
    {
        var config = Configuration("https://example.invalid/api/korenet/orchestrator/release777/invoke");
        using var capture = new CaptureHandler();
        var handler = CreateHandler(config, capture, out var turn, verb);

        var response = await handler.TryHandleAsync(turn.Object, CancellationToken.None);

        Assert.NotNull(response);
        Assert.NotNull(capture.Body);
        Assert.Equal("/api/korenet/orchestrator/sovereign-bank/invoke", capture.RequestUri?.AbsolutePath);
        var forwarded = JObject.Parse(capture.Body!)["value"]!;
        Assert.Equal(verb, forwarded["action"]!["verb"]!.Value<string>());
        Assert.Equal(Actor, forwarded["actorAadId"]!.Value<string>());
        Assert.Null(capture.Authorization);
    }

    [Theory]
    [InlineData("korenet.sovereign.bank.install")]
    [InlineData("korenet.sovereign.bank.go_live")]
    public async Task ForwardsSovereignBankGoLiveVerbsToTheSovereignBankEndpoint(string verb)
    {
        var config = Configuration("https://example.invalid/api/korenet/orchestrator/release777/invoke");
        using var capture = new CaptureHandler();
        var handler = CreateHandler(config, capture, out var turn, verb);

        var response = await handler.TryHandleAsync(turn.Object, CancellationToken.None);

        Assert.NotNull(response);
        Assert.NotNull(capture.Body);
        Assert.Equal("/api/korenet/orchestrator/sovereign-bank/invoke", capture.RequestUri?.AbsolutePath);
    }

    [Fact]
    public async Task FallsBackToInvokeResponseCardWhenInPlaceRefreshFails()
    {
        var config = Configuration("https://example.invalid/api/korenet/orchestrator/sovereign-bank/invoke");
        using var capture = new CaptureHandler();
        var handler = CreateHandler(config, capture, out var turn, "SOVEREIGN_PLANE_VALIDATE", replyToId: "card-message-1");

        var response = await handler.TryHandleAsync(turn.Object, CancellationToken.None);

        Assert.NotNull(response);
        var body = JObject.FromObject(response!.Body);
        Assert.Equal(200, body["statusCode"]!.Value<int>());
        Assert.Equal("application/vnd.microsoft.card.adaptive", body["type"]!.Value<string>());
    }

    private static IConfiguration Configuration(string endpoint, bool useRootTenantFallback = false)
    {
        var values = new Dictionary<string, string?>
        {
            ["Teams:Release777:Endpoint"] = endpoint,
            ["Teams:Release777:OAuthConnectionName"] = "release777-test",
            ["Teams:SovereignBank:Endpoint"] = "https://example.invalid/api/korenet/orchestrator/sovereign-bank/invoke",
            ["Teams:SovereignBank:OAuthConnectionName"] = "release777-test",
            ["Teams:SovereignBank:TenantId"] = Tenant,
            ["LICK:HmacKey"] = Convert.ToBase64String(System.Text.Encoding.UTF8.GetBytes("test-lick-key")),
            ["Sentinel:CardAuditEnabled"] = "false"
        };
        if (useRootTenantFallback) values["MicrosoftAppTenantId"] = Tenant;
        else values["Teams:Release777:TenantId"] = Tenant;
        return new ConfigurationBuilder().AddInMemoryCollection(values).Build();
    }

    private static TeamsRelease777InvokeHandler CreateHandler(IConfiguration config, CaptureHandler capture,
        out Mock<ITurnContext<IInvokeActivity>> turn, string verb = "korenet.777.full.auto", string? replyToId = null)
    {
        var http = new HttpClient(capture);
        var clients = new Mock<IHttpClientFactory>();
        clients.Setup(factory => factory.CreateClient("TeamsRelease777")).Returns(http);
        var tokens = new Mock<UserTokenClient>(MockBehavior.Strict);
        tokens.Setup(client => client.GetUserTokenAsync("teams-user", "release777-test", "msteams", null, It.IsAny<CancellationToken>()))
            .ReturnsAsync(new TokenResponse { Token = "test-delegated-token" });
        var state = new TurnContextStateCollection();
        state.Add(BotAdapter.BotIdentityKey, new ClaimsIdentity([], "BotFramework"));
        state.Add(tokens.Object);
        var activity = new Activity { Type = "invoke", Name = "adaptiveCard/action", ChannelId = "msteams",
            ReplyToId = replyToId,
            From = new ChannelAccount { Id = "teams-user", AadObjectId = Actor },
            ChannelData = JObject.FromObject(new { tenant = new { id = Tenant } }),
            Value = JObject.FromObject(new { projectId = "korenet-777", environment = "production", operation = "validate",
                actorAadId = "forged", actorUpn = "forged", actorGroups = new[] { "forged" },
                action = new { type = "Action.Execute", verb,
                    data = new { releaseClass = "777", actorAadId = "forged", actorUpn = "forged", actorGroups = new[] { "forged" } } } }) };
        turn = new Mock<ITurnContext<IInvokeActivity>>();
        turn.SetupGet(context => context.Activity).Returns(activity);
        turn.SetupGet(context => context.TurnState).Returns(state);
        var audit = new SentinelCardAuditPublisher(config, NullLogger<SentinelCardAuditPublisher>.Instance);
        return new TeamsRelease777InvokeHandler(config, clients.Object, audit, new TestLickSigner(), NullLogger<TeamsRelease777InvokeHandler>.Instance);
    }
}
