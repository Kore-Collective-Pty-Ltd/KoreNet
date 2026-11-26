using KoreNet.Common.Krpt;
using System.Collections.Concurrent;
using System.Diagnostics.Metrics;
using System.Text.Json.Nodes;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Logging.Abstractions;
using Xunit;

namespace KoreNet.Krpt.Tests;

public sealed class KrptConfigInvalidTests
{
    [Theory]
    [InlineData("{", true, "PARSER_REJECTED")]
    [InlineData("{}", true, "PARSER_REJECTED")]
    [InlineData("", false, "INVALID_INPUT")]
    [InlineData(" ", false, "INVALID_INPUT")]
    public async Task Actual_parser_result_controls_classification(string json, bool invalid, string status)
    {
        var sink = new Sink();
        var result = await Dispatch(json, sink);
        Assert.False(result.Executed);
        Assert.Equal(KrptSchemaValidationHandler.Id, result.TriggerId);
        Assert.Contains(status, result.Detail!);
        Assert.Equal(invalid ? 1 : 0, sink.Records.Count(record => record.TriggerId == KrptConfigInvalidHandler.Id));
    }

    [Fact]
    public async Task Valid_catalog_does_not_probe_or_claim_external_connectivity()
    {
        var sink = new Sink();
        var result = await Dispatch(Catalog(), sink);
        Assert.True(result.Executed);
        Assert.DoesNotContain(sink.Records, record => record.TriggerId == KrptConfigInvalidHandler.Id);
        Assert.Contains("PARSER_ACCEPTED", result.Detail!);
    }

    [Theory]
    [InlineData("started")]
    [InlineData("failed")]
    public async Task Missing_external_audit_connectivity_is_not_malformed_configuration(string phase)
    {
        var sink = new Sink { FailEvent = $"krpt.schema.validation.{phase}" };
        await Assert.ThrowsAsync<InvalidOperationException>(() => Dispatch("{", sink));
        Assert.DoesNotContain(sink.Records, record => record.TriggerId == KrptConfigInvalidHandler.Id);
    }

    [Fact]
    public async Task Target_audit_failure_never_returns_accepted_classification()
    {
        var sink = new Sink { FailEvent = "krpt.config.invalid.observed" };
        var error = await Assert.ThrowsAsync<InvalidOperationException>(() => Dispatch("{", sink));
        Assert.DoesNotContain("isolated transport failure", error.Message);
    }

    [Fact]
    public async Task Correlation_and_causation_bind_to_host_envelope_not_config_content()
    {
        var sink = new Sink();
        var producer = Envelope();
        await Dispatch("{\"secret\":\"do-not-publish\"}", sink, producer);
        var target = Assert.Single(sink.Envelopes.Where(item => item.TriggerId == KrptConfigInvalidHandler.Id));
        Assert.Equal(producer.OrganizationId, target.OrganizationId);
        Assert.Equal(producer.CorrelationId, target.CorrelationId);
        Assert.Equal(producer.KrptId, target.CausationId);
        Assert.Equal(producer.KrptId, target.SourceEventId);
        Assert.Equal(producer.KrptId, Assert.Single(target.EvidenceReferences));
        Assert.Equal(KrptExecutionMode.Validate, target.ExecutionMode);
        Assert.DoesNotContain("do-not-publish", System.Text.Json.JsonSerializer.Serialize(sink.Records));
    }

    [Fact]
    public async Task Precancelled_call_emits_nothing()
    {
        var sink = new Sink();
        using var cancellation = new CancellationTokenSource();
        cancellation.Cancel();
        await Assert.ThrowsAnyAsync<OperationCanceledException>(() => Dispatch("{", sink, ct: cancellation.Token));
        Assert.Empty(sink.Records);
    }

