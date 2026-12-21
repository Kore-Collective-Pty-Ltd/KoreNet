using System.Net;
using KoreNet.API.Controllers;
using Microsoft.AspNetCore.Http;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging.Abstractions;
using Xunit;

namespace KoreNet.API.Tests;

public sealed class WatchdogControllerTests
{
    [Fact]
    public async Task GetMonitoredServices_ForwardsBearerToRealWatchdogService()
    {
        HttpRequestMessage? captured = null;
        var handler = new RecordingHandler(request =>
        {
            captured = request;
            return new HttpResponseMessage(HttpStatusCode.OK)
            {
                Content = new StringContent("[]"),
            };
        });
        var controller = new WatchdogController(
            NullLogger<WatchdogController>.Instance,
            new StubHttpClientFactory(new HttpClient(handler)))
        {
            ControllerContext = new ControllerContext { HttpContext = new DefaultHttpContext() },
        };
        controller.Request.Headers.Authorization = "Bearer signed-observer-token";

        var result = await controller.GetMonitoredServices();

        var status = Assert.IsType<ObjectResult>(result);
        Assert.Equal(StatusCodes.Status200OK, status.StatusCode);
        Assert.NotNull(captured);
        Assert.Equal(
            "http://korenet-akskoreneet-watchdog.korenet.svc.cluster.local:8080/api/v1/watchdog/services",
            captured.RequestUri?.ToString());
        Assert.Equal("Bearer", captured.Headers.Authorization?.Scheme);
        Assert.Equal("signed-observer-token", captured.Headers.Authorization?.Parameter);
    }

    [Theory]
    [InlineData(HttpStatusCode.Unauthorized, 401)]
    [InlineData(HttpStatusCode.NotFound, 404)]
    public async Task EmptyUpstreamBody_PreservesUpstreamStatus_InsteadOfMasking502(
        HttpStatusCode upstream, int expected)
    {
        var controller = BuildController(_ => new HttpResponseMessage(upstream)
        {
            Content = new StringContent(string.Empty),
        });

        var result = await controller.GetMonitoredServices();

        var status = Assert.IsType<ObjectResult>(result);
        Assert.Equal(expected, status.StatusCode);
    }

    [Fact]
    public async Task NonJsonUpstreamBody_PreservesUpstreamStatus()
    {
        var controller = BuildController(_ => new HttpResponseMessage(HttpStatusCode.BadGateway)
        {
            Content = new StringContent("<html>gateway error</html>"),
        });

        var result = await controller.GetMonitoredServices();

        var status = Assert.IsType<ObjectResult>(result);
        Assert.Equal(StatusCodes.Status502BadGateway, status.StatusCode);
    }

    [Fact]
    public async Task TransportFailure_StillReportsBadGateway()
    {
        var controller = BuildController(_ => throw new HttpRequestException("connection refused"));

        var result = await controller.GetMonitoredServices();

        var status = Assert.IsType<ObjectResult>(result);
        Assert.Equal(StatusCodes.Status502BadGateway, status.StatusCode);
    }

    private static WatchdogController BuildController(
        Func<HttpRequestMessage, HttpResponseMessage> respond) =>
        new(
            NullLogger<WatchdogController>.Instance,
            new StubHttpClientFactory(new HttpClient(new RecordingHandler(respond))))
        {
            ControllerContext = new ControllerContext { HttpContext = new DefaultHttpContext() },
        };

    private sealed class StubHttpClientFactory(HttpClient client) : IHttpClientFactory
    {
        public HttpClient CreateClient(string name) => client;
    }

    private sealed class RecordingHandler(
        Func<HttpRequestMessage, HttpResponseMessage> respond) : HttpMessageHandler
    {
        protected override Task<HttpResponseMessage> SendAsync(
            HttpRequestMessage request,
            CancellationToken cancellationToken) => Task.FromResult(respond(request));
    }
}