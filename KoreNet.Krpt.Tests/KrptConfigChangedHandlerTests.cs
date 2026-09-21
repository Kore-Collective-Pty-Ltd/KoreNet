using System.Text.Json;
using KoreNet.Common.Krpt;
using Xunit;

namespace KoreNet.Krpt.Tests;

public sealed class KrptConfigChangedHandlerTests
{
    private sealed class AuditSink : IKrptConfigChangedAuditSink
    {
        public List<KrptConfigChangedAudit> Events { get; } = [];
        public Task PublishAsync(KrptConfigChangedAudit audit, CancellationToken ct)
        {
            ct.ThrowIfCancellationRequested();
            Events.Add(audit);
            return Task.CompletedTask;
        }
    }

    private static KrptConfigChangedEvidence Evidence()
    {
        var context = KrptConformanceTests.EnvelopeFor(
            KrptConformanceTests.LoadRegistry().Get(KrptConfigChangedHandler.Id), KrptExecutionMode.Validate) with
        {
            OrganizationId = "tenant-one", EntityId = "CFG-new", ActorId = "operator-one",
            SourceSystem = KrptConfigChangedHandler.Source, SourceEventId = Guid.NewGuid().ToString(),
            CausationId = Guid.NewGuid().ToString(), EvidenceReferences = ["CFG-old", "CFG-new"],
        };
        return new(context,
            new("CFG-old", "tenant-one", "test", "private-secret-key", "\"private-secret-before\"", 1, "superseded", context.CreatedAt.AddMinutes(-2)),
            new("CFG-new", "tenant-one", "test", "private-secret-key", "\"private-secret-after\"", 2, "active", context.CreatedAt.AddMinutes(-1)));
    }

    [Fact]
    public async Task Actual_prior_row_change_reaches_dispatcher_and_redacted_audit()
    {
        var evidence = Evidence();
        var sink = new AuditSink();
        var dispatcher = new KrptDispatcher(KrptConformanceTests.LoadRegistry(), [new KrptConfigChangedHandler(evidence, sink)]);
        var result = await dispatcher.DispatchAsync(evidence.Context);
        Assert.True(result.Executed);
        using var detail = JsonDocument.Parse(result.Detail!);
        Assert.True(detail.RootElement.GetProperty("changed").GetBoolean());
        Assert.Equal("CFG-old", detail.RootElement.GetProperty("previousEntryId").GetString());
        Assert.Equal(JsonValueKind.Null, detail.RootElement.GetProperty("runtimeConfigurationApplied").ValueKind);
        Assert.DoesNotContain("private-secret", JsonSerializer.Serialize(new { result, sink.Events }));
        var audit = Assert.Single(sink.Events);
        Assert.Equal(evidence.Context.SourceEventId, audit.SourceEventId);
        Assert.Equal(evidence.Context.CausationId, audit.CausationId);
    }

    [Theory]
    [InlineData(1, false, false, "PRIOR_STATE_UNAVAILABLE")]
    [InlineData(1, true, true, "CONFIGURATION_CREATED")]
    [InlineData(2, true, false, "PRIOR_STATE_UNAVAILABLE")]
    public async Task Missing_prior_state_is_never_invented(int version, bool lookupCompleted, bool executed, string status)
    {
        var evidence = Evidence();
        evidence = evidence with { Previous = null, PriorLookupCompleted = lookupCompleted,
            Committed = evidence.Committed with { Version = version },
            Context = evidence.Context with { EvidenceReferences = ["CFG-new"] } };
        var sink = new AuditSink();
        var result = await new KrptConfigChangedHandler(evidence, sink).HandleAsync(evidence.Context);
        Assert.Equal(executed, result.Executed);
        Assert.Equal(status, Assert.Single(sink.Events).Status);
        if (executed)
        {
            using var detail = JsonDocument.Parse(result.Detail!);
            Assert.False(detail.RootElement.GetProperty("changed").GetBoolean());
            Assert.Equal(JsonValueKind.Null, detail.RootElement.GetProperty("previousVersion").ValueKind);
        }
    }

    [Fact]
    public async Task New_version_with_identical_value_is_not_a_change()
    {
        var evidence = Evidence();
        evidence = evidence with { Committed = evidence.Committed with { ConfigValue = evidence.Previous!.ConfigValue } };
        var sink = new AuditSink();
        Assert.True((await new KrptConfigChangedHandler(evidence, sink).HandleAsync(evidence.Context)).Executed);
        Assert.Equal("CONFIGURATION_UNCHANGED", Assert.Single(sink.Events).Status);
    }

