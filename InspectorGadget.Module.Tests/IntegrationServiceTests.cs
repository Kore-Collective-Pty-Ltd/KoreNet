using System.Net;
using System.Text;
using System.Text.Json;
using Common.Fabric.Messaging;
using InspectorGadget.Module.Models;
using InspectorGadget.Module.Services;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging.Abstractions;
using Xunit;

namespace InspectorGadget.Module.Tests;

public sealed class IntegrationServiceTests
{
    private static IntegrationService Create(Func<HttpRequestMessage, HttpResponseMessage> response, TestBus bus)
    {
        var client = new HttpClient(new Handler(response));
        var configuration = new ConfigurationBuilder().AddInMemoryCollection(
            new Dictionary<string, string?>
            {
                ["Sentinel:KoreNetApiEndpoint"] = "https://integration.example.invalid",
                ["Benjii:ControlPlaneEndpoint"] = "https://benjii.example.invalid"
            }
        ).Build();
        return new IntegrationService(client, NullLogger<IntegrationService>.Instance, configuration, bus);
    }

    private static HttpResponseMessage Response(string body, HttpStatusCode code = HttpStatusCode.OK) =>
        new(code) { Content = new StringContent(body, Encoding.UTF8, "application/json") };

    [Fact]
    public async Task HealthyStatusIsPreservedAndRequestsCarryCorrelation()
    {
        var bus = new TestBus();
        var service = Create(request =>
        {
            Assert.True(Guid.TryParse(request.Headers.GetValues("x-correlation-id").Single(), out _));
            return Response("""{"status":"healthy"}""");
        }, bus);
        var result = await service.GetSentinelStatusAsync(new() { IncludeAIMetrics = false });
        Assert.True(result.Success);
        Assert.Equal("operational", result.Status);
        Assert.Empty(bus.Events);
    }

    [Fact]
    public async Task ExplicitDegradedStatusCannotBecomeOperational()
    {
        var service = Create(_ => Response("""{"status":"degraded"}"""), new TestBus());
        var result = await service.GetSentinelStatusAsync(new() { IncludeAIMetrics = false });
        Assert.False(result.Success);
        Assert.Equal("degraded", result.Status);
    }

    [Theory]
    [InlineData(401)]
    [InlineData(403)]
    [InlineData(404)]
    [InlineData(500)]
    [InlineData(503)]
    public async Task ErrorHttpResponseNeverProducesSuccessOrLeaksItsBody(int status)
    {
        var bus = new TestBus();
        var service = Create(_ => Response("credential-material", (HttpStatusCode)status), bus);
        var error = await Assert.ThrowsAsync<InvalidOperationException>(() =>
            service.GetMASSStatusAsync(new() { IncludeAnalytics = false }));
        Assert.Contains("INTEGRATION_HTTP_ERROR", error.Message);
        Assert.DoesNotContain("credential-material", error.Message);
        Assert.Single(bus.Events);
        Assert.Equal("korenet-infrastructure-errors", bus.Events[0].Topic);
        Assert.DoesNotContain("credential-material", bus.Events[0].Payload);
    }

    [Theory]
    [InlineData("not json")]
    [InlineData("{}")]
    [InlineData("null")]
    [InlineData("""{"status":42}""")]
    [InlineData("""{"status":""}""")]
    public async Task InvalidStatusIsReportedInsteadOfFabricated(string body)
    {
        var bus = new TestBus();
        var service = Create(_ => Response(body), bus);
        await Assert.ThrowsAsync<InvalidOperationException>(() =>
            service.GetMASSStatusAsync(new() { IncludeAnalytics = false }));
        Assert.Single(bus.Events);
    }

    [Theory]
    [InlineData(false)]
    [InlineData(true)]
    public async Task TransportAndTimeoutFailuresAreSanitizedAndPublished(bool timeout)
    {
        var bus = new TestBus();
        var service = Create(_ => timeout
            ? throw new TaskCanceledException("private-connection")
            : throw new HttpRequestException("private-connection"), bus);
        var error = await Assert.ThrowsAsync<InvalidOperationException>(() =>
            service.GetMASSStatusAsync(new() { IncludeAnalytics = false }));
        Assert.DoesNotContain("private-connection", error.Message);
        Assert.Single(bus.Events);
    }

