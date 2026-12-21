using System.Collections.Concurrent;
using System.Reflection;
using Azure.Messaging.ServiceBus;
using KoreNet.Messaging;
using KoreNet.Messaging.Models;
using KoreNet.Messaging.ServiceBus;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging.Abstractions;
using Xunit;

namespace KoreNet.API.Messaging.Tests;

[Collection("ServiceBusEnvironment")]
public sealed class ServiceBusEventBusBatchTests
{
    [Theory]
    [InlineData(0, 0)]
    [InlineData(1, 1)]
    [InlineData(2, 1)]
    [InlineData(3, 2)]
    [InlineData(5, 3)]
    public async Task PublishesEveryMessageExactlyOnceAcrossRollover(int count, int batchCount)
    {
        using var guard = EnvVarGuard.ClearAll();
        var sender = new RecordingSender();
        await using var bus = CreateBus(("topic-a", sender));
        var events = CreateEvents(count);

        await bus.PublishBatchAsync(events);

        Assert.Equal(events.Select(value => value.EventId), sender.Sent.SelectMany(value => value));
        Assert.Equal(batchCount, sender.Created.Count);
        Assert.Equal(batchCount, sender.Sent.Count);
        Assert.All(sender.Sent, batch => Assert.NotEmpty(batch));
        Assert.Equal(count, sender.Accepted.SelectMany(value => value).Count());
    }

    [Fact]
    public async Task KeepsTopicsSeparate()
    {
        using var guard = EnvVarGuard.ClearAll();
        var first = new RecordingSender();
        var second = new RecordingSender();
        await using var bus = CreateBus(("topic-a", first), ("topic-b", second));
        var events = CreateEvents(4);
        events[1].Topic = events[3].Topic = "topic-b";

        await bus.PublishBatchAsync(events);

        Assert.Equal(new[] { "event-0", "event-2" }, Assert.Single(first.Sent));
        Assert.Equal(new[] { "event-1", "event-3" }, Assert.Single(second.Sent));
    }

    [Theory]
    [InlineData(0, 0, 1)]
    [InlineData(2, 1, 2)]
    public async Task RejectsOversizedMessageInEmptyBatch(int rejectedIndex, int sends, int batches)
    {
        using var guard = EnvVarGuard.ClearAll();
        var sender = new RecordingSender { RejectedId = $"event-{rejectedIndex}" };
        await using var bus = CreateBus(("topic-a", sender));

        var error = await Assert.ThrowsAsync<InvalidOperationException>(() => bus.PublishBatchAsync(CreateEvents(4)));

        Assert.Contains("too large for an empty batch", error.Message);
        Assert.Equal(sends, sender.Sent.Count);
        Assert.Equal(batches, sender.Created.Count);
        Assert.DoesNotContain(sender.RejectedId, sender.Sent.SelectMany(value => value));
    }

    [Theory]
    [InlineData(1)]
    [InlineData(2)]
    public async Task PropagatesBatchCreationFailureWithoutResending(int failedCreation)
    {
        using var guard = EnvVarGuard.ClearAll();
        var failure = new InvalidOperationException("batch creation failed");
        var sender = new RecordingSender { FailedCreation = failedCreation, Failure = failure };
        await using var bus = CreateBus(("topic-a", sender));

        var actual = await Assert.ThrowsAsync<InvalidOperationException>(() => bus.PublishBatchAsync(CreateEvents(3)));

        Assert.Same(failure, actual);
        Assert.Equal(failedCreation - 1, sender.Sent.Count);
    }

    [Theory]
    [InlineData(1)]
    [InlineData(2)]
    public async Task PropagatesSendFailureWithoutRetrying(int failedSend)
    {
        using var guard = EnvVarGuard.ClearAll();
        var failure = new ServiceBusException("send failed", ServiceBusFailureReason.ServiceBusy);
        var sender = new RecordingSender { FailedSend = failedSend, Failure = failure };
        await using var bus = CreateBus(("topic-a", sender));

        var actual = await Assert.ThrowsAsync<ServiceBusException>(() => bus.PublishBatchAsync(CreateEvents(3)));

        Assert.Same(failure, actual);
        Assert.Equal(failedSend, sender.SendAttempts);
        Assert.Equal(failedSend - 1, sender.Sent.Count);
    }