    [Theory]
    [InlineData("{\"a\":1,\"b\":2}", "{ \"b\":2.0, \"a\":1e0 }", "CONFIGURATION_UNCHANGED")]
    [InlineData("[1,2]", "[2,1]", "CONFIGURATION_CHANGED")]
    [InlineData("null", "{}", "CONFIGURATION_CHANGED")]
    [InlineData("9007199254740992", "9007199254740993", "CONFIGURATION_CHANGED")]
    [InlineData("{}", "{\"a\":1,\"a\":2}", "INVALID_CONFIG_VALUE")]
    [InlineData("not-json", "{}", "INVALID_CONFIG_VALUE")]
    public async Task Jsonb_values_use_structural_comparison(string before, string after, string status)
    {
        var evidence = Evidence();
        evidence = evidence with
        {
            Previous = evidence.Previous! with { ConfigValue = before },
            Committed = evidence.Committed with { ConfigValue = after },
        };
        var sink = new AuditSink();
        var result = await new KrptConfigChangedHandler(evidence, sink).HandleAsync(evidence.Context);
        Assert.Equal(status, Assert.Single(sink.Events).Status);
        Assert.Equal(status != "INVALID_CONFIG_VALUE", result.Executed);
    }

    [Fact]
    public async Task Adapter_dispatches_explicit_validation_but_preserves_observe_default()
    {
        var evidence = Evidence();
        var sink = new AuditSink();
        var registry = KrptConformanceTests.LoadRegistry();
        var adapter = new KrptConfigChangedAdapter(registry, sink);
        Assert.Equal(KrptExecutionMode.Observe, registry.Get(KrptConfigChangedHandler.Id).Mode);
        var observed = await adapter.DispatchAsync(evidence with
        {
            Context = evidence.Context with { ExecutionMode = KrptExecutionMode.Observe },
        });
        Assert.Equal(KrptRefusalReason.ObserveMode, observed.Refusal);
        Assert.Empty(sink.Events);
        Assert.True((await adapter.DispatchAsync(evidence)).Executed);
        Assert.Single(sink.Events);
    }

    [Theory]
    [InlineData("tenant")]
    [InlineData("key")]
    [InlineData("type")]
    [InlineData("version")]
    [InlineData("timestamp")]
    [InlineData("status")]
    public async Task Rejects_unrelated_or_nonsequential_prior_rows(string mismatch)
    {
        var evidence = Evidence();
        var previous = evidence.Previous!;
        previous = mismatch switch
        {
            "tenant" => previous with { TenantId = "other-tenant" },
            "key" => previous with { ConfigKey = "another-key" },
            "type" => previous with { ConfigType = "another-type" },
            "version" => previous with { Version = int.MaxValue },
            "timestamp" => previous with { CreatedAt = evidence.Context.CreatedAt.AddSeconds(1) },
            _ => previous with { Status = "active" },
        };
        var sink = new AuditSink();
        var result = await new KrptConfigChangedAdapter(KrptConformanceTests.LoadRegistry(), sink)
            .DispatchAsync(evidence with { Previous = previous });
        Assert.False(result.Executed);
        Assert.Equal("INVALID_PRIOR_EVIDENCE", result.Detail);
        Assert.Null(Assert.Single(sink.Events).PreviousEntryId);
    }

    [Fact]
    public async Task Null_references_refuse_without_throwing_or_leaking_values()
    {
        var evidence = Evidence();
        evidence = evidence with { Context = evidence.Context with { EvidenceReferences = null! } };
        var sink = new AuditSink();
        var result = await new KrptConfigChangedHandler(evidence, sink).HandleAsync(evidence.Context);
        Assert.Equal("INVALID_COMMITTED_EVIDENCE", result.Detail);
        Assert.DoesNotContain("private-secret", JsonSerializer.Serialize(sink.Events));
    }

    private sealed class FailingSink : IKrptConfigChangedAuditSink
    {
        public Task PublishAsync(KrptConfigChangedAudit audit, CancellationToken ct) =>
            throw new InvalidOperationException("private-secret-transport-diagnostic");
    }

    [Fact]
    public async Task Unconfirmed_audit_never_returns_success_or_transport_secret()
    {
        var evidence = Evidence();
        var error = await Assert.ThrowsAsync<InvalidOperationException>(() =>
            new KrptConfigChangedHandler(evidence, new FailingSink()).HandleAsync(evidence.Context));
        Assert.DoesNotContain("private-secret", error.ToString());
        Assert.Contains("unconfirmed", error.Message);
    }

    [Fact]
    public async Task Cancelled_evaluation_does_not_publish_completion()
    {
        var evidence = Evidence();
        var sink = new AuditSink();
        using var cancellation = new CancellationTokenSource();
        cancellation.Cancel();
        await Assert.ThrowsAnyAsync<OperationCanceledException>(() =>
            new KrptConfigChangedAdapter(KrptConformanceTests.LoadRegistry(), sink)
                .DispatchAsync(evidence, cancellation.Token));
        Assert.Empty(sink.Events);
    }
}