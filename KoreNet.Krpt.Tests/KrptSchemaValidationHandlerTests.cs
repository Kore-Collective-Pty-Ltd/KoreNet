using System.Text.Json;
using KoreNet.Common.Krpt;
using Microsoft.Extensions.Logging;
using Xunit;

namespace KoreNet.Krpt.Tests;

public sealed class KrptSchemaValidationHandlerTests
{
    private const string Catalog = """
        {"schemaVersion":"private-schema","domains":[{"id":"SYSTEM","triggers":[
          {"id":"KRPT.SCHEMA.VALIDATION","kind":"POLICY"}
        ]}]}
        """;

    private sealed class AuditSink : IKrptSchemaValidationAuditSink
    {
        public List<KrptSchemaValidationAudit> Events { get; } = [];
        public int FailOnCall { get; init; }
        public int Calls { get; private set; }
        public List<CancellationToken> Tokens { get; } = [];
        public Action<KrptSchemaValidationAudit, CancellationToken>? OnPublish { get; init; }

        public Task PublishAsync(KrptSchemaValidationAudit audit, CancellationToken ct)
        {
            ct.ThrowIfCancellationRequested();
            Calls++;
            if (Calls == FailOnCall) throw new IOException("private-audit-secret");
            Events.Add(audit);
            Tokens.Add(ct);
            OnPublish?.Invoke(audit, ct);
            return Task.CompletedTask;
        }
    }

    private sealed class RecordingLogger : ILogger<KrptSchemaValidationHandler>
    {
        public List<string> Messages { get; } = [];
        public IDisposable? BeginScope<TState>(TState state) where TState : notnull => null;
        public bool IsEnabled(LogLevel logLevel) => true;
        public void Log<TState>(LogLevel logLevel, EventId eventId, TState state,
            Exception? exception, Func<TState, Exception?, string> formatter) =>
            Messages.Add(formatter(state, exception));
    }

    private static KrptEnvelope Envelope(KrptExecutionMode mode = KrptExecutionMode.Validate) =>
        KrptConformanceTests.EnvelopeFor(
            KrptConformanceTests.LoadRegistry().Get(KrptSchemaValidationHandler.Id), mode) with
        {
            CausationId = "schema-test-cause",
            EvidenceReferences = ["https://invalid.example/private-reference", "C:/private-reference"],
        };

    [Fact]
    public async Task Canonical_policy_dispatches_supplied_catalog_without_claiming_authenticity()
    {
        var registry = KrptConformanceTests.LoadRegistry();
        var spec = registry.Get(KrptSchemaValidationHandler.Id);
        Assert.Equal("SYSTEM", spec.Domain);
        Assert.Equal(KrptKind.Policy, spec.Kind);
        Assert.Equal(KrptBoundary.InternalTruth, spec.Boundary);
        Assert.Equal(KrptExecutionMode.Observe, spec.Mode);
        var sink = new AuditSink();
        var logger = new RecordingLogger();
        var input = new KrptCanonicalCatalogInput(Catalog);
        var handler = new KrptSchemaValidationHandler(input, sink, logger);
        var dispatcher = new KrptDispatcher(registry, [handler]);
        var envelope = Envelope();

        var result = await dispatcher.DispatchAsync(envelope);

        Assert.True(result.Executed);
        Assert.Equal(KrptSchemaValidationHandler.Id, Assert.Single(dispatcher.ImplementedTriggerIds));
        using var detail = JsonDocument.Parse(result.Detail!);
        Assert.True(detail.RootElement.GetProperty("parserAccepted").GetBoolean());
        Assert.Equal(KrptTriggerRegistry.Load(Catalog).Count, detail.RootElement.GetProperty("triggerCount").GetInt32());
        Assert.False(detail.RootElement.GetProperty("authenticityVerified").GetBoolean());
        Assert.False(detail.RootElement.GetProperty("fullJsonSchemaValidated").GetBoolean());
        Assert.False(detail.RootElement.GetProperty("implementationVerified").GetBoolean());
        Assert.Equal("caller-supplied-unverified", detail.RootElement.GetProperty("provenance").GetString());
        Assert.Equal(new[] { "VALIDATING", "PARSER_ACCEPTED" }, sink.Events.Select(audit => audit.Status));
        Assert.All(sink.Events, audit =>
        {
            Assert.Equal(envelope.CorrelationId, audit.CorrelationId);
            Assert.Equal(envelope.CausationId, audit.CausationId);
            Assert.Equal(handler.TriggerId, audit.TriggerId);
            Assert.Equal(TimeSpan.Zero, audit.TimestampUtc.Offset);
        });
        Assert.DoesNotContain("private-", result.Detail + input + JsonSerializer.Serialize(sink.Events) + string.Join("", logger.Messages));
    }