    [Theory]
    [InlineData("tenant")]
    [InlineData("source")]
    [InlineData("entity")]
    [InlineData("version")]
    [InlineData("time")]
    [InlineData("future")]
    [InlineData("mode")]
    public async Task Invalid_host_context_cannot_reach_parser(string mutation)
    {
        var producer = Envelope();
        producer = mutation switch
        {
            "tenant" => producer with { OrganizationId = null },
            "source" => producer with { SourceSystem = "remote-health" },
            "entity" => producer with { EntityId = "another-config" },
            "version" => producer with { Version = "2.0.0" },
            "time" => producer with { CreatedAt = default },
            "future" => producer with { CreatedAt = DateTimeOffset.UtcNow.AddDays(1) },
            _ => producer with { ExecutionMode = KrptExecutionMode.LiveExecution },
        };
        var sink = new Sink();
        var result = await Dispatch("{", sink, producer);
        Assert.Equal(KrptRefusalReason.NotAuthorized, result.Refusal);
        Assert.Equal("CONTEXT_OR_CATALOG_CONTRACT_CHANGED", Assert.Single(sink.Records).Status);
    }

    [Theory]
    [InlineData("risk", "LOW")]
    [InlineData("kind", "EVENT")]
    [InlineData("mode", "LIVE_EXECUTION")]
    [InlineData("authorization", "NONE")]
    [InlineData("boundary", "EXTERNAL_VERIFIED_FACT")]
    [InlineData("runbookId", "unexpected")]
    [InlineData("auditClassification", "SECURITY")]
    [InlineData("dataClassification", "PUBLIC")]
    public async Task Catalog_contract_drift_refuses_before_parsing(string field, string value)
    {
        var root = JsonNode.Parse(Catalog())!;
        var entry = root["domains"]!.AsArray().SelectMany(domain => domain!["triggers"]!.AsArray())
            .Single(trigger => trigger!["id"]!.GetValue<string>() == KrptConfigInvalidHandler.Id)!;
        entry[field] = value;
        var registry = KrptTriggerRegistry.Load(root.ToJsonString());
        var sink = new Sink();
        var handler = KrptConfigInvalidAdapter.CreateHandler(registry, new("{"), sink.Bind, NullLoggerFactory.Instance);
        var result = await new KrptDispatcher(registry, new[] { handler }).DispatchAsync(Envelope());
        Assert.False(result.Executed);
        Assert.Equal("CONTEXT_OR_CATALOG_CONTRACT_CHANGED", Assert.Single(sink.Records).Status);
        Assert.Equal(KrptExecutionMode.Observe, KrptTriggerRegistry.Load(Catalog()).Get(KrptConfigInvalidHandler.Id).Mode);
    }

    [Fact]
    public async Task Oversized_input_is_not_evidence_of_malformed_configuration()
    {
        var sink = new Sink();
        var result = await Dispatch(new string('x', KrptSchemaValidationHandler.MaxCatalogUtf8Bytes + 1), sink);
        Assert.Contains("INVALID_INPUT", result.Detail!);
        Assert.DoesNotContain(sink.Records, record => record.TriggerId == KrptConfigInvalidHandler.Id);
    }

    [Fact]
    public async Task Duplicate_properties_use_actual_parser_rejection()
    {
        var sink = new Sink();
        await Dispatch("{\"schemaVersion\":\"1.0.0\",\"schemaVersion\":\"1.0.0\"}", sink);
        Assert.Equal("CATALOG_PARSER_REJECTION_RECORDED",
            Assert.Single(sink.Records.Where(record => record.TriggerId == KrptConfigInvalidHandler.Id)).Status);
    }

    [Fact]
    public async Task Concurrent_replay_has_stable_identity_without_claiming_durable_deduplication()
    {
        var registry = KrptTriggerRegistry.Load(Catalog());
        var sink = new Sink();
        var producer = Envelope();
        var handler = KrptConfigInvalidAdapter.CreateHandler(registry, new("{"), sink.Bind, NullLoggerFactory.Instance);
        var dispatcher = new KrptDispatcher(registry, new[] { handler });
        var results = await Task.WhenAll(Enumerable.Range(0, 8).Select(_ => dispatcher.DispatchAsync(producer)));
        Assert.All(results, result => Assert.False(result.Executed));
        var targets = sink.Envelopes.Where(item => item.TriggerId == KrptConfigInvalidHandler.Id).ToArray();
        Assert.Equal(8, targets.Length);
        Assert.Single(targets.Select(item => item.IdempotencyKey).Distinct());
        var otherTenant = new Sink();
        await Dispatch("{", otherTenant, producer with { OrganizationId = "isolated-other-tenant" });
        Assert.NotEqual(targets[0].IdempotencyKey,
            Assert.Single(otherTenant.Envelopes.Where(item => item.TriggerId == KrptConfigInvalidHandler.Id)).IdempotencyKey);
    }

