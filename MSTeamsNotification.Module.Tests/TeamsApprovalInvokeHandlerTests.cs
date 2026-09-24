using System.Net;
using System.Security.Claims;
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

public sealed class TeamsApprovalInvokeHandlerTests
{
    private const string Tenant = "22222222-2222-4222-8222-222222222222";
    private const string Actor = "11111111-1111-4111-8111-111111111111";
    private sealed class CaptureHandler : HttpMessageHandler
    {
        public string? Authorization { get; private set; }
        public string? Body { get; private set; }
        public HttpStatusCode Status { get; init; } = HttpStatusCode.OK;
        public string Response { get; init; } =
            "{\"statusCode\":200,\"type\":\"application/vnd.microsoft.card.adaptive\",\"value\":{\"type\":\"AdaptiveCard\"}}";
        public Exception? Throws { get; init; }
        protected override async Task<HttpResponseMessage> SendAsync(HttpRequestMessage request, CancellationToken cancellationToken)
        {
            Authorization = request.Headers.Authorization?.ToString();
            Body = await request.Content!.ReadAsStringAsync(cancellationToken);
            if (Throws is not null) throw Throws;
            return new HttpResponseMessage(Status) { Content = new StringContent(Response) };
        }
    }

    [Theory]
    [InlineData(true, Tenant, true, true)]
    [InlineData(false, Tenant, true, false)]
    [InlineData(true, Actor, true, false)]
    [InlineData(true, Tenant, false, false)]
    public async Task ForwardsOnlyAuthenticatedTenantActivityWithBrokeredUserToken(bool authenticated, string actualTenant, bool hasToken, bool forwarded)
    {
        var config = new ConfigurationBuilder().AddInMemoryCollection(new Dictionary<string, string?>
        {
            ["Teams:ApprovalBridge:TenantId"] = Tenant,
            ["Teams:ApprovalBridge:Endpoint"] = "https://example.invalid/api/teams/approval-bridge/invoke",
            ["Teams:ApprovalBridge:OAuthConnectionName"] = "approval-test",
            ["Sentinel:CardAuditEnabled"] = "false"
        }).Build();
        using var capture = new CaptureHandler();
        using var http = new HttpClient(capture);
        var clients = new Mock<IHttpClientFactory>();
        clients.Setup(factory => factory.CreateClient("TeamsApprovalBridge")).Returns(http);
        var tokens = new Mock<UserTokenClient>(MockBehavior.Strict);
        tokens.Setup(client => client.GetUserTokenAsync("teams-user", "approval-test", "msteams", null, It.IsAny<CancellationToken>()))
            .ReturnsAsync(new TokenResponse { Token = hasToken ? "test-delegated-token" : null });
        tokens.Setup(client => client.GetSignInResourceAsync("approval-test", It.IsAny<Activity>(), null, It.IsAny<CancellationToken>()))
            .ReturnsAsync(new SignInResource { SignInLink = "https://example.invalid/sign-in" });
        var state = new TurnContextStateCollection();
        state.Add(BotAdapter.BotIdentityKey, new ClaimsIdentity([], authenticated ? "BotFramework" : null));
        state.Add(tokens.Object);
        var activity = new Activity { Type = "invoke", Name = "adaptiveCard/action", ChannelId = "msteams",
            From = new ChannelAccount { Id = "teams-user", AadObjectId = Actor },
            ChannelData = JObject.FromObject(new { tenant = new { id = actualTenant } }),
            Value = JObject.FromObject(new { action = new { type = "Action.Execute", verb = "approve",
                data = new { action = "approve", approvalId = Guid.NewGuid().ToString(), correlationId = Guid.NewGuid().ToString(),
                    actorAadId = "forged", actorGroups = new[] { "forged" }, cardToken = "test-card" } } }) };
        var turn = new Mock<ITurnContext<IInvokeActivity>>();
        turn.SetupGet(context => context.Activity).Returns(activity);
        turn.SetupGet(context => context.TurnState).Returns(state);
        await using var audit = new SentinelCardAuditPublisher(config, NullLogger<SentinelCardAuditPublisher>.Instance);
        var handler = new TeamsApprovalInvokeHandler(config, clients.Object, audit, NullLogger<TeamsApprovalInvokeHandler>.Instance);

        var response = await handler.TryHandleAsync(turn.Object, CancellationToken.None);

        Assert.NotNull(response);
        if (forwarded)
        {
            Assert.Equal("Bearer test-delegated-token", capture.Authorization);
            var data = JObject.Parse(capture.Body!)["value"]!["action"]!["data"]!;
            Assert.Equal(Actor, data["actorAadId"]!.Value<string>());
            Assert.Null(data["actorGroups"]);
        }
        else
        {
            Assert.Null(capture.Body);
            if (!hasToken)
            {
                var body = JObject.FromObject(response!.Body);
                Assert.Equal(401, body["statusCode"]!.Value<int>());
                Assert.Equal("application/vnd.microsoft.activity.loginRequest", body["type"]!.Value<string>());
            }
            else tokens.VerifyNoOtherCalls();
        }
    }

