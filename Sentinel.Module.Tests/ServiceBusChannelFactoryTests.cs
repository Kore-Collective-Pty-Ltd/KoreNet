using KoreNet.Sentinel.Worker.Services;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Logging.Abstractions;
using Xunit;

namespace Sentinel.Module.Tests;

/// <summary>
/// The worker crash-looped because an escalation channel built its Service Bus client in its
/// constructor: one malformed connection string aborted host startup, so every Sentinel trigger
/// stopped, not just that channel. These cases pin the degraded-channel behaviour.
/// </summary>
public sealed class ServiceBusChannelFactoryTests
{
    private sealed class CapturingLogger : ILogger
    {
        public List<(LogLevel Level, string Message)> Entries { get; } = [];

        public IDisposable? BeginScope<TState>(TState state) where TState : notnull => null;

        public bool IsEnabled(LogLevel logLevel) => true;

        public void Log<TState>(LogLevel logLevel, EventId eventId, TState state, Exception? exception,
            Func<TState, Exception?, string> formatter)
            => Entries.Add((logLevel, formatter(state, exception)));
    }

    // Shaped like the korenet-secrets key that took the worker down: a real endpoint with no key.
    private const string MissingSharedAccessKey =
        "Endpoint=sb://korenet-servicebus.servicebus.windows.net/;SharedAccessKeyName=RootManageSharedAccessKey";

    private const string WellFormed =
        "Endpoint=sb://korenet-servicebus.servicebus.windows.net/;SharedAccessKeyName=RootManageSharedAccessKey;SharedAccessKey=Zm9vYmFyYmF6cXV1eGNvcmdlZ3JhdWx0Z2FycGx5PQ==";

    [Theory]
    [InlineData(MissingSharedAccessKey)]
    [InlineData("not-a-connection-string")]
    public void UnusableConnectionStringDisablesOnlyThatChannel(string connectionString)
    {
        var logger = new CapturingLogger();

        var (client, sender) = ServiceBusChannelFactory.TryCreateSender(
            connectionString, "bank-escalations", "Bank", logger);

        Assert.Null(client);
        Assert.Null(sender);
        Assert.Contains(logger.Entries, entry => entry.Level == LogLevel.Error);
    }

    [Theory]
    [InlineData(null)]
    [InlineData("")]
    [InlineData("   ")]
    public void AbsentConnectionStringDisablesChannelWithoutThrowing(string? connectionString)
    {
        var (client, sender) = ServiceBusChannelFactory.TryCreateSender(
            connectionString, "kors-sentinel-escalations", "KORS", new CapturingLogger());

        Assert.Null(client);
        Assert.Null(sender);
    }

    [Theory]
    [InlineData(null)]
    [InlineData("")]
    public void AbsentTopicDisablesChannel(string? topicName)
    {
        var logger = new CapturingLogger();

        var (client, sender) = ServiceBusChannelFactory.TryCreateSender(
            WellFormed, topicName, "GBCC", logger);

        Assert.Null(client);
        Assert.Null(sender);
        Assert.Contains(logger.Entries, entry => entry.Level == LogLevel.Error);
    }

    [Fact]
    public void WellFormedConnectionStringProducesSender()
    {
        var logger = new CapturingLogger();

        var (client, sender) = ServiceBusChannelFactory.TryCreateSender(
            WellFormed, "visibility-escalations", "ServiceBus", logger);

        Assert.NotNull(client);
        Assert.NotNull(sender);
        Assert.Equal("visibility-escalations", sender!.EntityPath);
        Assert.DoesNotContain(logger.Entries, entry => entry.Level >= LogLevel.Warning);
    }

    [Fact]
    public void FailureIsReportedWithoutLeakingTheConnectionString()
    {
        var logger = new CapturingLogger();

        ServiceBusChannelFactory.TryCreateSender(
            MissingSharedAccessKey, "bank-escalations", "Bank", logger);

        Assert.All(logger.Entries, entry =>
        {
            Assert.DoesNotContain("SharedAccessKey", entry.Message, StringComparison.OrdinalIgnoreCase);
            Assert.DoesNotContain("Endpoint=sb://", entry.Message, StringComparison.OrdinalIgnoreCase);
        });
    }
}
