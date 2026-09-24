using System.Text.Json;
using KoreNet.Common.Krpt;
using Xunit;

namespace KoreNet.Krpt.Tests;

public sealed class KrptOracleHandlerTests
{
    private const string Tenant = "b0b4e6d2-5f3a-4a8e-9c1e-2d7f6a0b3c55";
    private const string Source = "koreoracle-omega-ultra";
    private const string OracleRef = "oracle/koreoracle/eth-usd";

    private sealed class Sink : IKrptOracleAuditSink
    {
        public List<KrptOracleAudit> Events { get; } = [];
        public Func<KrptOracleAudit, CancellationToken, Task>? OnPublish { get; init; }

        public Task PublishAsync(KrptOracleAudit audit, CancellationToken ct)
        {
            Events.Add(audit);
            return OnPublish?.Invoke(audit, ct) ?? Task.CompletedTask;
        }
    }

    private static KrptTriggerRegistry Registry() => KrptConformanceTests.LoadRegistry();

    public static TheoryData<string> EveryOracleTrigger()
    {
        var data = new TheoryData<string>();
        foreach (var spec in Registry().InDomain("ORACLE"))
        {
            data.Add(spec.Id);
        }

        return data;
    }

    private static KrptOracleHandlerBase Handler(string triggerId, KrptTriggerRegistry registry, Sink sink)
    {
        var type = typeof(KrptDispatcher).Assembly.GetTypes().Single(candidate =>
            !candidate.IsAbstract && typeof(KrptOracleHandlerBase).IsAssignableFrom(candidate) &&
            (string?)candidate.GetField("Id")?.GetValue(null) == triggerId);
        return (KrptOracleHandlerBase)Activator.CreateInstance(type, registry, sink)!;
    }

    private static KrptEnvelope Envelope(KrptTriggerSpec spec) => new()
    {
        TriggerId = spec.Id,
        KrptId = "krpt-" + spec.Id.ToLowerInvariant(),
        Kind = spec.Kind,
        Domain = spec.Domain,
        Version = "1.0.0",
        CorrelationId = "corr-oracle-0001",
        CausationId = "cause-oracle-0001",
        IdempotencyKey = "idem-oracle-0001",
        ExecutionMode = KrptExecutionMode.Validate,
        Risk = spec.Risk,
        Authorization = spec.Authorization,
        Boundary = spec.Boundary,
        AuditClassification = spec.AuditClassification,
        DataClassification = spec.DataClassification,
        OrganizationId = Tenant,
        SourceSystem = Source,
        EntityId = OracleRef,
        CreatedAt = DateTimeOffset.UnixEpoch,
    };

    [Fact]
    public void Every_catalog_oracle_trigger_has_a_concrete_handler()
    {
        var declared = Registry().InDomain("ORACLE").Select(s => s.Id)
            .OrderBy(id => id, StringComparer.Ordinal).ToArray();
        var implemented = typeof(KrptDispatcher).Assembly.GetTypes()
            .Where(t => !t.IsAbstract && typeof(KrptOracleHandlerBase).IsAssignableFrom(t))
            .Select(t => (string?)t.GetField("Id")?.GetValue(null))
            .Where(id => id is not null).OrderBy(id => id, StringComparer.Ordinal).ToArray();

        Assert.Equal(declared, implemented);
    }

    [Theory]
    [MemberData(nameof(EveryOracleTrigger))]
    public async Task A_well_formed_feed_event_is_recorded(string triggerId)
    {
        var registry = Registry();
        var sink = new Sink();

        var result = await Handler(triggerId, registry, sink).HandleAsync(Envelope(registry.Get(triggerId)));

        Assert.True(result.Executed);
        var audit = Assert.Single(sink.Events);
        Assert.Equal("ORACLE_FEED_EVENT_REPORTED", audit.Status);
        Assert.EndsWith(".completed", audit.EventType, StringComparison.Ordinal);
        Assert.Equal(Source, audit.ReportedBy);
    }

