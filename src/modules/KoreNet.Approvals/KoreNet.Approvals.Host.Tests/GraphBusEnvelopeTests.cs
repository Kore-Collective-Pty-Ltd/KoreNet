using Azure.Messaging.ServiceBus;
using FluentAssertions;
using Common.Fabric.RetroOps.Idempotency;
using Common.Fabric.Security;
using KoreNet.Approvals.Host.Services;
using KoreNet.Common.Eventing;
using Microsoft.Extensions.DependencyInjection;
using Xunit;

namespace KoreNet.Approvals.Host.Tests;

public class GraphBusEnvelopeTests
{
    [Fact]
    public void Canonical_envelope_maps_to_graph_notification()
    {
        const string raw = """
        {
          "correlationId": "corr-1",
          "source": "mcp-graph-server",
          "topic": "korenet-graph-events",
          "subscriptionId": "sub-1",
          "changeType": "created",
          "resource": "teams/1/channels/2/messages/3",
          "resourceData": { "id": "3" },
          "tenantId": "11111111-1111-1111-1111-111111111111"
        }
        """;

        var envelope = System.Text.Json.JsonSerializer.Deserialize<GraphBusEnvelope>(
            raw,
            new System.Text.Json.JsonSerializerOptions(System.Text.Json.JsonSerializerDefaults.Web));

        var notification = envelope!.ToNotification(raw);

        notification.ChangeType.Should().Be("created");
        notification.Resource.Should().Be("teams/1/channels/2/messages/3");
        notification.ResourceDataJson.Should().Contain("\"id\"");
    }

    [Fact]
    public void Noncanonical_source_fails_closed()
    {
        var envelope = new GraphBusEnvelope
        {
            Source = "unknown",
            Topic = "korenet-graph-events",
            SubscriptionId = "sub-1",
            ChangeType = "created",
            Resource = "teams/1"
        };

        var act = () => envelope.ToNotification("{}");

        act.Should().Throw<ArgumentException>();
    }
}

public class ApprovalsConsumerHealthStateTests
{
    [Fact]
    public void Consumer_is_unhealthy_until_processor_is_ready()
    {
        var state = new ApprovalsConsumerHealthState();

        state.Check().Status.Should().Be(Microsoft.Extensions.Diagnostics.HealthChecks.HealthStatus.Unhealthy);
        state.MarkReady();
        state.Check().Status.Should().Be(Microsoft.Extensions.Diagnostics.HealthChecks.HealthStatus.Healthy);
        state.MarkFailed("processor-error");
        state.Check().Status.Should().Be(Microsoft.Extensions.Diagnostics.HealthChecks.HealthStatus.Unhealthy);
    }
}

public class ApprovalsConsumerDependencyTests
{
    [Fact]
    public async Task AddKoreNetEventing_registers_required_event_publisher()
    {
        await using var provider = new ServiceCollection()
            .AddLogging()
            .AddKoreNetEventing(
                "Endpoint=sb://localhost/;SharedAccessKeyName=test;SharedAccessKey=dGVzdA==")
            .BuildServiceProvider();

        provider.GetService<IEventPublisher>().Should().NotBeNull();
    }

    [Fact]
    public void Missing_idempotency_store_fails_dependency_validation()
    {
        using var provider = new ServiceCollection()
            .AddSingleton<IEventPublisher>(new StubEventPublisher())
            .AddSingleton<ILickSigner>(new StubLickSigner())
            .BuildServiceProvider();

        var act = () => ApprovalsConsumerDependencies.Validate(provider);

        act.Should().Throw<InvalidOperationException>().WithMessage("*IIdempotencyStore*");
    }

    [Fact]
    public void Missing_event_publisher_fails_dependency_validation()
    {
        using var provider = new ServiceCollection()
            .AddSingleton<IIdempotencyStore>(new ThrowingIdempotencyStore())
            .AddSingleton<ILickSigner>(new StubLickSigner())
            .BuildServiceProvider();

        var act = () => ApprovalsConsumerDependencies.Validate(provider);

        act.Should().Throw<InvalidOperationException>().WithMessage("*IEventPublisher*");
    }

