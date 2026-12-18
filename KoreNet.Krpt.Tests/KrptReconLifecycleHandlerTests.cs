using System.Text.Json;
using KoreNet.Common.Krpt;
using Xunit;

namespace KoreNet.Krpt.Tests;

public sealed class KrptReconLifecycleHandlerTests
{
    private const string Tenant = "d3517ea6-0b94-4c8d-a76f-2e415cb83d90";
    private const string Source = "korenet-recon-engine-1";
    private const string Subject = "recon-run-71c4ae09";

    /// <summary>The six observational triggers; MATCH and MISMATCH are evaluative and live in
    /// KoreReconcile.Core.Validation.</summary>
    private static readonly string[] Observational =
    [
        KrptReconApproveHandler.Id, KrptReconCompleteHandler.Id, KrptReconExceptionHandler.Id,
        KrptReconResolveHandler.Id, KrptReconScanHandler.Id, KrptReconStartHandler.Id,
    ];

    private sealed class Sink : IKrptReconLifecycleAuditSink
    {
        public List<KrptReconLifecycleAudit> Events { get; } = [];
        public Func<KrptReconLifecycleAudit, CancellationToken, Task>? OnPublish { get; init; }

        public Task PublishAsync(KrptReconLifecycleAudit audit, CancellationToken ct)
        {
            Events.Add(audit);
            return OnPublish?.Invoke(audit, ct) ?? Task.CompletedTask;
        }
    }

    private static KrptTriggerRegistry Registry() => KrptConformanceTests.LoadRegistry();

    public static TheoryData<string> EveryObservationalTrigger()
    {
        var data = new TheoryData<string>();
        foreach (var id in Observational)
        {
            data.Add(id);
        }

        return data;
    }

    /// <summary>START, EXCEPTION and COMPLETE declare RECONCILE and accept it; the rest accept
    /// VALIDATE.</summary>
    private static KrptExecutionMode AcceptedMode(string triggerId) =>
        triggerId == KrptReconStartHandler.Id || triggerId == KrptReconExceptionHandler.Id
            || triggerId == KrptReconCompleteHandler.Id
            ? KrptExecutionMode.Reconcile : KrptExecutionMode.Validate;

    private static KrptReconLifecycleHandlerBase Handler(
        string triggerId, KrptTriggerRegistry registry, Sink sink)
    {
        var type = typeof(KrptDispatcher).Assembly.GetTypes().Single(candidate =>
            !candidate.IsAbstract
            && typeof(KrptReconLifecycleHandlerBase).IsAssignableFrom(candidate)
            && (string?)candidate.GetField("Id")?.GetValue(null) == triggerId);
        return (KrptReconLifecycleHandlerBase)Activator.CreateInstance(type, registry, sink)!;
    }

    private static KrptEnvelope Envelope(KrptTriggerSpec spec) => new()
    {
        TriggerId = spec.Id,
        KrptId = "krpt-" + spec.Id.ToLowerInvariant(),
        Kind = spec.Kind,
        Domain = spec.Domain,
        Version = "1.0.0",
        CorrelationId = "corr-recon-0001",
        CausationId = "cause-recon-0001",
        IdempotencyKey = "idem-recon-0001",
        ExecutionMode = AcceptedMode(spec.Id),
        Risk = spec.Risk,
        Authorization = spec.Authorization,
        Boundary = spec.Boundary,
        AuditClassification = spec.AuditClassification,
        DataClassification = spec.DataClassification,
        OrganizationId = Tenant,
        SourceSystem = Source,
        EntityId = Subject,
        ExternalSystemReferences = [Subject, "run-ref-12"],
        CreatedAt = DateTimeOffset.UnixEpoch,
    };

