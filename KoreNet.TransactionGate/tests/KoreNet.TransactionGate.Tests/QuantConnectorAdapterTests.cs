using KoreNet.Common.Interfaces;
using KoreNet.TransactionGate.Connectors;
using Microsoft.Extensions.Logging.Abstractions;
using Microsoft.Extensions.Options;
using Xunit;

namespace KoreNet.TransactionGate.Tests;

public sealed class QuantConnectorAdapterTests
{
    [Fact]
    public async Task DisabledFlagRejectsAdmissionWithoutExecution()
    {
        var adapter = CreateAdapter(new QuantConnectorOptions { Enabled = false }, out var bus);

        var result = await adapter.AdmitAsync(new QuantConnectorRequest("KORE-1", null, "corr-1"));

        Assert.False(result.Allowed);
        Assert.Equal("QUANT_CONNECTOR_DISABLED", result.Code);
        Assert.Equal("corr-1", result.CorrelationId);
        AssertRefusalPublished(bus, "QUANT_CONNECTOR_DISABLED", "corr-1");
    }

    [Fact]
    public async Task EnabledFlagStillFailsClosedUntilExternalEvidenceExists()
    {
        var adapter = CreateAdapter(new QuantConnectorOptions { Enabled = true }, out var bus);

        var result = await adapter.AdmitAsync(new QuantConnectorRequest("KORE-1", null, "corr-1"));

        Assert.False(result.Allowed);
        Assert.Equal("QUANT_CONNECTOR_NOT_IMPLEMENTED", result.Code);
        AssertRefusalPublished(bus, "QUANT_CONNECTOR_NOT_IMPLEMENTED", "corr-1");
    }

    [Fact]
    public async Task CanonicalIdentityIsRequired()
    {
        var adapter = CreateAdapter(new QuantConnectorOptions { Enabled = true }, out var bus);

        var result = await adapter.AdmitAsync(new QuantConnectorRequest(null, null, "corr-1"));

        Assert.False(result.Allowed);
        Assert.Equal("QUANT_CANONICAL_IDENTITY_REQUIRED", result.Code);
        AssertRefusalPublished(bus, "QUANT_CANONICAL_IDENTITY_REQUIRED", "corr-1");
    }

    [Fact]
    public async Task CorrelationIdIsRequired()
    {
        var adapter = CreateAdapter(new QuantConnectorOptions { Enabled = true }, out var bus);

        var result = await adapter.AdmitAsync(new QuantConnectorRequest("KORE-1", null, ""));

        Assert.False(result.Allowed);
        Assert.Equal("QUANT_CORRELATION_ID_REQUIRED", result.Code);
        AssertRefusalPublished(bus, "QUANT_CORRELATION_ID_REQUIRED", "missing-correlation-id");
    }

    [Fact]
    public async Task AdmissionRefusalPreservesSuppliedCausationId()
    {
        var adapter = CreateAdapter(new QuantConnectorOptions { Enabled = false }, out var bus);

        var result = await adapter.AdmitAsync(new QuantConnectorRequest("KORE-1", "uetr-1", "corr-1", "cause-1"));

        Assert.False(result.Allowed);
        var errorEvent = Assert.Single(bus.Events);
        Assert.Equal("corr-1", errorEvent.CorrelationId);
        Assert.Equal("cause-1", errorEvent.CausationId);
        Assert.Equal("uetr-1", errorEvent.TransactionId);
        Assert.Equal("KORE-1", errorEvent.KoreId);
    }

    private static FeatureFlaggedQuantConnectorAdapter CreateAdapter(
        QuantConnectorOptions options,
        out RecordingErrorEventBus bus)
    {
        bus = new RecordingErrorEventBus();
        return new FeatureFlaggedQuantConnectorAdapter(
            new Monitor(options),
            bus,
            NullLogger<FeatureFlaggedQuantConnectorAdapter>.Instance);
    }

    private static void AssertRefusalPublished(
        RecordingErrorEventBus bus,
        string code,
        string correlationId)
    {
        var errorEvent = Assert.Single(bus.Events);
        Assert.Equal("QuantConnectorAdmission", errorEvent.Operation);
        Assert.Equal(correlationId, errorEvent.CorrelationId);
        Assert.Equal(correlationId, errorEvent.CausationId);
        Assert.Equal("settlement.connector.admission.refused", errorEvent.Metadata["eventType"]);
        Assert.Equal("QUANT", errorEvent.Metadata["connectorId"]);
        Assert.Equal(code, errorEvent.Metadata["code"]);
        Assert.Equal("NONE", errorEvent.Metadata["executionAuthority"]);
        Assert.Equal("false", errorEvent.Metadata["movesMoney"]);
        Assert.Equal("false", errorEvent.Metadata["mutatesLedger"]);
        Assert.Equal("true", errorEvent.Metadata["shadowModeOnly"]);
    }

    private sealed class Monitor(QuantConnectorOptions options) : IOptionsMonitor<QuantConnectorOptions>
    {
        public QuantConnectorOptions CurrentValue { get; } = options;
        public QuantConnectorOptions Get(string? name) => CurrentValue;
        public IDisposable? OnChange(Action<QuantConnectorOptions, string?> listener) => null;
    }

    private sealed class RecordingErrorEventBus : IErrorEventBus
    {
        public List<ErrorEvent> Events { get; } = [];

        public Task PublishErrorAsync(ErrorEvent errorEvent, CancellationToken cancellationToken = default)
        {
            Events.Add(errorEvent);
            return Task.CompletedTask;
        }

        public Task PublishErrorAsync(Exception exception, string serviceName, string operation, CancellationToken cancellationToken = default) =>
            PublishErrorAsync(ErrorEvent.FromException(exception, serviceName, operation), cancellationToken);

        public Task PublishCriticalErrorAsync(ErrorEvent errorEvent, CancellationToken cancellationToken = default) =>
            PublishErrorAsync(errorEvent, cancellationToken);
    }
}