    [Fact]
    public async Task Cancellation_after_start_emits_terminal_audit_with_independent_token()
    {
        using var cancellation = new CancellationTokenSource();
        var sink = new AuditSink
        {
            OnPublish = (audit, _) =>
            {
                if (audit.Status == "VALIDATING") cancellation.Cancel();
            },
        };
        var envelope = Envelope();
        var handler = new KrptSchemaValidationHandler(new(Catalog), sink, new RecordingLogger());

        var error = await Assert.ThrowsAnyAsync<OperationCanceledException>(() => handler.HandleAsync(envelope, cancellation.Token));

        Assert.Equal(cancellation.Token, error.CancellationToken);
        Assert.Equal(new[] { "VALIDATING", "CANCELLED" }, sink.Events.Select(audit => audit.Status));
        var terminal = sink.Events[^1];
        Assert.Equal("krpt.schema.validation.failed", terminal.EventType);
        Assert.Equal(KrptSeverity.High, terminal.Severity);
        Assert.Equal(envelope.CorrelationId, terminal.CorrelationId);
        Assert.Equal(envelope.CausationId, terminal.CausationId);
        Assert.NotEqual(cancellation.Token, sink.Tokens[^1]);
        Assert.True(sink.Tokens[^1].CanBeCanceled);
        Assert.False(sink.Tokens[^1].IsCancellationRequested);
    }

    [Fact]
    public async Task Cancelled_terminal_audit_failure_is_sanitized_and_never_returns_success()
    {
        using var cancellation = new CancellationTokenSource();
        var sink = new AuditSink
        {
            FailOnCall = 2,
            OnPublish = (_, _) => cancellation.Cancel(),
        };
        var logger = new RecordingLogger();
        var handler = new KrptSchemaValidationHandler(new(Catalog), sink, logger);
        var error = await Assert.ThrowsAsync<InvalidOperationException>(() => handler.HandleAsync(Envelope(), cancellation.Token));
        Assert.Equal(2, sink.Calls);
        Assert.Null(error.InnerException);
        Assert.DoesNotContain("private-", error.ToString() + string.Join("", logger.Messages));
        Assert.Contains(logger.Messages, message => message.Contains("AUDIT_UNAVAILABLE", StringComparison.Ordinal));
    }

    [Theory]
    [InlineData("{private-malformed")]
    [InlineData("[]")]
    [InlineData("{\"schemaVersion\":42,\"domains\":[]}")]
    [InlineData("{\"schemaVersion\":\"1\",\"domains\":[]}")]
    [InlineData("{\"schemaVersion\":\"1\",\"domains\":[null]}")]
    [InlineData("{\"schemaVersion\":\"1\",\"domains\":[{\"id\":\"SYSTEM\",\"triggers\":[{\"id\":\"private-duplicate\"},{\"id\":\"private-duplicate\"}]}]}")]
    [InlineData("{\"schemaVersion\":\"1\",\"domains\":[{\"id\":\"SYSTEM\",\"triggers\":[{\"id\":\"private-id\",\"kind\":\"private-invalid-kind\"}]}]}")]
    public async Task Actual_parser_rejections_are_audited_and_sanitized(string json)
    {
        Assert.ThrowsAny<Exception>(() => KrptTriggerRegistry.Load(json));
        var sink = new AuditSink();
        var logger = new RecordingLogger();
        var result = await new KrptSchemaValidationHandler(new(json), sink, logger).HandleAsync(Envelope());
        Assert.False(result.Executed);
        Assert.Equal(KrptRefusalReason.EvidenceMismatch, result.Refusal);
        Assert.Equal("PARSER_REJECTED", sink.Events[^1].Status);
        Assert.DoesNotContain("private-", result.Detail + JsonSerializer.Serialize(sink.Events) + string.Join("", logger.Messages));
    }

    [Theory]
    [InlineData("\"schemaVersion\":\"private-shadow\",")]
    [InlineData("\"schema\\u0056ersion\":\"private-shadow\",")]
    [InlineData("\"private-extension\":{\"name\":1,\"name\":2},")]
    [InlineData("\"private-extension\":[{\"name\":1,\"na\\u006de\":2}],")]
    [InlineData("\"private-extension\":\"\\uD800\",")]
    [InlineData("\"private-\\uD800\":1,")]
    public async Task Ambiguous_or_malformed_json_is_refused(string property)
    {
        var json = Catalog.Insert(1, property);
        await AssertParserRefusal(json);
    }

