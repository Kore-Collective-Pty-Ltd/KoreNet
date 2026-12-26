using System;
using System.Collections.Generic;
using System.Net;
using System.Net.Http;
using System.Text;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.Logging;
using Common.Fabric.Messaging;
using Common.Fabric.Security;
using FluentAssertions;
using KoreBridge.Module.Services;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Logging.Abstractions;
using Xunit;

namespace KoreBridge.Module.Tests;

public sealed class Omega777BridgeIntegrationFailureTests
{
    [Fact]
    public async Task Risk_gate_rejection_is_logged_and_published_to_service_bus()
    {
        var harness = new Harness(request => request.RequestUri!.AbsolutePath switch
        {
            "/api/v1/risk/status" => Json("{\"halted\":true,\"risk_level\":\"critical\"}"),
            _ => throw new InvalidOperationException($"Unexpected endpoint: {request.RequestUri}")
        });

        var result = await harness.Service.ExecuteOmega777TransferAsync(TransferRequest());

        result.Success.Should().BeFalse();
        result.Error.Should().Contain("Risk gate blocked");
        AssertFailurePublished(harness, result.CorrelationId, "omega777_transfer", "RISK_GATE_BLOCKED");
    }

    [Fact]
    public async Task Stale_nav_rejection_is_logged_and_published_to_service_bus()
    {
        var harness = new Harness(request => request.RequestUri!.AbsolutePath switch
        {
            "/api/v1/risk/status" => Json("{\"halted\":false,\"risk_level\":\"low\"}"),
            "/api/v1/nav" => Json("{\"nav\":1.0,\"stale\":true}"),
            _ => throw new InvalidOperationException($"Unexpected endpoint: {request.RequestUri}")
        });

        var result = await harness.Service.ExecuteOmega777TransferAsync(TransferRequest());

        result.Success.Should().BeFalse();
        result.Error.Should().Contain("NAV is stale");
        AssertFailurePublished(harness, result.CorrelationId, "omega777_transfer", "NAV_STALE");
    }

    [Fact]
    public async Task Execution_non_success_is_logged_and_published_to_service_bus()
    {
        var harness = new Harness(request => request.RequestUri!.AbsolutePath switch
        {
            "/api/v1/risk/status" => Json("{\"halted\":false,\"risk_level\":\"low\"}"),
            "/api/v1/nav" => Json("{\"nav\":1.0,\"stale\":false}"),
            "/api/v1/execute" => new HttpResponseMessage(HttpStatusCode.BadGateway)
            {
                Content = new StringContent("rejected by upstream", Encoding.UTF8, "text/plain")
            },
            _ => throw new InvalidOperationException($"Unexpected endpoint: {request.RequestUri}")
        });

        var result = await harness.Service.ExecuteOmega777TransferAsync(TransferRequest());

        result.Success.Should().BeFalse();
        result.Error.Should().Contain("rejected by upstream");
        AssertFailurePublished(harness, result.CorrelationId, "omega777_transfer", "EXECUTION_REJECTED");
    }

    [Fact]
    public async Task Execution_exception_is_logged_and_published_to_service_bus()
    {
        var harness = new Harness(request => request.RequestUri!.AbsolutePath switch
        {
            "/api/v1/risk/status" => Json("{\"halted\":false,\"risk_level\":\"low\"}"),
            "/api/v1/nav" => Json("{\"nav\":1.0,\"stale\":false}"),
            "/api/v1/execute" => throw new HttpRequestException("execution down"),
            _ => throw new InvalidOperationException($"Unexpected endpoint: {request.RequestUri}")
        });

        var result = await harness.Service.ExecuteOmega777TransferAsync(TransferRequest());

        result.Success.Should().BeFalse();
        result.Error.Should().Contain("execution down");
        AssertFailurePublished(harness, result.CorrelationId, "omega777_transfer", "EXECUTION_UNREACHABLE", "HttpRequestException");
    }

