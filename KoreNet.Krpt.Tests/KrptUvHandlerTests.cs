using System.Text.Json;
using KoreNet.Common.Krpt;
using Xunit;

namespace KoreNet.Krpt.Tests;

public sealed class KrptUvHandlerTests
{
    private const string Tenant = "b41e7a92-3c58-4d16-9f07-2ae85d3b6c14";
    private const string Source = "korenet-uv-verifier-2";
    private const string Subject = "uv-evidence-bundle-4f8c23a1";

    private sealed class Sink : IKrptUvAuditSink
    {
        public List<KrptUvAudit> Events { get; } = [];
        public Func<KrptUvAudit, CancellationToken, Task>? OnPublish { get; init; }

        public Task PublishAsync(KrptUvAudit audit, CancellationToken ct)
        {
            Events.Add(audit);
            return OnPublish?.Invoke(audit, ct) ?? Task.CompletedTask;
        }
    }

    private static KrptTriggerRegistry Registry() => KrptConformanceTests.LoadRegistry();

    public static TheoryData<string> EveryUvTrigger()
    {
        var data = new TheoryData<string>();
        foreach (var spec in Registry().InDomain("UV"))
        {
            data.Add(spec.Id);
        }

        return data;
    }

    private static KrptUvHandlerBase Handler(string triggerId, KrptTriggerRegistry registry, Sink sink)
    {
        var type = typeof(KrptDispatcher).Assembly.GetTypes().Single(candidate =>
            !candidate.IsAbstract && typeof(KrptUvHandlerBase).IsAssignableFrom(candidate) &&
            (string?)candidate.GetField("Id")?.GetValue(null) == triggerId);
        return (KrptUvHandlerBase)Activator.CreateInstance(type, registry, sink)!;
    }

    private static KrptEnvelope Envelope(KrptTriggerSpec spec) => new()
    {
        TriggerId = spec.Id,
        KrptId = "krpt-" + spec.Id.ToLowerInvariant(),
        Kind = spec.Kind,
        Domain = spec.Domain,
        Version = "1.0.0",
        CorrelationId = "corr-uv-0001",
        CausationId = "cause-uv-0001",
        IdempotencyKey = "idem-uv-0001",
        ExecutionMode = KrptExecutionMode.Validate,
        Risk = spec.Risk,
        Authorization = spec.Authorization,
        Boundary = spec.Boundary,
        AuditClassification = spec.AuditClassification,
        DataClassification = spec.DataClassification,
        OrganizationId = Tenant,
        SourceSystem = Source,
        EntityId = Subject,
        ExternalSystemReferences = [Subject, "registry-extract-9"],
        CreatedAt = DateTimeOffset.UnixEpoch,
    };

    [Fact]
    public void Every_uv_trigger_has_a_concrete_handler()
    {
        var declared = Registry().InDomain("UV").Select(spec => spec.Id)
            .OrderBy(id => id, StringComparer.Ordinal).ToArray();
        var implemented = typeof(KrptDispatcher).Assembly.GetTypes()
            .Where(type => !type.IsAbstract && typeof(KrptUvHandlerBase).IsAssignableFrom(type))
            .Select(type => (string?)type.GetField("Id")?.GetValue(null))
            .Where(id => id is not null).OrderBy(id => id, StringComparer.Ordinal).ToArray();

        Assert.Equal(8, declared.Length);
        Assert.Equal(declared, implemented);
    }

    [Theory]
    [MemberData(nameof(EveryUvTrigger))]
    public async Task A_sourced_observation_is_recorded_and_no_verification_is_claimed(string triggerId)
    {
        var registry = Registry();
        Assert.True(registry.TryGet(triggerId, out var spec));
        var sink = new Sink();

        var result = await Handler(triggerId, registry, sink)
            .HandleAsync(Envelope(spec)).WaitAsync(KrptTestTimeouts.HarnessGuard);

        Assert.True(result.Executed);
        var detail = JsonDocument.Parse(result.Detail!).RootElement;
        Assert.Equal("VERIFICATION_EVENT_RECORDED", detail.GetProperty("status").GetString());
        foreach (var claim in new[] { "sourceVerifiedByHandler", "crosscheckPerformedByHandler",
            "quorumEvaluatedByHandler", "evidenceAuthenticatedByHandler",
            "authorityGrantedByHandler", "externalSourceContacted" })
        {
            Assert.False(detail.GetProperty(claim).GetBoolean(), claim);
        }

        Assert.EndsWith(".completed", sink.Events.Single().EventType, StringComparison.Ordinal);
    }