    [Theory]
    [InlineData("{}")]
    [InlineData("null")]
    [InlineData("not-json")]
    public async Task EmptyOrMalformedPostResponseCannotBecomeAResult(string body)
    {
        var bus = new TestBus();
        var service = Create(_ => Response(body), bus);
        await Assert.ThrowsAsync<InvalidOperationException>(() =>
            service.GetBenhiiStatusAsync(new BenhiiStatusRequest()));
        Assert.Single(bus.Events);
    }

    [Theory]
    [InlineData(false)]
    [InlineData(true)]
    public async Task HttpSuccessDoesNotOverrideUpstreamOperationDecision(bool success)
    {
        var service = Create(_ => Response(JsonSerializer.Serialize(new { success })), new TestBus());
        var result = await service.GetBenhiiStatusAsync(new());
        Assert.Equal(success, result.Success);
    }

    [Fact]
    public async Task ErrorDeliveryFailureIsExplicitNotSuccessShaped()
    {
        var bus = new TestBus { Fail = true };
        var service = Create(_ => Response("private-body", HttpStatusCode.ServiceUnavailable), bus);
        var error = await Assert.ThrowsAsync<InvalidOperationException>(() =>
            service.GetMASSStatusAsync(new() { IncludeAnalytics = false }));
        Assert.Contains("error delivery failed", error.Message);
        Assert.DoesNotContain("private-body", error.Message);
    }

    [Fact]
    public async Task MissingMetricsCannotBecomeZeroValuedMetrics()
    {
        var bus = new TestBus();
        var service = Create(request => Response(request.RequestUri!.AbsolutePath.EndsWith("/metrics")
            ? "{}" : """{"status":"ok"}"""), bus);
        await Assert.ThrowsAsync<InvalidOperationException>(() => service.GetSentinelStatusAsync(new()));
        Assert.Single(bus.Events);
    }

    [Fact]
    public async Task MassModeIsEncodedAsOneQueryValue()
    {
        var service = Create(request =>
        {
            Assert.Contains("mode=read%26extra%3Dvalue", request.RequestUri!.Query);
            return Response("""{"status":"ok"}""");
        }, new TestBus());
        Assert.True((await service.GetMASSStatusAsync(new()
        {
            OperationMode = "read&extra=value", IncludeAnalytics = false
        })).Success);
    }

    [Fact]
    public async Task BenjiiPlanningUsesCanonicalRouteAndMatchingCorrelationWithoutInventedReadiness()
    {
        var bus = new TestBus();
        var requestedCorrelation = Guid.NewGuid().ToString();
        var service = Create(request =>
        {
            Assert.Equal("benjii.example.invalid", request.RequestUri!.Host);
            Assert.Equal("/api/v1/prime/orchestrate", request.RequestUri.AbsolutePath);
            Assert.Equal(HttpMethod.Post, request.Method);
            using var payload = JsonDocument.Parse(request.Content!.ReadAsStringAsync().GetAwaiter().GetResult());
            var correlation = payload.RootElement.GetProperty("correlation_id").GetString();
            Assert.Equal(requestedCorrelation, correlation);
            Assert.Equal(correlation, request.Headers.GetValues("x-correlation-id").Single());
            Assert.Equal("Inspect memory", payload.RootElement.GetProperty("objective").GetString());
            Assert.Equal(0, payload.RootElement.GetProperty("steps").GetArrayLength());
            return Response(JsonSerializer.Serialize(new { mode = "SHADOW", planId = "plan-1", plan = Array.Empty<object>(), correlationId = correlation }));
        }, bus);
        var result = await service.ExecuteGeneralBenjiiAsync(new() { Directive = "Inspect memory", CorrelationId = requestedCorrelation });
        Assert.True(result.Success);
        Assert.Equal("SHADOW_PLAN_ONLY", result.CommandStatus);
        Assert.Null(result.OverallReadiness);
        Assert.Empty(result.Divisions);
        Assert.Equal("NOT_EXECUTED", result.CommandReport["execution"]);
        Assert.Equal("SHADOW", result.PlanEvidence!.Value.GetProperty("mode").GetString());
        Assert.Empty(bus.Events);
    }