    [Theory]
    [InlineData("\"kind\":42")]
    [InlineData("\"kind\":null")]
    [InlineData("\"kind\":{}")]
    [InlineData("\"rbacRoles\":\"private-role\"")]
    [InlineData("\"rbacRoles\":[\"private-role\",42]")]
    [InlineData("\"notes\":false")]
    [InlineData("\"id\":\"private-shadow\",\"id\":\"private-final\"")]
    public async Task Malformed_trigger_properties_are_refused(string property)
    {
        var json = "{\"schemaVersion\":\"1\",\"domains\":[{\"id\":\"SYSTEM\",\"triggers\":[{" +
            (property.StartsWith("\"id\"", StringComparison.Ordinal) ? "" : "\"id\":\"private-trigger\",") +
            property + "}]}]}";
        await AssertParserRefusal(json);
    }

    [Theory]
    [InlineData("\"defaults\":null")]
    [InlineData("\"defaults\":[]")]
    [InlineData("\"defaults\":{\"risk\":42}")]
    [InlineData("\"defaults\":{\"mode\":false}")]
    [InlineData("\"defaults\":{\"authorization\":[]}")]
    [InlineData("\"defaults\":{\"kind\":\"POLICY\",\"kind\":\"EVENT\"}")]
    [InlineData("\"boundary\":42")]
    [InlineData("\"requiresExternalAuthority\":\"true\"")]
    [InlineData("\"requiresExternalAuthority\":null")]
    [InlineData("\"requiresExternalAuthority\":true,\"requiresExternalAuthority\":false")]
    public async Task Malformed_domain_properties_are_refused(string property)
    {
        await AssertParserRefusal(Catalog.Replace("\"triggers\":", property + ",\"triggers\":", StringComparison.Ordinal));
    }

    [Fact]
    public async Task Escaped_equivalent_domain_default_property_is_refused_before_parser_acceptance()
    {
        var json = Catalog.Replace("\"triggers\":",
            "\"defaults\":{\"kind\":\"POLICY\",\"ki\\u006ed\":\"EVENT\"},\"triggers\":", StringComparison.Ordinal);
        await AssertParserRefusal(json);
    }

    [Fact]
    public async Task Invalid_raw_utf16_and_excessive_depth_are_refused()
    {
        await AssertParserRefusal(Catalog.Insert(1, "\"private-extension\":\"" + '\uD800' + "\","));
        await AssertParserRefusal(Catalog.Insert(1, "\"private-extension\":" + new string('[', 65) + "0" + new string(']', 65) + ","));
    }

    [Fact]
    public async Task Valid_extensions_unicode_and_separate_object_names_remain_accepted()
    {
        var json = Catalog.Insert(1, "\"private-extension\":[{\"name\":\"\\uD83D\\uDE00\"},{\"name\":null,\"Name\":false}],")
            .Replace("\"triggers\":", "\"requiresExternalAuthority\":false,\"defaults\":{\"risk\":\"LOW\"},\"triggers\":", StringComparison.Ordinal)
            .Replace("\"kind\":\"POLICY\"", "\"kind\":\"POLICY\",\"rbacRoles\":[\"private-role\"],\"notes\":\"\"", StringComparison.Ordinal);
        var sink = new AuditSink();
        var logger = new RecordingLogger();
        var result = await new KrptSchemaValidationHandler(new(json), sink, logger).HandleAsync(Envelope());
        Assert.True(result.Executed);
        using var detail = JsonDocument.Parse(result.Detail!);
        Assert.True(detail.RootElement.GetProperty("parserAccepted").GetBoolean());
        Assert.False(detail.RootElement.GetProperty("fullJsonSchemaValidated").GetBoolean());
        Assert.False(detail.RootElement.GetProperty("authenticityVerified").GetBoolean());
        Assert.False(detail.RootElement.GetProperty("implementationVerified").GetBoolean());
        Assert.Equal(1, detail.RootElement.GetProperty("triggerCount").GetInt32());
        Assert.DoesNotContain("private-", result.Detail + JsonSerializer.Serialize(sink.Events) + string.Join("", logger.Messages));
    }

    [Fact]
    public async Task Oversized_utf8_audit_failure_is_not_retried_as_a_parser_failure()
    {
        var sink = new AuditSink { FailOnCall = 2 };
        var logger = new RecordingLogger();
        var json = new string('\u0800', KrptSchemaValidationHandler.MaxCatalogUtf8Bytes / 2);
        var handler = new KrptSchemaValidationHandler(new(json), sink, logger);
        var error = await Assert.ThrowsAsync<InvalidOperationException>(() => handler.HandleAsync(Envelope()));
        Assert.Equal(2, sink.Calls);
        Assert.Null(error.InnerException);
        Assert.DoesNotContain("private-", error.ToString() + string.Join("", logger.Messages));
    }