    [Theory]
    [MemberData(nameof(EveryUvTrigger))]
    public async Task The_evidence_subject_is_pseudonymised(string triggerId)
    {
        var registry = Registry();
        Assert.True(registry.TryGet(triggerId, out var spec));
        var sink = new Sink();

        var result = await Handler(triggerId, registry, sink)
            .HandleAsync(Envelope(spec)).WaitAsync(KrptTestTimeouts.HarnessGuard);

        Assert.DoesNotContain(Subject, result.Detail!, StringComparison.Ordinal);
        Assert.Equal(KrptPii.Reference(Subject),
            JsonDocument.Parse(result.Detail!).RootElement.GetProperty("subjectReference").GetString());
        Assert.DoesNotContain(Subject, JsonSerializer.Serialize(sink.Events.Single()), StringComparison.Ordinal);
    }

    /// <summary>
    /// Every trigger in the domain accepts VALIDATE, including SOURCE_FOUND, which declares
    /// OBSERVE. That is not an oversight: the dispatcher short-circuits OBSERVE mode before a
    /// handler is reached, and the spec-level OBSERVE gate applies only to COMMAND triggers.
    /// </summary>
    [Theory]
    [MemberData(nameof(EveryUvTrigger))]
    public async Task Every_mode_other_than_validate_is_refused(string triggerId)
    {
        var registry = Registry();
        Assert.True(registry.TryGet(triggerId, out var spec));
        var sink = new Sink();

        foreach (var mode in Enum.GetValues<KrptExecutionMode>()
            .Where(mode => mode != KrptExecutionMode.Validate))
        {
            var result = await Handler(triggerId, registry, sink)
                .HandleAsync(Envelope(spec) with { ExecutionMode = mode })
                .WaitAsync(KrptTestTimeouts.HarnessGuard);

            Assert.False(result.Executed, $"{triggerId} accepted {mode}");
            Assert.Equal("UNSUPPORTED_MODE", result.Detail);
        }

        Assert.Empty(sink.Events);
    }

    /// <summary>Guards the claim above: a catalog edit moving a trigger off VALIDATE would
    /// otherwise silently change which modes the domain accepts.</summary>
    [Fact]
    public void Seven_triggers_declare_validate_and_source_found_declares_observe()
    {
        var byMode = Registry().InDomain("UV").ToLookup(spec => spec.Mode);

        Assert.Equal(7, byMode[KrptExecutionMode.Validate].Count());
        Assert.Equal(KrptUvSourceFoundHandler.Id,
            Assert.Single(byMode[KrptExecutionMode.Observe]).Id);
    }