    [Fact]
    public async Task Logging_failure_is_a_delivery_fault_not_a_config_invalid_observation()
    {
        var registry = KrptTriggerRegistry.Load(Catalog());
        var sink = new Sink();
        using var factory = LoggerFactory.Create(builder => builder.AddProvider(new FailingLoggerProvider()));
        var handler = KrptConfigInvalidAdapter.CreateHandler(registry, new("{"), sink.Bind, factory);
        await Assert.ThrowsAsync<InvalidOperationException>(() => handler.HandleAsync(Envelope()));
        Assert.Contains(sink.Records, record => record.Status == "LOGGING_FAILED");
        Assert.DoesNotContain(sink.Records, record => record.TriggerId == KrptConfigInvalidHandler.Id);
    }

    [Fact]
    public async Task Target_logging_failure_is_reported_without_success()
    {
        var registry = KrptTriggerRegistry.Load(Catalog());
        var sink = new Sink();
        using var factory = LoggerFactory.Create(builder => builder.AddProvider(new FailingLoggerProvider(true)));
        var handler = KrptConfigInvalidAdapter.CreateHandler(registry, new("{"), sink.Bind, factory);
        await Assert.ThrowsAsync<InvalidOperationException>(() => handler.HandleAsync(Envelope()));
        Assert.Equal("LOGGING_FAILED",
            Assert.Single(sink.Records.Where(record => record.TriggerId == KrptConfigInvalidHandler.Id)).Status);
    }

    [Fact]
    public async Task Cancellation_during_target_delivery_is_ambiguous_and_not_retried()
    {
        using var cancellation = new CancellationTokenSource();
        var attempts = 0;
        var sink = new Sink
        {
            OnPublish = record =>
            {
                if (record.TriggerId != KrptConfigInvalidHandler.Id) return;
                Interlocked.Increment(ref attempts);
                cancellation.Cancel();
            },
        };
        await Assert.ThrowsAnyAsync<OperationCanceledException>(() => Dispatch("{", sink, ct: cancellation.Token));
        Assert.Equal(1, attempts);
        Assert.DoesNotContain(sink.Records, record => record.TriggerId == KrptConfigInvalidHandler.Id);
    }

    [Fact]
    public async Task Existing_dispatcher_metrics_cover_target_without_tenant_labels()
    {
        var measurements = new ConcurrentBag<string>();
        using var listener = new MeterListener();
        listener.InstrumentPublished = (instrument, activeListener) =>
        {
            if (instrument.Meter.Name == KrptDispatcher.MeterName) activeListener.EnableMeasurementEvents(instrument);
        };
        listener.SetMeasurementEventCallback<long>((instrument, measurement, tags, state) =>
        {
            var labels = tags.ToArray();
            if (!labels.Any(tag => Equals(tag.Value, KrptConfigInvalidHandler.Id))) return;
            Assert.All(labels, tag => Assert.Contains(tag.Key, new[] { "trigger.id", "refusal.reason" }));
            measurements.Add(instrument.Name);
        });
        listener.Start();
        await Dispatch("{", new Sink());
        Assert.Contains("krpt.trigger.count", measurements);
        Assert.Contains("krpt.success.count", measurements);
    }

    [Fact]
    public void Untrusted_callers_cannot_construct_a_terminal_result_handler()
    {
        Assert.Empty(typeof(KrptConfigInvalidHandler).GetConstructors());
    }

