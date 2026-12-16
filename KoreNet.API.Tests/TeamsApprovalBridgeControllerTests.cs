using System.Net;
using System.Security.Claims;
using System.Text;
using System.Text.Json;
using KoreNet.API.Controllers;
using KoreNet.Shared.Teams.DTOs;
using KoreNet.Shared.Teams.Interfaces;
using Microsoft.AspNetCore.Http;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using Moq;
using Xunit;

namespace KoreNet.API.Tests;

public sealed class TeamsApprovalBridgeControllerTests
{
    [Theory]
    [InlineData("Teams:ApprovalBridge:ApexServiceKey")]
    [InlineData("KORENET_SERVICE_SECRET")]
    public async Task ApexForwarding_AttachesServiceKeyToBothAuthenticationLayers(string serviceKeyConfiguration)
    {
        var handler = new RecordingHandler(new HttpResponseMessage(HttpStatusCode.OK)
        {
            Content = new StringContent("{\"processed\":true,\"status\":\"RECORDED\"}", Encoding.UTF8, "application/json"),
        });
        var actorOid = Guid.NewGuid();
        var payload = ApexInvokePayload(actorOid);
        var configuration = new ConfigurationBuilder()
            .AddInMemoryCollection(new Dictionary<string, string?>
            {
                ["Teams:ApprovalBridge:ApexDecisionEndpoint"] = "http://apex-elite-console.default.svc.cluster.local:8080/api/apex-elite/teams-cards/respond",
                [serviceKeyConfiguration] = "service-key-for-test",
            })
            .Build();
        var controller = CreateController(configuration, handler, actorOid);

        var result = await controller.InvokeAsync(payload, CancellationToken.None);

        var ok = Assert.IsType<OkObjectResult>(result);
        var responseBody = JsonSerializer.SerializeToElement(ok.Value);
        Assert.Equal(200, responseBody.GetProperty("statusCode").GetInt32());
        var headers = Assert.Single(handler.RequestHeaders);
        Assert.Equal("service-key-for-test", Assert.Single(headers["X-KoreNet-Service-Key"]));
        Assert.Equal("service-key-for-test", Assert.Single(headers["X-Kore-Service-Key"]));
        var forwardedBody = Assert.Single(handler.RequestBodies);
        using var forwardedJson = JsonDocument.Parse(forwardedBody);
        Assert.Equal("REQ-177", forwardedJson.RootElement.GetProperty("request_id").GetString());
        Assert.Equal("approve", forwardedJson.RootElement.GetProperty("action").GetString());
        Assert.Equal("operator@korenet.cloud", forwardedJson.RootElement.GetProperty("decided_by").GetString());
    }

    [Fact]
    public async Task ApexForwarding_FailsClosedWithoutServiceKeyAndDoesNotCallBackend()
    {
        var handler = new RecordingHandler(new HttpResponseMessage(HttpStatusCode.OK)
        {
            Content = new StringContent("{\"processed\":true,\"status\":\"RECORDED\"}", Encoding.UTF8, "application/json"),
        });
        var actorOid = Guid.NewGuid();
        var configuration = new ConfigurationBuilder()
            .AddInMemoryCollection(new Dictionary<string, string?>
            {
                ["Teams:ApprovalBridge:ApexDecisionEndpoint"] = "http://apex-elite-console.default.svc.cluster.local:8080/api/apex-elite/teams-cards/respond",
            })
            .Build();
        var controller = CreateController(configuration, handler, actorOid);

        var result = await controller.InvokeAsync(ApexInvokePayload(actorOid), CancellationToken.None);

        var ok = Assert.IsType<OkObjectResult>(result);
        var responseBody = JsonSerializer.SerializeToElement(ok.Value);
        Assert.Equal(502, responseBody.GetProperty("statusCode").GetInt32());
        Assert.Empty(handler.RequestHeaders);
    }

    private static TeamsApprovalBridgeController CreateController(
        IConfiguration configuration,
        RecordingHandler handler,
        Guid actorOid)
    {
        var approvals = new Mock<IApprovalService>();
        approvals.Setup(service => service.GetApprovalAsync(It.IsAny<Guid>(), It.IsAny<CancellationToken>()))
            .ReturnsAsync((TeamsApprovalDto?)null);
        var httpClientFactory = new Mock<IHttpClientFactory>();
        httpClientFactory.Setup(factory => factory.CreateClient("TeamsApprovalBridge"))
            .Returns(new HttpClient(handler));
        var controller = new TeamsApprovalBridgeController(
            approvals.Object,
            Mock.Of<ICardTokenSigner>(),
            httpClientFactory.Object,
            configuration,
            Mock.Of<ILogger<TeamsApprovalBridgeController>>());
        controller.ControllerContext = new ControllerContext
        {
            HttpContext = new DefaultHttpContext
            {
                User = new ClaimsPrincipal(new ClaimsIdentity(new[]
                {
                    new Claim("scp", "ApprovalDecision.Execute"),
                    new Claim("oid", actorOid.ToString("D")),
                    new Claim("preferred_username", "operator@korenet.cloud"),
                }, "test")),
            },
        };
        return controller;
    }

    private static JsonElement ApexInvokePayload(Guid actorOid) => JsonSerializer.SerializeToElement(new
    {
        value = new
        {
            action = new
            {
                type = "Action.Execute",
                verb = "approve",
                data = new
                {
                    action = "approve",
                    approvalId = Guid.NewGuid().ToString("D"),
                    correlationId = Guid.NewGuid().ToString("D"),
                    actorAadId = actorOid.ToString("D"),
                    request_id = "REQ-177",
                },
            },
        },
    });

    private sealed class RecordingHandler(HttpResponseMessage response) : HttpMessageHandler
    {
        public List<Dictionary<string, string[]>> RequestHeaders { get; } = [];

        public List<string> RequestBodies { get; } = [];

        protected override async Task<HttpResponseMessage> SendAsync(HttpRequestMessage request, CancellationToken cancellationToken)
        {
            RequestHeaders.Add(request.Headers.ToDictionary(header => header.Key, header => header.Value.ToArray()));
            RequestBodies.Add(request.Content is null ? string.Empty : await request.Content.ReadAsStringAsync(cancellationToken));
            return response;
        }
    }
}