    private static async Task AssertParserRefusal(string json)
    {
        var sink = new AuditSink();
        var logger = new RecordingLogger();
        var result = await new KrptSchemaValidationHandler(new(json), sink, logger).HandleAsync(Envelope());
        Assert.False(result.Executed);
        Assert.Equal(KrptRefusalReason.EvidenceMismatch, result.Refusal);
        Assert.Equal(new[] { "VALIDATING", "PARSER_REJECTED" }, sink.Events.Select(audit => audit.Status));
        using var detail = JsonDocument.Parse(result.Detail!);
        Assert.False(detail.RootElement.GetProperty("parserAccepted").GetBoolean());
        Assert.False(detail.RootElement.GetProperty("fullJsonSchemaValidated").GetBoolean());
        Assert.DoesNotContain("private-", result.Detail + JsonSerializer.Serialize(sink.Events) + string.Join("", logger.Messages));
    }

    [Theory]
    [InlineData(null)]
    [InlineData("")]
    [InlineData(" ")]
    [InlineData("oversize-ascii")]
    [InlineData("oversize-utf8")]
    public async Task Missing_and_oversized_input_fails_closed(string? input)
    {
        var json = input switch
        {
            "oversize-ascii" => new string('a', KrptSchemaValidationHandler.MaxCatalogUtf8Bytes + 1),
            "oversize-utf8" => new string('\u0800', KrptSchemaValidationHandler.MaxCatalogUtf8Bytes / 2),
            _ => input,
        };
        var sink = new AuditSink();
        var result = await new KrptSchemaValidationHandler(new(json!), sink, new RecordingLogger()).HandleAsync(Envelope());
        Assert.False(result.Executed);
        Assert.Equal("INVALID_INPUT", sink.Events[^1].Status);
    }

    [Fact]
    public async Task Every_non_validate_mode_is_refused_and_observe_dispatch_remains_inert()
    {
        foreach (var mode in Enum.GetValues<KrptExecutionMode>().Append((KrptExecutionMode)999)
                     .Where(mode => mode != KrptExecutionMode.Validate))
        {
            var sink = new AuditSink();
            var handler = new KrptSchemaValidationHandler(new(Catalog), sink, new RecordingLogger());
            var result = await handler.HandleAsync(Envelope(mode));
            Assert.False(result.Executed);
            Assert.Equal("UNSUPPORTED_MODE", Assert.Single(sink.Events).Status);
        }
        var observeSink = new AuditSink();
        var dispatcher = new KrptDispatcher(KrptConformanceTests.LoadRegistry(),
            [new KrptSchemaValidationHandler(new(Catalog), observeSink, new RecordingLogger())]);
        Assert.Equal(KrptRefusalReason.ObserveMode,
            (await dispatcher.DispatchAsync(Envelope(KrptExecutionMode.Observe))).Refusal);
        Assert.Empty(observeSink.Events);
    }

    [Theory]
    [InlineData(1, false)]
    [InlineData(2, false)]
    [InlineData(2, true)]
    public async Task Audit_failure_never_returns_a_result_or_leaks_exception(int failOnCall, bool malformed)
    {
        var sink = new AuditSink { FailOnCall = failOnCall };
        var logger = new RecordingLogger();
        var handler = new KrptSchemaValidationHandler(new(malformed ? "{" : Catalog), sink, logger);
        var error = await Assert.ThrowsAsync<InvalidOperationException>(() => handler.HandleAsync(Envelope()));
        Assert.Null(error.InnerException);
        Assert.DoesNotContain("private-", error.ToString() + string.Join("", logger.Messages));
        Assert.Equal(failOnCall, sink.Calls);
        Assert.Contains("AUDIT_UNAVAILABLE", logger.Messages[^1]);
    }

    [Fact]
    public async Task Cancellation_and_invalid_envelopes_never_report_success()
    {
        var sink = new AuditSink();
        var handler = new KrptSchemaValidationHandler(new(Catalog), sink, new RecordingLogger());
        await Assert.ThrowsAnyAsync<OperationCanceledException>(() => handler.HandleAsync(Envelope(), new CancellationToken(true)));
        await Assert.ThrowsAsync<ArgumentException>(() => handler.HandleAsync(Envelope() with { TriggerId = "KRPT.SCHEMA.MIGRATION" }));
        await Assert.ThrowsAsync<ArgumentException>(() => handler.HandleAsync(Envelope() with { Boundary = KrptBoundary.ExternalVerifiedFact }));
        await Assert.ThrowsAsync<ArgumentException>(() => handler.HandleAsync(Envelope() with { CorrelationId = "" }));
        Assert.Empty(sink.Events);
        Assert.Throws<ArgumentNullException>(() => new KrptSchemaValidationHandler(new(Catalog), null!, new RecordingLogger()));
    }
}