    [Theory]
    [InlineData("message")]
    [InlineData("idempotency")]
    [InlineData("severity")]
    [InlineData("evidence")]
    public async Task Derived_alert_cannot_substitute_identity_or_evidence(string mutation)
    {
        var producer = Envelope();
        var captured = new Sink();
        await Dispatch("{", captured, producer);
        var target = Assert.Single(captured.Envelopes.Where(item => item.TriggerId == KrptConfigInvalidHandler.Id));
        var terminal = Assert.Single(captured.Records.Where(item => item.EventType == "krpt.schema.validation.failed"));
        var sink = new Sink();
        var constructor = Assert.Single(typeof(KrptConfigInvalidHandler).GetConstructors(
            System.Reflection.BindingFlags.Instance | System.Reflection.BindingFlags.NonPublic));
        var handler = (IKrptTriggerHandler)constructor.Invoke(new object[]
        {
            producer, terminal, sink, NullLogger<KrptConfigInvalidHandler>.Instance,
        });
        var accepted = await handler.HandleAsync(target);
        Assert.True(accepted.Executed);
        Assert.Contains("\"durableAcceptance\":false", accepted.Detail!);
        var altered = mutation switch
        {
            "message" => target with { KrptId = "substituted-message" },
            "idempotency" => target with { IdempotencyKey = "substituted-key" },
            "severity" => target with { Severity = KrptSeverity.Info },
            _ => target with { EvidenceReferences = null! },
        };
        var refused = await handler.HandleAsync(altered);
        Assert.False(refused.Executed);
        Assert.Equal(KrptRefusalReason.EvidenceMismatch, refused.Refusal);
        Assert.Contains(sink.Records, record => record.Status == "PRODUCER_EVIDENCE_MISMATCH");
    }

    private sealed class FailingLoggerProvider(bool targetOnly = false) : ILoggerProvider
    {
        public ILogger CreateLogger(string categoryName) =>
            !targetOnly || categoryName.EndsWith(nameof(KrptConfigInvalidHandler), StringComparison.Ordinal)
                ? new FailingLogger() : NullLogger.Instance;
        public void Dispose() { }
    }

    private sealed class FailingLogger : ILogger
    {
        public IDisposable? BeginScope<TState>(TState state) where TState : notnull => null;
        public bool IsEnabled(LogLevel logLevel) => true;
        public void Log<TState>(LogLevel logLevel, EventId eventId, TState state, Exception? exception,
            Func<TState, Exception?, string> formatter) => throw new IOException("isolated logger failure");
    }

    private static Task<KrptDispatchResult> Dispatch(string json, Sink sink, KrptEnvelope? producer = null,
        CancellationToken ct = default)
    {
        var registry = KrptTriggerRegistry.Load(Catalog());
        var handler = KrptConfigInvalidAdapter.CreateHandler(registry, new(json), sink.Bind, NullLoggerFactory.Instance);
        return new KrptDispatcher(registry, new[] { handler }).DispatchAsync(producer ?? Envelope(), ct: ct);
    }

    private static KrptEnvelope Envelope() => new()
    {
        TriggerId = KrptSchemaValidationHandler.Id, Domain = "SYSTEM", Kind = KrptKind.Policy,
        Risk = KrptRisk.Low, Authorization = KrptAuthorization.Service, Boundary = KrptBoundary.InternalTruth,
        Version = "1.0.0", ExecutionMode = KrptExecutionMode.Validate,
        AuditClassification = "OPERATIONAL", DataClassification = "INTERNAL",
        OrganizationId = "isolated-tenant", EntityId = "canonical-catalog", SourceSystem = KrptConfigInvalidAdapter.SourceSystem,
        KrptId = "isolated-validation", CorrelationId = "isolated-correlation", CausationId = "isolated-request",
        IdempotencyKey = "isolated-validation", CreatedAt = DateTimeOffset.UtcNow,
    };

    private static string Catalog()
    {
        var directory = new DirectoryInfo(AppContext.BaseDirectory);
        while (directory is not null)
        {
            var path = Path.Combine(directory.FullName, "config", "krpt", "canonical-trigger-catalog.json");
            if (File.Exists(path)) return File.ReadAllText(path);
            directory = directory.Parent;
        }
        throw new FileNotFoundException("Canonical catalog unavailable.");
    }

    private sealed class Sink : IKrptSchemaValidationAuditSink
    {
        public ConcurrentBag<KrptSchemaValidationAudit> Records { get; } = [];
        public ConcurrentBag<KrptEnvelope> Envelopes { get; } = [];
        public string? FailEvent { get; init; }
        public Action<KrptSchemaValidationAudit>? OnPublish { get; init; }

        public IKrptSchemaValidationAuditSink Bind(KrptEnvelope envelope)
        {
            Envelopes.Add(envelope);
            return this;
        }

        public async Task PublishAsync(KrptSchemaValidationAudit audit, CancellationToken ct)
        {
            await Task.Yield();
            OnPublish?.Invoke(audit);
            ct.ThrowIfCancellationRequested();
            if (audit.EventType == FailEvent) throw new IOException("isolated transport failure");
            Records.Add(audit);
        }
    }
}