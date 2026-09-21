using System.Threading;
using System.Threading.Tasks;
using KoreNet.API.Controllers;
using KoreNet.API.Models;
using KoreNet.API.Services;
using Microsoft.AspNetCore.Http;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging.Abstractions;
using Moq;
using Xunit;

namespace KoreNet.API.Tests;

public sealed class FnbIso20022ControllerTests
{
    [Fact]
    public async Task InboundPain002_MissingWebhookConfiguration_RejectsWithoutPersisting()
    {
        var store = new FnbIso20022AckStore();
        var controller = BuildController(store, new Dictionary<string, string?>());
        var request = Ack("missing-config-uetr");

        var result = await controller.InboundPain002(request, CancellationToken.None);

        Assert.IsType<UnauthorizedObjectResult>(result);
        Assert.False(store.TryGet(request.Uetr, out _));
    }

    [Fact]
    public async Task InboundPain002_MissingHeader_RejectsWithoutPersisting()
    {
        var store = new FnbIso20022AckStore();
        var controller = BuildController(
            store,
            new Dictionary<string, string?> { ["FnbApi:WebhookSecret"] = "configured-secret" });
        var request = Ack("missing-header-uetr");

        var result = await controller.InboundPain002(request, CancellationToken.None);

        Assert.IsType<UnauthorizedObjectResult>(result);
        Assert.False(store.TryGet(request.Uetr, out _));
    }

    [Fact]
    public async Task InboundPain002_ValidSecret_PersistsAcknowledgement()
    {
        var store = new FnbIso20022AckStore();
        var controller = BuildController(
            store,
            new Dictionary<string, string?> { ["FnbApi:WebhookSecret"] = "configured-secret" });
        controller.Request.Headers["X-FNB-Webhook-Secret"] = "configured-secret";
        var request = Ack("valid-uetr");

        var result = await controller.InboundPain002(request, CancellationToken.None);

        Assert.IsType<OkObjectResult>(result);
        Assert.True(store.TryGet(request.Uetr, out var state));
        Assert.NotNull(state?.Pain002);
    }

    private static FnbIso20022Controller BuildController(
        IFnbIso20022AckStore store,
        IDictionary<string, string?> values)
    {
        var configuration = new ConfigurationBuilder()
            .AddInMemoryCollection(values)
            .Build();
        return new FnbIso20022Controller(
            Mock.Of<IFnbIso20022OrchestrationService>(),
            store,
            NullLogger<FnbIso20022Controller>.Instance,
            configuration)
        {
            ControllerContext = new ControllerContext
            {
                HttpContext = new DefaultHttpContext(),
            },
        };
    }

    private static FnbIso20022InboundAckRequest Ack(string uetr) => new()
    {
        Uetr = uetr,
        MessageType = "pain.002.001.10",
        GroupStatus = "ACCP",
    };
}