    [Theory]
    [InlineData("", Tenant, Source, "SUBJECT_REFERENCE_MISSING")]
    [InlineData(Subject, "", Source, "TENANT_MISSING")]
    [InlineData(Subject, Tenant, "", "SOURCE_SYSTEM_MISSING")]
    public async Task Unattributable_observations_are_refused(
        string entityId, string tenant, string source, string expected)
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptUvSourceVerifiedHandler.Id, out var spec));
        var sink = new Sink();

        var result = await Handler(KrptUvSourceVerifiedHandler.Id, registry, sink).HandleAsync(
            Envelope(spec) with { EntityId = entityId, OrganizationId = tenant, SourceSystem = source })
            .WaitAsync(KrptTestTimeouts.HarnessGuard);

        Assert.False(result.Executed);
        Assert.Equal(expected, result.Detail);
        Assert.EndsWith(".refused", sink.Events.Single().EventType, StringComparison.Ordinal);
    }

    /// <summary>
    /// The domain's stated invariant, enforced: "UV is evidence verification, never an authority
    /// generator." A payload naming a verification outcome would become the authority.
    /// </summary>
    [Theory]
    [InlineData("{\"sourceVerified\":true}")]
    [InlineData("{\"verified\":false}")]
    [InlineData("{\"quorumReached\":true}")]
    [InlineData("{\"crosscheckPassed\":true}")]
    [InlineData("{\"authorityGranted\":true}")]
    [InlineData("{\"attested\":true}")]
    [InlineData("{\"nested\":{\"certified\":false}}")]
    public void A_payload_asserting_a_verification_outcome_is_refused(string payload)
    {
        var error = Assert.Throws<InvalidOperationException>(() =>
            KrptUvHandlerBase.AssertGeneratesNoAuthority(payload, KrptUvSourceVerifiedHandler.Id));

        Assert.Contains("never an authority generator", error.Message, StringComparison.Ordinal);
    }

    [Theory]
    [InlineData("{\"quorumSize\":3}")]
    [InlineData("{\"sourceCount\":5}")]
    [InlineData("{\"confidenceScore\":1}")]
    public void A_payload_reporting_an_unmeasured_figure_is_refused(string payload)
    {
        Assert.Throws<InvalidOperationException>(() =>
            KrptUvHandlerBase.AssertGeneratesNoAuthority(payload, KrptUvQuorumHandler.Id));
    }

    /// <summary>
    /// A bare number is refused before any name check. A quorum size and a confidence score are
    /// both just numbers, and a digit-matching guard would also match a timestamp's digits.
    /// </summary>
    [Fact]
    public void Any_numeric_value_is_refused_whatever_it_is_called()
    {
        var error = Assert.Throws<InvalidOperationException>(() =>
            KrptUvHandlerBase.AssertGeneratesNoAuthority(
                "{\"somethingHarmless\":7}", KrptUvRequestHandler.Id));

        Assert.Contains("carries a numeric value", error.Message, StringComparison.Ordinal);
    }

    [Fact]
    public void A_payload_carrying_the_raw_subject_is_refused()
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptUvCrosscheckHandler.Id, out var spec));

        var error = Assert.Throws<InvalidOperationException>(() =>
            KrptUvHandlerBase.AssertNoRawSubject(
                "{\"bundle\":\"" + Subject + "\"}", Envelope(spec)));

        Assert.Contains("contains the raw value", error.Message, StringComparison.Ordinal);
    }

    [Fact]
    public async Task An_unconfirmed_audit_delivery_fails_the_dispatch()
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptUvRejectHandler.Id, out var spec));
        var sink = new Sink { OnPublish = (_, _) => throw new InvalidOperationException("bus down") };

        await Assert.ThrowsAsync<InvalidOperationException>(() =>
            Handler(KrptUvRejectHandler.Id, registry, sink)
                .HandleAsync(Envelope(spec)).WaitAsync(KrptTestTimeouts.HarnessGuard));
    }

    [Fact]
    public async Task An_envelope_whose_metadata_contradicts_the_catalog_is_refused()
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptUvExpireHandler.Id, out var spec));
        var sink = new Sink();

        var result = await Handler(KrptUvExpireHandler.Id, registry, sink).HandleAsync(
            Envelope(spec) with { Risk = KrptRisk.Low }).WaitAsync(KrptTestTimeouts.HarnessGuard);

        Assert.False(result.Executed);
        Assert.Equal("INVALID_METADATA", result.Detail);
        Assert.Empty(sink.Events);
    }

    [Fact]
    public async Task An_envelope_addressed_to_another_trigger_is_refused()
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptUvRequestHandler.Id, out var spec));
        var sink = new Sink();

        var result = await Handler(KrptUvRequestHandler.Id, registry, sink).HandleAsync(
            Envelope(spec) with { TriggerId = KrptUvQuorumHandler.Id })
            .WaitAsync(KrptTestTimeouts.HarnessGuard);

        Assert.False(result.Executed);
        Assert.Equal("TRIGGER_MISMATCH", result.Detail);
        Assert.Empty(sink.Events);
    }

    /// <summary>The whole domain is FINANCIAL at HIGH risk; a downgrade would weaken the audit
    /// trail silently, so it is asserted rather than assumed.</summary>
    [Fact]
    public void The_domain_is_financial_and_high_risk_throughout()
    {
        foreach (var spec in Registry().InDomain("UV"))
        {
            Assert.Equal(KrptRisk.High, spec.Risk);
            Assert.Equal("FINANCIAL", spec.AuditClassification);
        }
    }
}