    [Fact]
    public async Task Rebalance_failure_is_logged_and_published_to_service_bus()
    {
        var harness = new Harness(request => request.RequestUri!.AbsolutePath switch
        {
            "/api/v1/arbitrage/stats" => new HttpResponseMessage(HttpStatusCode.ServiceUnavailable),
            _ => throw new InvalidOperationException($"Unexpected endpoint: {request.RequestUri}")
        });

        var result = await harness.Service.RebalanceBridgeLiquidityAsync("sovereign-bridge");

        result.Executed.Should().BeFalse();
        AssertFailurePublished(harness, null, "bridge_rebalance", "REBALANCE_FAILED", "HttpRequestException");
    }

    [Fact]
    public async Task Successful_transfer_does_not_publish_an_error_event()
    {
        var harness = new Harness(request => request.RequestUri!.AbsolutePath switch
        {
            "/api/v1/risk/status" => Json("{\"halted\":false,\"risk_level\":\"low\"}"),
            "/api/v1/nav" => Json("{\"nav\":1.0,\"stale\":false}"),
            "/api/v1/execute" => Json("{\"fill_price\":1.0,\"slippage_bps\":2}"),
            "/api/v1/capital/record-fee" => Json("{}"),
            _ => throw new InvalidOperationException($"Unexpected endpoint: {request.RequestUri}")
        });

        var result = await harness.Service.ExecuteOmega777TransferAsync(TransferRequest());

        result.Success.Should().BeTrue();
        harness.Bus.Publications.Should().BeEmpty();
    }

    private static Omega777TransferRequest TransferRequest() => new(
        SourceChain: "korechain",
        DestinationChain: "ethereum",
        Asset: "KUSD",
        Amount: 10m,
        FromAddress: "source-address",
        ToAddress: "destination-address",
        Corridor: "africa-gulf",
        UseSmartRouting: false,
        UseArbitrage: false,
        EnforceNavPricing: true);

    private static void AssertFailurePublished(
        Harness harness,
        string? correlationId,
        string operation,
        string failureCode,
        string? exceptionType = null)
    {
        var publication = harness.Bus.Publications.Should().ContainSingle().Which;
        publication.Topic.Should().Be("korenet-infrastructure-errors");

        var serialized = JsonSerializer.Serialize(publication.Message);
        serialized.Should().NotContain("source-address");
        serialized.Should().NotContain("destination-address");
        using var doc = JsonDocument.Parse(serialized);
        var root = doc.RootElement;
        root.GetProperty("eventType").GetString().Should().Be("infra-bridge-operation-failed");
        root.GetProperty("severity").GetString().Should().Be("HIGH");
        root.GetProperty("source").GetString().Should().Be("KoreBridge");
        root.GetProperty("operation").GetString().Should().Be(operation);
        root.GetProperty("causationId").GetString().Should().Be(root.GetProperty("correlationId").GetString());
        root.GetProperty("error").GetProperty("code").GetString().Should().Be(failureCode);
        if (exceptionType is not null)
        {
            root.GetProperty("error").GetProperty("exceptionType").GetString().Should().Be(exceptionType);
        }

        var publishedCorrelationId = root.GetProperty("correlationId").GetString();
        if (correlationId is not null)
        {
            publishedCorrelationId.Should().Be(correlationId);
        }
        publication.MessageId.Should().Be($"korebridge-{operation}-{publishedCorrelationId}");

        harness.StructuredLogger.Entries.Should().Contain(entry =>
            entry.Message == "bridge_operation_failed" && entry.Level == LogLevel.Error);
        harness.Audit.Actions.Should().Contain("bridge_operation_failed");
    }

    private static HttpResponseMessage Json(string body) =>
        new(HttpStatusCode.OK) { Content = new StringContent(body, Encoding.UTF8, "application/json") };

    private sealed class Harness
    {
        public Harness(Func<HttpRequestMessage, HttpResponseMessage> responder)
        {
            var configuration = new ConfigurationBuilder()
                .AddInMemoryCollection(new Dictionary<string, string?>
                {
                    ["Omega777:BaseUrl"] = "http://omega777.test"
                })
                .Build();

            Service = new Omega777BridgeIntegration(
                NullLogger<Omega777BridgeIntegration>.Instance,
                StructuredLogger,
                Audit,
                new MilitaryGradeSecurity(NullLogger<MilitaryGradeSecurity>.Instance),
                configuration,
                Bus,
                new StubHttpClientFactory(new FakeHandler(responder)));
        }

