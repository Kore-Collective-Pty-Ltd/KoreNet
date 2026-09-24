using System.Text.Json;
using KoreNet.Sentinel.Worker.Services;
using Microsoft.AspNetCore.Diagnostics.HealthChecks;
using Microsoft.AspNetCore.Http;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Diagnostics.HealthChecks;
using Microsoft.Extensions.Logging.Abstractions;
using Microsoft.Extensions.Options;
using Xunit;

namespace Sentinel.Module.Tests;

public sealed class ReceiverReadinessCheckTests
{
    private static ReceiverReadinessCheck Create() => new(NullLogger<ReceiverReadinessCheck>.Instance);

    [Fact]
    public async Task UnstartedReceiverIsUnhealthy()
    {
        var result = await Create().CheckHealthAsync(new HealthCheckContext());
        Assert.Equal(HealthStatus.Unhealthy, result.Status);
    }

    [Fact]
    public async Task StoppedProcessorDoesNotPeek()
    {
        var check = Create();
        check.Attach(() => false, _ => throw new InvalidOperationException("Must not peek"),
            (_, _) => throw new InvalidOperationException("Must not publish"));
        Assert.Equal(HealthStatus.Unhealthy, (await check.CheckHealthAsync(new HealthCheckContext())).Status);
    }

    [Fact]
    public async Task RunningReceiverRequiresSuccessfulPeek()
    {
        var check = Create();
        var peeks = 0;
        check.Attach(() => true, token =>
        {
            Assert.True(token.CanBeCanceled);
            peeks++;
            return Task.CompletedTask;
        }, (_, _) => throw new InvalidOperationException("Must not publish"));
        Assert.Equal(HealthStatus.Healthy, (await check.CheckHealthAsync(new HealthCheckContext())).Status);
        Assert.Equal(1, peeks);
        check.Detach();
        Assert.Equal(HealthStatus.Unhealthy, (await check.CheckHealthAsync(new HealthCheckContext())).Status);
    }

    [Theory]
    [InlineData(false)]
    [InlineData(true)]
    public async Task StopOrReplacementDuringPeekCannotReportHealthy(bool replace)
    {
        var check = Create();
        check.Attach(() => true, _ =>
        {
            check.Detach();
            if (replace)
                check.Attach(() => true, _ => Task.CompletedTask, (_, _) => Task.CompletedTask);
            return Task.CompletedTask;
        }, (_, _) => Task.CompletedTask);
        Assert.Equal(HealthStatus.Unhealthy, (await check.CheckHealthAsync(new HealthCheckContext())).Status);
    }

    [Theory]
    [InlineData(false)]
    [InlineData(true)]
    public async Task FailedDependencyPublishesSanitizedCorrelatedEvidence(bool cancel)
    {
        var check = Create();
        var publications = 0;
        check.Attach(() => true,
            _ => Task.FromException(cancel ? new OperationCanceledException("private") : new InvalidOperationException("private")),
            (evidence, token) =>
            {
                publications++;
                var body = JsonSerializer.SerializeToElement(evidence);
                Assert.Equal(body.GetProperty("correlationId").GetString(), body.GetProperty("causationId").GetString());
                Assert.Equal("sentinel.worker.readiness.failed", body.GetProperty("eventType").GetString());
                Assert.DoesNotContain("private", body.ToString());
                Assert.True(token.CanBeCanceled);
                return Task.CompletedTask;
            });
        var result = await check.CheckHealthAsync(new HealthCheckContext());
        Assert.Equal(HealthStatus.Unhealthy, result.Status);
        Assert.Null(result.Exception);
        Assert.Equal(1, publications);
    }

    [Fact]
    public async Task PublicationFailureIsNotRetriedOrSwallowed()
    {
        var check = Create();
        var publications = 0;
        check.Attach(() => true, _ => Task.FromException(new InvalidOperationException()),
            (_, _) => { publications++; return Task.FromException(new HttpRequestException("audit unavailable")); });
        await Assert.ThrowsAsync<HttpRequestException>(() => check.CheckHealthAsync(new HealthCheckContext()));
        Assert.Equal(1, publications);
    }

    [Theory]
    [InlineData("unstarted", 503)]
    [InlineData("running", 200)]
    [InlineData("failed-peek", 503)]
    [InlineData("stopped", 503)]
    public async Task ReadinessHttpStatusReflectsReceiverState(string state, int expectedStatus)
    {
        var check = Create();
        var peeks = 0;
        var publications = 0;
        if (state != "unstarted")
        {
            check.Attach(() => true, _ =>
            {
                peeks++;
                return state == "failed-peek"
                    ? Task.FromException(new HttpRequestException("private dependency detail"))
                    : Task.CompletedTask;
            }, (_, _) => { publications++; return Task.CompletedTask; });
        }
        if (state == "stopped")
            check.Detach();

        var services = new ServiceCollection();
        services.AddLogging();
        services.AddHealthChecks().AddCheck("service-bus-receiver", check, tags: new[] { "worker-ready" });
        await using var provider = services.BuildServiceProvider();
        var middleware = new HealthCheckMiddleware(_ => Task.CompletedTask,
            Options.Create(new HealthCheckOptions
            {
                Predicate = registration => registration.Tags.Contains("worker-ready"),
            }), provider.GetRequiredService<HealthCheckService>());
        var context = new DefaultHttpContext { RequestServices = provider };
        using var body = new MemoryStream();
        context.Response.Body = body;

        await middleware.InvokeAsync(context);

        Assert.Equal(expectedStatus, context.Response.StatusCode);
        Assert.Equal(expectedStatus == 200 ? "Healthy" : "Unhealthy",
            System.Text.Encoding.UTF8.GetString(body.ToArray()));
        Assert.Equal(state is "running" or "failed-peek" ? 1 : 0, peeks);
        Assert.Equal(state == "failed-peek" ? 1 : 0, publications);
    }

    [Fact]
    public async Task LivenessDoesNotProbeOrPublish()
    {
        var check = Create();
        check.Attach(() => throw new InvalidOperationException("Must not inspect receiver"),
            _ => throw new InvalidOperationException("Must not peek"),
            (_, _) => throw new InvalidOperationException("Must not publish"));
        var services = new ServiceCollection();
        services.AddLogging();
        services.AddHealthChecks().AddCheck("service-bus-receiver", check, tags: new[] { "worker-ready" });
        await using var provider = services.BuildServiceProvider();
        var middleware = new HealthCheckMiddleware(_ => Task.CompletedTask,
            Options.Create(new HealthCheckOptions { Predicate = _ => false }),
            provider.GetRequiredService<HealthCheckService>());
        var context = new DefaultHttpContext { RequestServices = provider };
        using var body = new MemoryStream();
        context.Response.Body = body;

        await middleware.InvokeAsync(context);

        Assert.Equal(StatusCodes.Status200OK, context.Response.StatusCode);
        Assert.Equal("Healthy", System.Text.Encoding.UTF8.GetString(body.ToArray()));
    }
}