    /// <summary>
    /// RECON is split across two models on purpose. This asserts the split rather than leaving it
    /// to be rediscovered: the catalog declares eight triggers, six are handled here, and MATCH and
    /// MISMATCH are absent because they are evaluative and request-scoped in KoreReconcile.Core.
    /// </summary>
    [Fact]
    public void The_six_observational_triggers_are_handled_and_the_two_evaluative_ones_are_not()
    {
        var declared = Registry().InDomain("RECON").Select(spec => spec.Id)
            .OrderBy(id => id, StringComparer.Ordinal).ToArray();
        Assert.Equal(8, declared.Length);

        var implemented = typeof(KrptDispatcher).Assembly.GetTypes()
            .Where(type => !type.IsAbstract
                && typeof(KrptReconLifecycleHandlerBase).IsAssignableFrom(type))
            .Select(type => (string?)type.GetField("Id")?.GetValue(null))
            .Where(id => id is not null).OrderBy(id => id, StringComparer.Ordinal).ToArray();

        Assert.Equal(Observational.OrderBy(id => id, StringComparer.Ordinal).ToArray(), implemented);
        Assert.DoesNotContain("KRPT.RECON.MATCH", implemented);
        Assert.DoesNotContain("KRPT.RECON.MISMATCH", implemented);

        // The two evaluative triggers live in KoreReconcile.Core, so they are absent here by design.
        var elsewhere = declared.Except(implemented!).OrderBy(id => id, StringComparer.Ordinal).ToArray();
        Assert.Equal(2, elsewhere.Length);
        Assert.Equal("KRPT.RECON.MATCH", elsewhere[0]);
        Assert.Equal("KRPT.RECON.MISMATCH", elsewhere[1]);
    }

    [Theory]
    [MemberData(nameof(EveryObservationalTrigger))]
    public async Task A_sourced_observation_is_recorded_and_no_reconciliation_is_claimed(string triggerId)
    {
        var registry = Registry();
        Assert.True(registry.TryGet(triggerId, out var spec));
        var sink = new Sink();

        var result = await Handler(triggerId, registry, sink)
            .HandleAsync(Envelope(spec)).WaitAsync(KrptTestTimeouts.HarnessGuard);

        Assert.True(result.Executed);
        var detail = JsonDocument.Parse(result.Detail!).RootElement;
        Assert.Equal("RECON_EVENT_RECORDED", detail.GetProperty("status").GetString());
        foreach (var claim in new[] { "reconciliationStartedByHandler", "scanPerformedByHandler",
            "exceptionRaisedByHandler", "resolutionProposedByHandler", "approvalGrantedByHandler",
            "reconciliationCompletedByHandler", "humanApprovalVerified",
            "operatorAuthorityVerified" })
        {
            Assert.False(detail.GetProperty(claim).GetBoolean(), claim);
        }

        Assert.EndsWith(".completed", sink.Events.Single().EventType, StringComparison.Ordinal);
    }

    [Theory]
    [MemberData(nameof(EveryObservationalTrigger))]
    public async Task Only_the_one_accepted_read_only_mode_is_allowed(string triggerId)
    {
        var registry = Registry();
        Assert.True(registry.TryGet(triggerId, out var spec));
        var sink = new Sink();

        foreach (var mode in Enum.GetValues<KrptExecutionMode>()
            .Where(mode => mode != AcceptedMode(triggerId)))
        {
            var result = await Handler(triggerId, registry, sink)
                .HandleAsync(Envelope(spec) with { ExecutionMode = mode })
                .WaitAsync(KrptTestTimeouts.HarnessGuard);

            Assert.False(result.Executed, $"{triggerId} accepted {mode}");
            Assert.Equal("UNSUPPORTED_MODE", result.Detail);
        }

        Assert.Empty(sink.Events);
    }

