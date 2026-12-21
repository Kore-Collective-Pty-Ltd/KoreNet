using System.Net;
using System.Security.Cryptography;
using System.Text;
using Common.Fabric.Messaging;
using Microsoft.AspNetCore.Diagnostics.HealthChecks;
using Microsoft.AspNetCore.Http;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Diagnostics.HealthChecks;
using Microsoft.Extensions.Logging.Abstractions;
using Microsoft.Extensions.Options;
using Moq;
using Sentinel.Persona.Module.Services;
using Xunit;

namespace Sentinel.Module.Tests;

public sealed class PersonaReadinessCheckTests
{
    private sealed class Handler(Func<HttpRequestMessage, CancellationToken, Task<HttpResponseMessage>> send) : HttpMessageHandler
    {
        protected override Task<HttpResponseMessage> SendAsync(HttpRequestMessage request, CancellationToken token) => send(request, token);
    }

    private static PersonaReadinessCheck Create(Handler handler, Mock<IMessageBus> audit,
        string endpoint = "https://fabric.example/api", string key = "test-only-signing-key")
    {
        var config = new ConfigurationBuilder().AddInMemoryCollection(new Dictionary<string, string?>
        {
            ["Fabric:DataApiEndpoint"] = endpoint, ["Fabric:LickHmacKey"] = key,
        }).Build();
        var clients = new Mock<IHttpClientFactory>();
        clients.Setup(factory => factory.CreateClient("sentinel-persona-readiness"))
            .Returns(() => new HttpClient(handler, disposeHandler: false));
        audit.Setup(trail => trail.PublishAsync<object>(It.IsAny<string>(), It.IsAny<object>())).Returns(Task.CompletedTask);
        return new PersonaReadinessCheck(config, clients.Object, audit.Object, NullLogger<PersonaReadinessCheck>.Instance);
    }

    [Fact]
    public async Task ReadyDependencyUsesSignedReadOnlyRequest()
    {
        var audit = new Mock<IMessageBus>();
        using var handler = new Handler((request, token) =>
        {
            Assert.Equal(HttpMethod.Get, request.Method);
            Assert.Equal("https://fabric.example/health/ready", request.RequestUri!.AbsoluteUri);
            var timestamp = request.Headers.GetValues("x-lick-ts").Single();
            var expected = Convert.ToHexString(HMACSHA256.HashData(Encoding.UTF8.GetBytes("test-only-signing-key"),
                Encoding.UTF8.GetBytes("\n" + timestamp))).ToLowerInvariant();
            Assert.Equal(expected, request.Headers.GetValues("x-lick-sig").Single());
            Assert.True(Guid.TryParse(request.Headers.GetValues("x-sentinel-trace").Single(), out _));
            Assert.True(token.CanBeCanceled);
            return Task.FromResult(new HttpResponseMessage(HttpStatusCode.OK)
            { Content = new StringContent("{\"status\":\"ready\",\"service\":\"Fabric.Data\",\"database\":\"connected\"}") });
        });
        var result = await Create(handler, audit).CheckHealthAsync(new HealthCheckContext());
        Assert.Equal(HealthStatus.Healthy, result.Status);
        audit.Verify(trail => trail.PublishAsync<object>(It.IsAny<string>(), It.IsAny<object>()), Times.Never);
    }

    [Theory]
    [InlineData("", "key")]
    [InlineData("https://fabric.example", "")]
    [InlineData("file:///private", "key")]
    [InlineData("https://user:password@fabric.example", "key")]
    public async Task InvalidConfigurationDoesNotSend(string endpoint, string key)
    {
        var audit = new Mock<IMessageBus>();
        using var handler = new Handler((_, _) => throw new InvalidOperationException("Must not send"));
        var result = await Create(handler, audit, endpoint, key).CheckHealthAsync(new HealthCheckContext());
        Assert.Equal(HealthStatus.Unhealthy, result.Status);
        Assert.Equal("CONFIGURATION_INVALID", result.Description);
        audit.Verify(trail => trail.PublishAsync<object>("korenet-infrastructure-errors", It.IsAny<object>()), Times.Once);
    }