        public Omega777BridgeIntegration Service { get; }
        public RecordingMessageBus Bus { get; } = new();
        public RecordingStructuredLogger StructuredLogger { get; } = new();
        public RecordingAuditTrail Audit { get; } = new();
    }

    private sealed class FakeHandler : HttpMessageHandler
    {
        private readonly Func<HttpRequestMessage, HttpResponseMessage> _responder;

        public FakeHandler(Func<HttpRequestMessage, HttpResponseMessage> responder) => _responder = responder;

        protected override Task<HttpResponseMessage> SendAsync(
            HttpRequestMessage request,
            CancellationToken cancellationToken) =>
            Task.FromResult(_responder(request));
    }

    private sealed class StubHttpClientFactory : IHttpClientFactory
    {
        private readonly HttpMessageHandler _handler;

        public StubHttpClientFactory(HttpMessageHandler handler) => _handler = handler;

        public HttpClient CreateClient(string name) => new(_handler, disposeHandler: false);
    }

    private sealed record Publication(string Topic, object Message, string? MessageId);

    private sealed class RecordingMessageBus : IMessageBus
    {
        public List<Publication> Publications { get; } = new();

        public Task PublishAsync<T>(string topic, T message)
        {
            Publications.Add(new Publication(topic, message!, null));
            return Task.CompletedTask;
        }

        public Task PublishAsync<T>(string topic, T message, string messageId)
        {
            Publications.Add(new Publication(topic, message!, messageId));
            return Task.CompletedTask;
        }

        public Task<T?> RequestAsync<T>(string topic, object request) where T : class =>
            Task.FromResult<T?>(null);

        public Task SubscribeAsync<T>(string topic, Func<T, Task> handler) => Task.CompletedTask;

        public Task SubscribeToTopicAsync<T>(string topic, string subscription, Func<T, Task> handler) =>
            Task.CompletedTask;

        public Task PublishVaultOperationAsync(string vaultId, string operation, object data) => Task.CompletedTask;

        public Task PublishSecurityEventAsync(string eventType, object data) => Task.CompletedTask;
    }

    private sealed class RecordingStructuredLogger : IStructuredLogger
    {
        public List<(string Message, LogLevel Level, Exception? Exception)> Entries { get; } = new();

        public Task LogAsync(string message, object? data = null, LogLevel logLevel = LogLevel.Information)
        {
            Entries.Add((message, logLevel, null));
            return Task.CompletedTask;
        }

        public Task LogInformationAsync(string message, object? data = null) =>
            LogAsync(message, data, LogLevel.Information);

        public Task LogWarningAsync(string message, object? data = null) =>
            LogAsync(message, data, LogLevel.Warning);

        public Task LogErrorAsync(string message, Exception? exception = null, object? data = null)
        {
            Entries.Add((message, LogLevel.Error, exception));
            return Task.CompletedTask;
        }

        public Task LogDebugAsync(string message, object? data = null) =>
            LogAsync(message, data, LogLevel.Debug);

        public Task LogCriticalAsync(string message, Exception? exception = null, object? data = null)
        {
            Entries.Add((message, LogLevel.Critical, exception));
            return Task.CompletedTask;
        }
    }

    private sealed class RecordingAuditTrail : IAuditTrail
    {
        public List<string> Actions { get; } = new();

        public Task LogAsync(string action, object data)
        {
            Actions.Add(action);
            return Task.CompletedTask;
        }

        public Task LogAsync(AuditEntry entry)
        {
            Actions.Add(entry.Action);
            return Task.CompletedTask;
        }

        public Task LogSecurityEventAsync(string eventType, string userId, object details) => Task.CompletedTask;

        public Task LogVaultOperationAsync(string vaultId, string operation, object details) => Task.CompletedTask;

        public Task LogComplianceEventAsync(string complianceType, object data) => Task.CompletedTask;
    }
}