    // The bridge endpoint is the only thing deciding where a delegated approver token is
    // sent, so a loose value here would hand it to whatever else answers that host.
    [Theory]
    [InlineData("https://example.invalid/api/teams/approval-bridge/invoke", "approval-test", true)]
    [InlineData("http://example.invalid/api/teams/approval-bridge/invoke", "approval-test", false)]
    [InlineData("https://example.invalid/api/teams/approval-bridge", "approval-test", false)]
    [InlineData("https://example.invalid/api/teams/approval-bridge/invoke?to=elsewhere", "approval-test", false)]
    [InlineData("https://example.invalid/api/teams/approval-bridge/invoke#fragment", "approval-test", false)]
    [InlineData("https://user:pass@example.invalid/api/teams/approval-bridge/invoke", "approval-test", false)]
    [InlineData("https://example.invalid/api/teams/approval-bridge/invoke/", "approval-test", false)]
    [InlineData("/api/teams/approval-bridge/invoke", "approval-test", false)]
    [InlineData(null, "approval-test", false)]
    [InlineData("https://example.invalid/api/teams/approval-bridge/invoke", null, false)]
    public async Task RefusesToSendTheDelegatedTokenAnywhereButTheExactBridgeEndpoint(
        string? endpoint, string? connection, bool forwarded)
    {
        var config = new ConfigurationBuilder().AddInMemoryCollection(new Dictionary<string, string?>
        {
            ["Teams:ApprovalBridge:TenantId"] = Tenant,
            ["Teams:ApprovalBridge:Endpoint"] = endpoint,
            ["Teams:ApprovalBridge:OAuthConnectionName"] = connection,
            ["Sentinel:CardAuditEnabled"] = "false"
        }).Build();
        using var capture = new CaptureHandler();
        using var http = new HttpClient(capture);
        var clients = new Mock<IHttpClientFactory>();
        clients.Setup(factory => factory.CreateClient("TeamsApprovalBridge")).Returns(http);
        var tokens = new Mock<UserTokenClient>(MockBehavior.Strict);
        tokens.Setup(client => client.GetUserTokenAsync("teams-user", "approval-test", "msteams", null, It.IsAny<CancellationToken>()))
            .ReturnsAsync(new TokenResponse { Token = "test-delegated-token" });
        var state = new TurnContextStateCollection();
        state.Add(BotAdapter.BotIdentityKey, new ClaimsIdentity([], "BotFramework"));
        state.Add(tokens.Object);
        var activity = new Activity { Type = "invoke", Name = "adaptiveCard/action", ChannelId = "msteams",
            From = new ChannelAccount { Id = "teams-user", AadObjectId = Actor },
            ChannelData = JObject.FromObject(new { tenant = new { id = Tenant } }),
            Value = JObject.FromObject(new { action = new { type = "Action.Execute", verb = "approve",
                data = new { action = "approve", approvalId = Guid.NewGuid().ToString(),
                    correlationId = Guid.NewGuid().ToString(), cardToken = "test-card" } } }) };
        var turn = new Mock<ITurnContext<IInvokeActivity>>();
        turn.SetupGet(context => context.Activity).Returns(activity);
        turn.SetupGet(context => context.TurnState).Returns(state);
        await using var audit = new SentinelCardAuditPublisher(config, NullLogger<SentinelCardAuditPublisher>.Instance);
        var handler = new TeamsApprovalInvokeHandler(config, clients.Object, audit, NullLogger<TeamsApprovalInvokeHandler>.Instance);

        var response = await handler.TryHandleAsync(turn.Object, CancellationToken.None);

        Assert.NotNull(response);
        var body = JObject.FromObject(response!.Body);
        if (forwarded)
        {
            Assert.Equal(200, body["statusCode"]!.Value<int>());
            Assert.Equal("Bearer test-delegated-token", capture.Authorization);
        }
        else
        {
            Assert.Equal(503, body["statusCode"]!.Value<int>());
            Assert.Null(capture.Body);
            tokens.VerifyNoOtherCalls();
        }
    }