    [Theory]
    [InlineData(503, "private upstream error")]
    [InlineData(302, "redirect")]
    [InlineData(200, "not json")]
    [InlineData(200, "{\"status\":\"healthy\"}")]
    [InlineData(200, "{\"status\":\"ready\",\"service\":\"wrong\",\"database\":\"connected\"}")]
    [InlineData(200, "[]")]
    public async Task UnreadyOrMalformedResponseFailsClosed(int status, string body)
    {
        var audit = new Mock<IMessageBus>();
        using var handler = new Handler((_, _) => Task.FromResult(new HttpResponseMessage((HttpStatusCode)status)
        { Content = new StringContent(body) }));
        var result = await Create(handler, audit).CheckHealthAsync(new HealthCheckContext());
        Assert.Equal(HealthStatus.Unhealthy, result.Status);
        Assert.Null(result.Exception);
        audit.Verify(trail => trail.PublishAsync<object>("korenet-infrastructure-errors", It.IsAny<object>()), Times.Once);
    }

    [Theory]
    [InlineData(false)]
    [InlineData(true)]
    public async Task ConnectionFailureOrCancellationIsUnhealthy(bool canceled)
    {
        var audit = new Mock<IMessageBus>();
        using var handler = new Handler((_, _) => canceled
            ? Task.FromException<HttpResponseMessage>(new OperationCanceledException("private detail"))
            : Task.FromException<HttpResponseMessage>(new HttpRequestException("private detail")));
        var result = await Create(handler, audit).CheckHealthAsync(new HealthCheckContext());
        Assert.Equal(HealthStatus.Unhealthy, result.Status);
        Assert.Equal("DEPENDENCY_CHECK_FAILED", result.Description);
        Assert.Null(result.Exception);
    }

    [Theory]
    [InlineData(true, StatusCodes.Status200OK)]
    [InlineData(false, StatusCodes.Status503ServiceUnavailable)]
    public async Task ReadinessMiddlewareReturnsDependencyStatus(bool ready, int expectedStatus)
    {
        var bus = new Mock<IMessageBus>();
        using var handler = new Handler((_, _) => Task.FromResult(new HttpResponseMessage(
            ready ? HttpStatusCode.OK : HttpStatusCode.ServiceUnavailable)
        {
            Content = new StringContent(ready
                ? "{\"status\":\"ready\",\"service\":\"Fabric.Data\",\"database\":\"connected\"}"
                : "private dependency detail"),
        }));
        var services = new ServiceCollection();
        services.AddLogging();
        services.AddHealthChecks().AddCheck("persona-fabric", Create(handler, bus),
            tags: new[] { "persona-ready" });
        await using var provider = services.BuildServiceProvider();
        var middleware = new HealthCheckMiddleware(_ => Task.CompletedTask,
            Options.Create(new HealthCheckOptions
            {
                Predicate = registration => registration.Tags.Contains("persona-ready"),
            }), provider.GetRequiredService<HealthCheckService>());
        var context = new DefaultHttpContext { RequestServices = provider };
        using var body = new MemoryStream();
        context.Response.Body = body;

        await middleware.InvokeAsync(context);

        Assert.Equal(expectedStatus, context.Response.StatusCode);
        Assert.Equal(ready ? "Healthy" : "Unhealthy", Encoding.UTF8.GetString(body.ToArray()));
        bus.Verify(sender => sender.PublishAsync<object>("korenet-infrastructure-errors", It.IsAny<object>()),
            ready ? Times.Never() : Times.Once());
    }

    [Fact]
    public async Task PublicationFailurePropagatesWithoutRetry()
    {
        var bus = new Mock<IMessageBus>();
        using var handler = new Handler((_, _) => Task.FromResult(
            new HttpResponseMessage(HttpStatusCode.ServiceUnavailable)));
        var check = Create(handler, bus);
        var failure = new HttpRequestException("audit transport unavailable");
        bus.Setup(sender => sender.PublishAsync<object>("korenet-infrastructure-errors", It.IsAny<object>()))
            .ThrowsAsync(failure);

        var observed = await Assert.ThrowsAsync<HttpRequestException>(
            () => check.CheckHealthAsync(new HealthCheckContext()));

        Assert.Same(failure, observed);
        bus.Verify(sender => sender.PublishAsync<object>("korenet-infrastructure-errors", It.IsAny<object>()), Times.Once());
    }
}