    [Fact]
    public void Missing_lick_signer_fails_dependency_validation()
    {
        using var provider = new ServiceCollection()
            .AddSingleton<IIdempotencyStore>(new ThrowingIdempotencyStore())
            .AddSingleton<IEventPublisher>(new StubEventPublisher())
            .BuildServiceProvider();

        var act = () => ApprovalsConsumerDependencies.Validate(provider);

        act.Should().Throw<InvalidOperationException>().WithMessage("*ILickSigner*");
    }

    [Fact]
    public async Task Idempotency_check_failure_propagates_and_blocks_processing()
    {
        using var provider = new ServiceCollection()
            .AddSingleton<IIdempotencyStore>(new ThrowingIdempotencyStore())
            .BuildServiceProvider();

        var act = () => ApprovalsConsumerDependencies.IsCompleteAsync(provider, "approval:1", default);

        await act.Should().ThrowAsync<InvalidOperationException>().WithMessage("idempotency unavailable");
    }

    private sealed class ThrowingIdempotencyStore : IIdempotencyStore
    {
        public Task<bool> IsCompleteAsync(string key, CancellationToken cancellationToken = default) =>
            throw new InvalidOperationException("idempotency unavailable");

        public Task<bool> AcquireLockAsync(string key, TimeSpan ttl, CancellationToken cancellationToken = default) => throw new NotSupportedException();
        public Task ReleaseLockAsync(string key, CancellationToken cancellationToken = default) => throw new NotSupportedException();
        public Task MarkCompleteAsync(string key, string completionHash, DateTime completedAt, string runId, CancellationToken cancellationToken = default) => throw new NotSupportedException();
        public Task<global::Common.Fabric.RetroOps.Models.IdempotencyRecord?> GetRecordAsync(string key, CancellationToken cancellationToken = default) => throw new NotSupportedException();
        public string GenerateIdempotencyKey(string txId, string uetr, DateTime originalReleaseTs, decimal amount, string currency) => throw new NotSupportedException();
    }

    private sealed class StubLickSigner : ILickSigner
    {
        public string Sign(string body, long ts) => "signature";
        public bool Verify(string body, long ts, string hexSignature) => true;
    }

    private sealed class StubEventPublisher : IEventPublisher
    {
        public Task PublishAsync(EventEnvelope envelope, string topic, CancellationToken cancellationToken = default) => Task.CompletedTask;
        public Task PublishErrorAsync(ErrorEvent errorEvent, string topic, CancellationToken cancellationToken = default) => Task.CompletedTask;
    }
}

public class ServiceBusApprovalConsumerErrorClassificationTests
{
    [Fact]
    public void Service_bus_timeout_is_transient()
    {
        var exception = new ServiceBusException("timeout", ServiceBusFailureReason.ServiceTimeout);

        ServiceBusApprovalConsumer.IsTransientProcessorError(exception).Should().BeTrue();
    }

    [Fact]
    public void Service_bus_communication_problem_is_transient()
    {
        var exception = new ServiceBusException("communication", ServiceBusFailureReason.ServiceCommunicationProblem);

        ServiceBusApprovalConsumer.IsTransientProcessorError(exception).Should().BeTrue();
    }

    [Fact]
    public void Missing_service_bus_entity_is_not_transient()
    {
        var exception = new ServiceBusException("missing", ServiceBusFailureReason.MessagingEntityNotFound);

        ServiceBusApprovalConsumer.IsTransientProcessorError(exception).Should().BeFalse();
    }

    [Fact]
    public void Unwrapped_timeout_is_transient()
    {
        ServiceBusApprovalConsumer.IsTransientProcessorError(new TimeoutException()).Should().BeTrue();
    }

    [Fact]
    public void Unexpected_exception_is_not_transient()
    {
        ServiceBusApprovalConsumer.IsTransientProcessorError(new InvalidOperationException()).Should().BeFalse();
    }
}