    [Theory]
    [InlineData("{}")]
    [InlineData("[]")]
    [InlineData("not-json")]
    [InlineData("""{"mode":42}""")]
    [InlineData("""{"mode":"LIVE","planId":"p1","plan":[],"correlationId":"wrong"}""")]
    [InlineData("""{"mode":"SHADOW","planId":"p1","plan":[],"correlationId":"wrong"}""")]
    public async Task InvalidCanonicalPlanningEvidenceIsReported(string response)
    {
        var bus = new TestBus();
        var service = Create(_ => Response(response), bus);
        var error = await Assert.ThrowsAsync<InvalidOperationException>(() =>
            service.ExecuteGeneralBenjiiAsync(new() { Directive = "Read status" }));
        Assert.Contains("INVALID_BENJII_PLAN_RESPONSE", error.Message);
        Assert.Single(bus.Events);
    }

    [Fact]
    public async Task UnsupportedLegacyDivisionCommandsAreNotSilentlyDiscarded()
    {
        var calls = 0;
        var service = Create(_ => { calls++; return Response("{}"); }, new TestBus());
        await Assert.ThrowsAsync<ArgumentException>(() => service.ExecuteGeneralBenjiiAsync(new()
        {
            Directive = "Read status", Divisions = ["legacy-division"]
        }));
        Assert.Equal(0, calls);
    }

    [Theory]
    [InlineData(false)]
    [InlineData(true)]
    public async Task BenjiiSnapshotReadsCanonicalSourcesAndDoesNotClaimTeamsDelivery(bool unavailable)
    {
        var correlation = Guid.NewGuid().ToString();
        var paths = new List<string>();
        var bus = new TestBus();
        var service = Create(request =>
        {
            Assert.Equal(HttpMethod.Get, request.Method);
            Assert.Equal(correlation, request.Headers.GetValues("x-correlation-id").Single());
            paths.Add(request.RequestUri!.AbsolutePath);
            return unavailable && request.RequestUri.AbsolutePath == "/api/v1/presence"
                ? Response("private-content", HttpStatusCode.ServiceUnavailable)
                : Response("""{"observed":true}""");
        }, bus);
        var result = await service.GetBenjiiIntegrationStatusAsync(correlation);
        Assert.Equal(4, paths.Count);
        Assert.Contains("/api/v1/prime/status", paths);
        Assert.Contains("/api/v1/mesh/stats", paths);
        Assert.Contains("/api/v1/presence", paths);
        Assert.Contains("/api/v1/controlplane/bindings", paths);
        Assert.Equal(unavailable ? "INCOMPLETE" : "OBSERVED", result.State);
        Assert.Equal("NOT_VERIFIED", result.TeamsRoundTripState);
        Assert.Equal(unavailable ? "UNAVAILABLE" : "OBSERVED", result.Components.Single(item => item.Name == "awareness").State);
        Assert.Equal(unavailable ? 1 : 0, bus.Events.Count);
    }

    private sealed class Handler(Func<HttpRequestMessage, HttpResponseMessage> response) : HttpMessageHandler
    {
        protected override Task<HttpResponseMessage> SendAsync(HttpRequestMessage request, CancellationToken cancellationToken) =>
            Task.FromResult(response(request));
    }

    private sealed class TestBus : IMessageBus
    {
        public List<(string Topic, string Payload)> Events { get; } = [];
        public bool Fail { get; init; }
        public Task PublishAsync<T>(string topic, T message)
        {
            if (Fail) throw new HttpRequestException("broker-secret");
            var json = JsonSerializer.Serialize(message);
            using var document = JsonDocument.Parse(json);
            Assert.True(Guid.TryParse(document.RootElement.GetProperty("correlationId").GetString(), out _));
            Assert.Equal("HIGH", document.RootElement.GetProperty("severity").GetString());
            Events.Add((topic, json));
            return Task.CompletedTask;
        }
        public Task<T?> RequestAsync<T>(string topic, object request) where T : class => throw new NotSupportedException();
        public Task SubscribeAsync<T>(string topic, Func<T, Task> handler) => throw new NotSupportedException();
        public Task SubscribeToTopicAsync<T>(string topic, string subscription, Func<T, Task> handler) => SubscribeAsync(topic, handler);
        public Task PublishVaultOperationAsync(string vaultId, string operation, object data) => throw new NotSupportedException();
        public Task PublishSecurityEventAsync(string eventType, object data) => throw new NotSupportedException();
    }
}
