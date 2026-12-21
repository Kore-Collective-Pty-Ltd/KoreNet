using System.Net;
using KoreNet.API.Middleware;
using KoreNet.API.Messaging;
using Microsoft.AspNetCore.Http;
using Microsoft.Extensions.Logging.Abstractions;
using Moq;
using Xunit;

namespace KoreNet.API.Tests;

public sealed class OpenApiDocumentMiddlewareTests
{
    private const string Schema = "{\"openapi\":\"3.1.0\",\"info\":{\"title\":\"Test API\",\"version\":\"1\"},\"paths\":{}}";

    [Theory]
    [InlineData("GET", "/openapi.json", false)]
    [InlineData("GET", "/OPENAPI.JSON", false)]
    [InlineData("POST", "/openapi.json", true)]
    [InlineData("DELETE", "/openapi.json", true)]
    [InlineData("GET", "/openapi.json/private", true)]
    [InlineData("GET", "/api/payments", true)]
    public async Task OnlyExactGetDocumentationRouteIsHandled(string method, string path, bool expectedNext)
    {
        var calledNext = false;
        var handler = new ResponseHandler(HttpStatusCode.OK, Schema);
        using var client = new HttpClient(handler);
        var factory = new Mock<IHttpClientFactory>();
        factory.Setup(value => value.CreateClient(It.IsAny<string>())).Returns(client);
        var context = CreateContext(method, path);
        var middleware = new OpenApiDocumentMiddleware(_ => { calledNext = true; return Task.CompletedTask; },
            "https://upstream.example", NullLogger<OpenApiDocumentMiddleware>.Instance);
        await middleware.InvokeAsync(context, factory.Object, Mock.Of<IEventPublisher>());
        Assert.Equal(expectedNext, calledNext);
        Assert.Equal(expectedNext ? 0 : 1, handler.Calls);
        if (!expectedNext)
        {
            Assert.Equal(200, context.Response.StatusCode);
            Assert.Equal(Schema, await ReadBody(context));
            Assert.Equal("/openapi.json", handler.LastUri?.AbsolutePath);
        }
    }

    [Theory]
    [InlineData(403, "denied")]
    [InlineData(500, "failed")]
    [InlineData(200, "<html>login</html>")]
    [InlineData(200, "{\"error\":\"not a schema\"}")]
    [InlineData(200, "{\"openapi\":true,\"info\":{},\"paths\":{}}")]
    [InlineData(200, "[]")]
    public async Task InvalidUpstreamReturns502WithoutAuthFallthrough(int status, string body)
    {
        using var client = new HttpClient(new ResponseHandler((HttpStatusCode)status, body));
        var factory = new Mock<IHttpClientFactory>();
        factory.Setup(value => value.CreateClient(It.IsAny<string>())).Returns(client);
        var context = CreateContext("GET", "/openapi.json");
        context.TraceIdentifier = "test-correlation";
        var middleware = new OpenApiDocumentMiddleware(_ => throw new InvalidOperationException("Must not fall through"),
            "https://upstream.example", NullLogger<OpenApiDocumentMiddleware>.Instance);
        var events = new Mock<IEventPublisher>();
        events.Setup(value => value.PublishAsync(It.IsAny<string>(), It.IsAny<object>(), It.IsAny<CancellationToken>())).Returns(Task.CompletedTask);
        await middleware.InvokeAsync(context, factory.Object, events.Object);
        events.Verify(value => value.PublishAsync("korenet-infrastructure-errors", It.IsAny<object>(), It.IsAny<CancellationToken>()), Times.Once);
        Assert.Equal(502, context.Response.StatusCode);
        Assert.Contains("test-correlation", await ReadBody(context));
    }

    private static DefaultHttpContext CreateContext(string method, string path)
    {
        var context = new DefaultHttpContext();
        context.Request.Method = method;
        context.Request.Path = path;
        context.Response.Body = new MemoryStream();
        return context;
    }

    private static async Task<string> ReadBody(HttpContext context)
    {
        context.Response.Body.Position = 0;
        return await new StreamReader(context.Response.Body).ReadToEndAsync();
    }

    private sealed class ResponseHandler(HttpStatusCode status, string body) : HttpMessageHandler
    {
        public int Calls { get; private set; }
        public Uri? LastUri { get; private set; }

        protected override Task<HttpResponseMessage> SendAsync(HttpRequestMessage request, CancellationToken cancellationToken)
        {
            Calls++;
            LastUri = request.RequestUri;
            return Task.FromResult(new HttpResponseMessage(status) { Content = new StringContent(body) });
        }
    }
}