    [Theory]
    [InlineData(true)]
    [InlineData(false)]
    public async Task PropagatesCancellationBeforePublishOrDuringRollover(bool cancelBeforePublish)
    {
        using var guard = EnvVarGuard.ClearAll();
        using var cancellation = new CancellationTokenSource();
        var sender = new RecordingSender { CancelAfterSend = cancelBeforePublish ? null : cancellation };
        await using var bus = CreateBus(("topic-a", sender));
        if (cancelBeforePublish)
            cancellation.Cancel();

        var error = await Assert.ThrowsAnyAsync<OperationCanceledException>(
            () => bus.PublishBatchAsync(CreateEvents(3), cancellation.Token));

        Assert.Equal(cancellation.Token, error.CancellationToken);
        Assert.Equal(cancelBeforePublish ? 0 : 1, sender.Sent.Count);
        Assert.All(sender.Tokens, token => Assert.Equal(cancellation.Token, token));
    }

    [Fact]
    public async Task RejectsDisposedBusInsteadOfSkippingMessages()
    {
        using var guard = EnvVarGuard.ClearAll();
        var sender = new RecordingSender();
        var bus = CreateBus(("topic-a", sender));
        await bus.DisposeAsync();

        await Assert.ThrowsAsync<ObjectDisposedException>(() => bus.PublishBatchAsync(CreateEvents(1)));

        Assert.Empty(sender.Created);
    }

    [Fact]
    public async Task RejectsMissingClientInsteadOfSkippingMessages()
    {
        using var guard = EnvVarGuard.ClearAll();
        await using var bus = CreateBus();
        typeof(ServiceBusEventBus).GetField("_client", BindingFlags.Instance | BindingFlags.NonPublic)!
            .SetValue(bus, null);

        await Assert.ThrowsAsync<InvalidOperationException>(() => bus.PublishBatchAsync(CreateEvents(1)));
    }

    private static KoreNetEvent[] CreateEvents(int count) => Enumerable.Range(0, count)
        .Select(index => new KoreNetEvent { EventId = $"event-{index}", Topic = "topic-a", EventType = "test" })
        .ToArray();

    private static ServiceBusEventBus CreateBus(params (string Topic, RecordingSender Sender)[] senders)
    {
        var configuration = new ConfigurationBuilder().AddInMemoryCollection(new Dictionary<string, string?>
        {
            ["ServiceBus:NamespaceFqdn"] = "testnamespace.servicebus.windows.net"
        }).Build();
        var bus = new ServiceBusEventBus(configuration, NullLogger<ServiceBusEventBus>.Instance, new JsonMessageSerializer());
        var cache = (ConcurrentDictionary<string, ServiceBusSender>)typeof(ServiceBusEventBus)
            .GetField("_senders", BindingFlags.Instance | BindingFlags.NonPublic)!.GetValue(bus)!;
        foreach (var (topic, sender) in senders)
            cache[topic] = sender;
        return bus;
    }

    private sealed class RecordingSender : ServiceBusSender
    {
        public List<ServiceBusMessageBatch> Created { get; } = new();
        public List<List<ServiceBusMessage>> Accepted { get; } = new();
        public List<string[]> Sent { get; } = new();
        public List<CancellationToken> Tokens { get; } = new();
        public string? RejectedId { get; init; }
        public int FailedCreation { get; init; }
        public int FailedSend { get; init; }
        public Exception? Failure { get; init; }
        public CancellationTokenSource? CancelAfterSend { get; init; }
        public int SendAttempts { get; private set; }

        public override ValueTask<ServiceBusMessageBatch> CreateMessageBatchAsync(CancellationToken cancellationToken = default)
        {
            Tokens.Add(cancellationToken);
            cancellationToken.ThrowIfCancellationRequested();
            if (Created.Count + 1 == FailedCreation)
                throw Failure!;
            var store = new List<ServiceBusMessage>();
            var batch = ServiceBusModelFactory.ServiceBusMessageBatch(1024, store,
                tryAddCallback: message => store.Count < 2 && message.MessageId != RejectedId);
            Created.Add(batch);
            Accepted.Add(store);
            return ValueTask.FromResult(batch);
        }

        public override Task SendMessagesAsync(ServiceBusMessageBatch messageBatch, CancellationToken cancellationToken = default)
        {
            Tokens.Add(cancellationToken);
            cancellationToken.ThrowIfCancellationRequested();
            SendAttempts++;
            if (SendAttempts == FailedSend)
                throw Failure!;
            var index = Created.IndexOf(messageBatch);
            Sent.Add(Accepted[index].Select(message => message.MessageId).ToArray());
            CancelAfterSend?.Cancel();
            return Task.CompletedTask;
        }

        public override ValueTask DisposeAsync() => ValueTask.CompletedTask;
    }
}