    /// <summary>APPROVE is CRITICAL under HUMAN_APPROVAL - signing off a break is a human act, so
    /// the handler refuses the mode it declares.</summary>
    [Fact]
    public async Task Approve_refuses_its_own_mode_and_is_critical_under_human_approval()
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptReconApproveHandler.Id, out var spec));
        Assert.Equal(KrptExecutionMode.ApprovalRequired, spec.Mode);
        Assert.Equal(KrptAuthorization.HumanApproval, spec.Authorization);
        Assert.Equal(KrptRisk.Critical, spec.Risk);

        var result = await Handler(KrptReconApproveHandler.Id, registry, new Sink())
            .HandleAsync(Envelope(spec) with { ExecutionMode = spec.Mode })
            .WaitAsync(KrptTestTimeouts.HarnessGuard);

        Assert.False(result.Executed);
        Assert.Equal("UNSUPPORTED_MODE", result.Detail);
    }

    /// <summary>RESOLVE proposes under OPERATOR authority; a proposed resolution is not a
    /// resolution, so PROPOSE is refused.</summary>
    [Fact]
    public async Task Resolve_refuses_propose_so_it_cannot_become_the_fix()
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptReconResolveHandler.Id, out var spec));
        Assert.Equal(KrptExecutionMode.Propose, spec.Mode);
        Assert.Equal(KrptAuthorization.Operator, spec.Authorization);

        var result = await Handler(KrptReconResolveHandler.Id, registry, new Sink())
            .HandleAsync(Envelope(spec) with { ExecutionMode = spec.Mode })
            .WaitAsync(KrptTestTimeouts.HarnessGuard);

        Assert.False(result.Executed);
        Assert.Equal("UNSUPPORTED_MODE", result.Detail);
    }

    [Fact]
    public void The_whole_domain_is_financial_over_restricted_data()
    {
        foreach (var spec in Registry().InDomain("RECON"))
        {
            Assert.Equal("FINANCIAL", spec.AuditClassification);
            Assert.Equal("RESTRICTED", spec.DataClassification);
        }
    }

    /// <summary>RESTRICTED, so the shared KrptPii detector is inert and the family guard carries
    /// the pseudonymisation rule.</summary>
    [Fact]
    public void The_shared_pii_detector_is_inert_so_the_family_guard_is_load_bearing()
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptReconStartHandler.Id, out var spec));
        var envelope = Envelope(spec);

        Assert.False(KrptPii.IsPiiClassified(envelope));

        var leak = "{\"run\":\"" + Subject + "\"}";
        KrptPii.AssertNoRawSubject(leak, envelope);
        Assert.Throws<InvalidOperationException>(() =>
            KrptReconLifecycleHandlerBase.AssertNoRawSubject(leak, envelope));
    }

    [Theory]
    [MemberData(nameof(EveryObservationalTrigger))]
    public async Task The_run_reference_is_pseudonymised(string triggerId)
    {
        var registry = Registry();
        Assert.True(registry.TryGet(triggerId, out var spec));
        var sink = new Sink();

        var result = await Handler(triggerId, registry, sink)
            .HandleAsync(Envelope(spec)).WaitAsync(KrptTestTimeouts.HarnessGuard);

        Assert.DoesNotContain(Subject, result.Detail!, StringComparison.Ordinal);
        Assert.Equal(KrptPii.Reference(Subject),
            JsonDocument.Parse(result.Detail!).RootElement.GetProperty("subjectReference").GetString());
        Assert.DoesNotContain(Subject, JsonSerializer.Serialize(sink.Events.Single()),
            StringComparison.Ordinal);
    }

    [Theory]
    [InlineData("", Tenant, Source, "SUBJECT_REFERENCE_MISSING")]
    [InlineData(Subject, "", Source, "TENANT_MISSING")]
    [InlineData(Subject, Tenant, "", "SOURCE_SYSTEM_MISSING")]
    public async Task Unattributable_observations_are_refused(
        string entityId, string tenant, string source, string expected)
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptReconCompleteHandler.Id, out var spec));
        var sink = new Sink();

        var result = await Handler(KrptReconCompleteHandler.Id, registry, sink).HandleAsync(
            Envelope(spec) with { EntityId = entityId, OrganizationId = tenant, SourceSystem = source })
            .WaitAsync(KrptTestTimeouts.HarnessGuard);

        Assert.False(result.Executed);
        Assert.Equal(expected, result.Detail);
        Assert.EndsWith(".refused", sink.Events.Single().EventType, StringComparison.Ordinal);
    }

    [Theory]
    [InlineData("{\"reconciled\":true}")]
    [InlineData("{\"matched\":true}")]
    [InlineData("{\"balanced\":true}")]
    [InlineData("{\"nested\":{\"resolved\":false}}")]
    public void A_payload_asserting_a_reconciliation_outcome_is_refused(string payload)
    {
        var error = Assert.Throws<InvalidOperationException>(() =>
            KrptReconLifecycleHandlerBase.AssertReconcilesNothing(payload, KrptReconCompleteHandler.Id));

        Assert.Contains("asserts an outcome", error.Message, StringComparison.Ordinal);
    }

    [Theory]
    [InlineData("{\"variance\":1250}")]
    [InlineData("{\"unmatchedCount\":3}")]
    [InlineData("{\"somethingHarmless\":7}")]
    public void No_numeric_value_survives_however_the_field_is_named(string payload)
    {
        Assert.Throws<InvalidOperationException>(() =>
            KrptReconLifecycleHandlerBase.AssertReconcilesNothing(payload, KrptReconExceptionHandler.Id));
    }

    [Fact]
    public void An_unnamed_number_is_refused_by_the_numeric_guard_itself()
    {
        var error = Assert.Throws<InvalidOperationException>(() =>
            KrptReconLifecycleHandlerBase.AssertReconcilesNothing(
                "{\"somethingHarmless\":7}", KrptReconExceptionHandler.Id));

        Assert.Contains("a figure is a variance or a break amount", error.Message,
            StringComparison.Ordinal);
    }

    /// <summary>The emitted detail must survive the family's own guards - a "we did not do this"
    /// flag that collided with a blocklist would make every dispatch throw.</summary>
    [Fact]
    public async Task The_emitted_detail_passes_the_guards_it_is_published_through()
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptReconScanHandler.Id, out var spec));

        var result = await Handler(KrptReconScanHandler.Id, registry, new Sink())
            .HandleAsync(Envelope(spec)).WaitAsync(KrptTestTimeouts.HarnessGuard);

        KrptReconLifecycleHandlerBase.AssertReconcilesNothing(result.Detail, KrptReconScanHandler.Id);
        KrptReconLifecycleHandlerBase.AssertNoRawSubject(result.Detail, Envelope(spec));
    }

    [Fact]
    public async Task An_unconfirmed_audit_delivery_fails_the_dispatch()
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptReconExceptionHandler.Id, out var spec));
        var sink = new Sink { OnPublish = (_, _) => throw new InvalidOperationException("bus down") };

        await Assert.ThrowsAsync<InvalidOperationException>(() =>
            Handler(KrptReconExceptionHandler.Id, registry, sink)
                .HandleAsync(Envelope(spec)).WaitAsync(KrptTestTimeouts.HarnessGuard));
    }

    [Fact]
    public async Task An_envelope_whose_metadata_contradicts_the_catalog_is_refused()
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptReconStartHandler.Id, out var spec));
        var sink = new Sink();

        var result = await Handler(KrptReconStartHandler.Id, registry, sink).HandleAsync(
            Envelope(spec) with { Risk = KrptRisk.Low }).WaitAsync(KrptTestTimeouts.HarnessGuard);

        Assert.False(result.Executed);
        Assert.Equal("INVALID_METADATA", result.Detail);
        Assert.Empty(sink.Events);
    }

    /// <summary>START and COMPLETE bracket a run and share kind, risk and authorization; an
    /// envelope for one must never be handled by the other.</summary>
    [Fact]
    public async Task An_envelope_addressed_to_another_step_is_refused()
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptReconStartHandler.Id, out var spec));
        var sink = new Sink();

        var result = await Handler(KrptReconStartHandler.Id, registry, sink).HandleAsync(
            Envelope(spec) with { TriggerId = KrptReconCompleteHandler.Id })
            .WaitAsync(KrptTestTimeouts.HarnessGuard);

        Assert.False(result.Executed);
        Assert.Equal("TRIGGER_MISMATCH", result.Detail);
        Assert.Empty(sink.Events);
    }
}