    // A decision whose outcome is unknown must not be reported as a clean failure: the
    // request already left, so the operator has to reconcile rather than simply retry.
    [Theory]
    [InlineData(403, "{\"statusCode\":403,\"type\":\"x\"}", false, 403, "Approval service rejected the request")]
    [InlineData(200, "{\"type\":\"x\"}", false, 502, "Invalid approval service response")]
    [InlineData(200, "{\"statusCode\":\"200\",\"type\":\"x\"}", false, 502, "Invalid approval service response")]
    [InlineData(200, "", true, 502, "Approval response is unknown; inspect the stored decision before retrying")]
    public async Task ReportsDownstreamFailuresWithoutClaimingTheDecisionLanded(
        int downstreamStatus, string responseBody, bool throws, int expectedStatus, string expectedMessage)
    {
        var config = new ConfigurationBuilder().AddInMemoryCollection(new Dictionary<string, string?>
        {
            ["Teams:ApprovalBridge:TenantId"] = Tenant,
            ["Teams:ApprovalBridge:Endpoint"] = "https://example.invalid/api/teams/approval-bridge/invoke",
            ["Teams:ApprovalBridge:OAuthConnectionName"] = "approval-test",
            ["Sentinel:CardAuditEnabled"] = "false"
        }).Build();
        using var capture = new CaptureHandler
        {
            Status = (HttpStatusCode)downstreamStatus,
            Response = responseBody,
            Throws = throws ? new HttpRequestException("connection reset") : null
        };
        using var http = new HttpClient(capture);
        var clients = new Mock<IHttpClientFactory>();
        clients.Setup(factory => factory.CreateClient("TeamsApprovalBridge")).Returns(http);
        var tokens = new Mock<UserTokenClient>(MockBehavior.Strict);
        tokens.Setup(client => client.GetUserTokenAsync("teams-user", "approval-test", "msteams", null, It.IsAny<CancellationToken>()))
            .ReturnsAsync(new TokenResponse { Token = "test-delegated-token" });
        var state = new TurnContextStateCollection();
        state.Add(BotAdapter.BotIdentityKey, new ClaimsIdentity([], "BotFramework"));
        state.Add(tokens.Object);
        var activity = new Activity { Type = "invoke", Name = "adaptiveCard/action", ChannelId = "msteams",
            From = new ChannelAccount { Id = "teams-user", AadObjectId = Actor },
            ChannelData = JObject.FromObject(new { tenant = new { id = Tenant } }),
            Value = JObject.FromObject(new { action = new { type = "Action.Execute", verb = "approve",
                data = new { action = "approve", approvalId = Guid.NewGuid().ToString(),
                    correlationId = Guid.NewGuid().ToString(), cardToken = "test-card" } } }) };
        var turn = new Mock<ITurnContext<IInvokeActivity>>();
        turn.SetupGet(context => context.Activity).Returns(activity);
        turn.SetupGet(context => context.TurnState).Returns(state);
        await using var audit = new SentinelCardAuditPublisher(config, NullLogger<SentinelCardAuditPublisher>.Instance);
        var handler = new TeamsApprovalInvokeHandler(config, clients.Object, audit, NullLogger<TeamsApprovalInvokeHandler>.Instance);

        var response = await handler.TryHandleAsync(turn.Object, CancellationToken.None);

        Assert.NotNull(response);
        Assert.Equal(200, response!.Status);
        var body = JObject.FromObject(response.Body);
        Assert.Equal(expectedStatus, body["statusCode"]!.Value<int>());
        Assert.Equal("application/vnd.microsoft.error", body["type"]!.Value<string>());
        Assert.Equal(expectedMessage, body["value"]!["message"]!.Value<string>());
        Assert.NotNull(capture.Body);
    }
}