    /// <summary>
    /// An oracle asserts external facts by definition, and this handler runs in a leaf project
    /// with no feed client. Freshness and quorum are exactly the properties an unverified
    /// observer cannot establish, so the result records only that a feed event was reported.
    /// </summary>
    [Theory]
    [MemberData(nameof(EveryOracleTrigger))]
    public async Task No_handler_claims_market_evidence_it_cannot_verify(string triggerId)
    {
        var registry = Registry();
        var sink = new Sink();

        var result = await Handler(triggerId, registry, sink).HandleAsync(Envelope(registry.Get(triggerId)));

        Assert.Contains("\"priceVerifiedByHandler\":false", result.Detail);
        Assert.Contains("\"quorumVerifiedByHandler\":false", result.Detail);
        Assert.Contains("\"freshnessVerifiedByHandler\":false", result.Detail);
        Assert.Contains("\"oracleSuspendedByHandler\":false", result.Detail);
        Assert.Contains("\"financialStateChanged\":false", result.Detail);
        Assert.Contains("\"externalAuthorityVerified\":false", result.Detail);
        Assert.Contains("oracle-subject-identifier-unverified", result.Detail);
        // Nothing in the payload is affirmed: every boolean the handler emits is a disclaimer.
        Assert.DoesNotContain(":true", result.Detail, StringComparison.Ordinal);
    }

    /// <summary>
    /// A figure is the thing this handler must never produce: a price, an FX rate, a deviation, a
    /// quorum count or an age would all read as measured whether or not anything measured them.
    /// </summary>
    [Theory]
    [MemberData(nameof(EveryOracleTrigger))]
    public async Task No_price_rate_freshness_or_quorum_figure_reaches_the_detail_or_the_audit(string triggerId)
    {
        var registry = Registry();
        var sink = new Sink();

        var result = await Handler(triggerId, registry, sink).HandleAsync(Envelope(registry.Get(triggerId)));
        var auditJson = JsonSerializer.Serialize(Assert.Single(sink.Events));

        Assert.Empty(NumericTokens(result.Detail!));
        Assert.Empty(NumericTokens(auditJson));
        foreach (var banned in new[]
                 {
                     "price", "rate", "fxRate", "exchangeRate", "deviation", "median", "confidence",
                     "quorumSize", "sourceCount", "staleness", "ageSeconds", "observedValue", "amount",
                 })
        {
            Assert.DoesNotContain($"\"{banned}\"", result.Detail, StringComparison.OrdinalIgnoreCase);
            Assert.DoesNotContain($"\"{banned}\"", auditJson, StringComparison.OrdinalIgnoreCase);
        }
    }

    private static List<string> NumericTokens(string json)
    {
        var found = new List<string>();
        using var document = JsonDocument.Parse(json);
        Walk(document.RootElement);
        return found;

        void Walk(JsonElement element)
        {
            switch (element.ValueKind)
            {
                case JsonValueKind.Number:
                    found.Add(element.GetRawText());
                    break;
                case JsonValueKind.Object:
                    foreach (var property in element.EnumerateObject()) Walk(property.Value);
                    break;
                case JsonValueKind.Array:
                    foreach (var item in element.EnumerateArray()) Walk(item);
                    break;
            }
        }
    }

    [Fact]
    public void A_value_claiming_field_name_is_refused()
    {
        var error = Assert.Throws<InvalidOperationException>(() =>
            KrptOracleEvidence.AssertMakesNoMarketClaim(
                """{"price":"1234.56"}""", "KRPT.ORACLE.DATA_VALIDATED"));

        Assert.Contains("price", error.Message, StringComparison.OrdinalIgnoreCase);
        Assert.Contains("oracleReference", error.Message, StringComparison.Ordinal);
        Assert.Contains("KRPT.ORACLE.DATA_VALIDATED", error.Message, StringComparison.Ordinal);
    }

    [Fact]
    public void A_bare_number_is_refused_even_under_an_innocuous_field_name()
    {
        var error = Assert.Throws<InvalidOperationException>(() =>
            KrptOracleEvidence.AssertMakesNoMarketClaim(
                """{"observation":{"reported":[3512.75]}}""", "KRPT.ORACLE.DEVIATION_DETECTED"));

        Assert.Contains("3512.75", error.Message, StringComparison.Ordinal);
        Assert.Contains("KRPT.ORACLE.DEVIATION_DETECTED", error.Message, StringComparison.Ordinal);
    }

    [Fact]
    public void The_shape_check_does_not_treat_a_named_subject_as_a_verified_oracle()
    {
        Assert.Equal("oracle-subject-identifier-unverified", KrptOracleEvidence.DescribeShape(OracleRef));
        Assert.Equal("absent", KrptOracleEvidence.DescribeShape(null));
        Assert.Equal("absent", KrptOracleEvidence.DescribeShape(string.Empty));
    }

    [Theory]
    [InlineData(null, Tenant, Source, "ORACLE_REFERENCE_MISSING")]
    [InlineData(OracleRef, null, Source, "TENANT_MISSING")]
    [InlineData(OracleRef, Tenant, null, "SOURCE_SYSTEM_MISSING")]
    public async Task An_unsourced_feed_event_is_refused_and_still_audited(
        string? reference, string? tenant, string? source, string expected)
    {
        var registry = Registry();
        var spec = registry.Get(KrptOracleDataValidatedHandler.Id);
        var sink = new Sink();

        var result = await Handler(spec.Id, registry, sink).HandleAsync(
            Envelope(spec) with { EntityId = reference, OrganizationId = tenant, SourceSystem = source });

        Assert.False(result.Executed);
        Assert.Equal(expected, result.Detail);
        Assert.EndsWith(".refused", Assert.Single(sink.Events).EventType, StringComparison.Ordinal);
    }

    [Theory]
    [MemberData(nameof(EveryOracleTrigger))]
    public async Task Declared_policy_metadata_cannot_be_contradicted_by_the_caller(string triggerId)
    {
        var registry = Registry();
        var sink = new Sink();

        var result = await Handler(triggerId, registry, sink).HandleAsync(
            Envelope(registry.Get(triggerId)) with { AuditClassification = "OPERATIONAL" });

        Assert.False(result.Executed);
        Assert.Equal("INVALID_METADATA", result.Detail);
        Assert.Empty(sink.Events);
    }

    [Theory]
    [MemberData(nameof(EveryOracleTrigger))]
    public async Task Observe_mode_resolves_the_handler_but_does_not_run_it(string triggerId)
    {
        var registry = Registry();
        var sink = new Sink();

        var result = await Handler(triggerId, registry, sink).HandleAsync(
            Envelope(registry.Get(triggerId)) with { ExecutionMode = KrptExecutionMode.Observe });

        Assert.False(result.Executed);
        Assert.Equal(KrptRefusalReason.ObserveMode, result.Refusal);
        Assert.Empty(sink.Events);
    }

    /// <summary>
    /// No KRPT handler in this repository actuates. SUSPEND is declared EMERGENCY_STOP and RESTORE
    /// APPROVAL_REQUIRED for the operation itself; asking this handler to run in either mode must
    /// be refused, not silently downgraded to a recording.
    /// </summary>
    [Theory]
    [InlineData("KRPT.ORACLE.SUSPEND", KrptExecutionMode.EmergencyStop)]
    [InlineData("KRPT.ORACLE.SUSPEND", KrptExecutionMode.LiveExecution)]
    [InlineData("KRPT.ORACLE.RESTORE", KrptExecutionMode.ApprovalRequired)]
    [InlineData("KRPT.ORACLE.RESTORE", KrptExecutionMode.ControlledExecution)]
    [InlineData("KRPT.ORACLE.COMPROMISED", KrptExecutionMode.LiveExecution)]
    [InlineData("KRPT.ORACLE.DATA_VALIDATED", KrptExecutionMode.ControlledExecution)]
    public async Task An_actuating_execution_mode_is_refused(string triggerId, KrptExecutionMode mode)
    {
        var registry = Registry();
        var sink = new Sink();

        var result = await Handler(triggerId, registry, sink).HandleAsync(
            Envelope(registry.Get(triggerId)) with { ExecutionMode = mode });

        Assert.False(result.Executed);
        Assert.Equal(KrptRefusalReason.NotAuthorized, result.Refusal);
        Assert.Equal("UNSUPPORTED_MODE", result.Detail);
        Assert.Empty(sink.Events);
    }

    [Fact]
    public async Task A_failing_audit_transport_refuses_rather_than_reporting_success()
    {
        var registry = Registry();
        var spec = registry.Get(KrptOracleQuorumFailedHandler.Id);
        var sink = new Sink { OnPublish = (_, _) => throw new InvalidOperationException("bus down") };

        var error = await Assert.ThrowsAsync<InvalidOperationException>(
            () => Handler(spec.Id, registry, sink).HandleAsync(Envelope(spec)));

        Assert.Equal("Oracle audit delivery unconfirmed.", error.Message);
    }

    [Fact]
    public async Task Ungated_oracle_triggers_are_reachable_through_the_dispatcher()
    {
        var registry = Registry();
        var sink = new Sink();
        var dispatcher = new KrptDispatcher(registry);
        foreach (var spec in registry.InDomain("ORACLE"))
        {
            dispatcher.Register(Handler(spec.Id, registry, sink));
        }

        var ungated = registry.InDomain("ORACLE").Where(s => !s.IsGated).ToArray();
        Assert.NotEmpty(ungated);

        foreach (var spec in ungated)
        {
            var result = await dispatcher.DispatchAsync(Envelope(spec));

            Assert.True(result.Executed, spec.Id);
            Assert.NotEqual(KrptRefusalReason.NotImplemented, result.Refusal);
        }
    }
}
