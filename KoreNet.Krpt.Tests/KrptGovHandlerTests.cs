using System.Text.Json;
using KoreNet.Common.Krpt;
using Xunit;

namespace KoreNet.Krpt.Tests;

public sealed class KrptGovHandlerTests
{
    private const string Tenant = "c4f70b29-6ad1-4e83-90bc-5127ea3d8f64";
    private const string Source = "korenet-governance-core-0";
    private const string SubjectRef = "gov-delegate-za-b83f1c092e";

    private sealed class Sink : IKrptGovAuditSink
    {
        public List<KrptGovAudit> Events { get; } = [];
        public Func<KrptGovAudit, CancellationToken, Task>? OnPublish { get; init; }

        public Task PublishAsync(KrptGovAudit audit, CancellationToken ct)
        {
            Events.Add(audit);
            return OnPublish?.Invoke(audit, ct) ?? Task.CompletedTask;
        }
    }

    private static KrptTriggerRegistry Registry() => KrptConformanceTests.LoadRegistry();

    public static TheoryData<string> EveryGovTrigger()
    {
        var data = new TheoryData<string>();
        foreach (var spec in Registry().InDomain("GOV"))
        {
            data.Add(spec.Id);
        }

        return data;
    }

    private static KrptGovHandlerBase Handler(string triggerId, KrptTriggerRegistry registry, Sink sink)
    {
        var type = typeof(KrptDispatcher).Assembly.GetTypes().Single(candidate =>
            !candidate.IsAbstract && typeof(KrptGovHandlerBase).IsAssignableFrom(candidate) &&
            (string?)candidate.GetField("Id")?.GetValue(null) == triggerId);
        return (KrptGovHandlerBase)Activator.CreateInstance(type, registry, sink)!;
    }

    private static KrptEnvelope Envelope(KrptTriggerSpec spec) => new()
    {
        TriggerId = spec.Id,
        KrptId = "krpt-" + spec.Id.ToLowerInvariant(),
        Kind = spec.Kind,
        Domain = spec.Domain,
        Version = "1.0.0",
        CorrelationId = "corr-gov-0001",
        CausationId = "cause-gov-0001",
        IdempotencyKey = "idem-gov-0001",
        ExecutionMode = KrptExecutionMode.Validate,
        Risk = spec.Risk,
        Authorization = spec.Authorization,
        Boundary = spec.Boundary,
        AuditClassification = spec.AuditClassification,
        DataClassification = spec.DataClassification,
        OrganizationId = Tenant,
        SourceSystem = Source,
        EntityId = SubjectRef,
        ExternalSystemReferences = [SubjectRef, "gov-cycle-3"],
        CreatedAt = DateTimeOffset.UnixEpoch,
    };

    [Fact]
    public void Every_catalog_gov_trigger_has_a_concrete_handler()
    {
        var declared = Registry().InDomain("GOV").Select(s => s.Id)
            .OrderBy(id => id, StringComparer.Ordinal).ToArray();
        var implemented = typeof(KrptDispatcher).Assembly.GetTypes()
            .Where(t => !t.IsAbstract && typeof(KrptGovHandlerBase).IsAssignableFrom(t))
            .Select(t => (string?)t.GetField("Id")?.GetValue(null))
            .Where(id => id is not null).OrderBy(id => id, StringComparer.Ordinal).ToArray();

        Assert.NotEmpty(declared);
        Assert.Equal(declared, implemented);
    }

    [Theory]
    [MemberData(nameof(EveryGovTrigger))]
    public async Task A_sourced_governance_event_is_recorded_and_no_authority_moves(string triggerId)
    {
        var registry = Registry();
        Assert.True(registry.TryGet(triggerId, out var spec));
        var sink = new Sink();

        var result = await Handler(triggerId, registry, sink).HandleAsync(Envelope(spec));

        Assert.True(result.Executed);
        var detail = JsonDocument.Parse(result.Detail!).RootElement;
        Assert.Equal("GOVERNANCE_EVENT_RECORDED", detail.GetProperty("status").GetString());
        foreach (var claim in new[] { "proposalRaisedByHandler", "voteCastByHandler",
            "decisionReachedByHandler", "authorityDelegatedByHandler", "authorityRevokedByHandler",
            "emergencyActionTakenByHandler", "quorumEvaluatedByHandler", "authorityEscalated",
            "externalAuthorityVerified" })
        {
            Assert.False(detail.GetProperty(claim).GetBoolean(), claim);
        }

        Assert.EndsWith(".completed", sink.Events.Single().EventType, StringComparison.Ordinal);
    }

    [Theory]
    [MemberData(nameof(EveryGovTrigger))]
    public async Task Every_mode_other_than_validate_is_refused(string triggerId)
    {
        var registry = Registry();
        Assert.True(registry.TryGet(triggerId, out var spec));
        var sink = new Sink();

        foreach (var mode in Enum.GetValues<KrptExecutionMode>()
            .Where(m => m != KrptExecutionMode.Validate))
        {
            var result = await Handler(triggerId, registry, sink)
                .HandleAsync(Envelope(spec) with { ExecutionMode = mode });

            Assert.False(result.Executed, $"{triggerId} accepted {mode}");
            Assert.Equal("UNSUPPORTED_MODE", result.Detail);
        }

        Assert.Empty(sink.Events);
    }

    /// <summary>
    /// No GOV trigger declares VALIDATE, so every one of the eight refuses the mode the catalog
    /// gives it. Driven off the catalog rather than a hard-coded list.
    /// </summary>
    [Theory]
    [MemberData(nameof(EveryGovTrigger))]
    public async Task Every_trigger_refuses_its_own_declared_mode(string triggerId)
    {
        var registry = Registry();
        Assert.True(registry.TryGet(triggerId, out var spec));
        Assert.NotEqual(KrptExecutionMode.Validate, spec.Mode);
        var sink = new Sink();

        var result = await Handler(triggerId, registry, sink)
            .HandleAsync(Envelope(spec) with { ExecutionMode = spec.Mode });

        Assert.False(result.Executed, $"{triggerId} performed its declared {spec.Mode}");
        Assert.Equal("UNSUPPORTED_MODE", result.Detail);
        Assert.Empty(sink.Events);
    }

    /// <summary>
    /// EMERGENCY_ACTION declares EMERGENCY_STOP. A handler that accepted its declared mode would
    /// be claiming to have halted the platform, so this is pinned separately.
    /// </summary>
    [Fact]
    public async Task The_emergency_action_trigger_does_not_stop_anything()
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptGovEmergencyActionHandler.Id, out var spec));
        Assert.Equal(KrptExecutionMode.EmergencyStop, spec.Mode);
        Assert.Equal(KrptRisk.Critical, spec.Risk);
        Assert.Equal(KrptAuthorization.HumanApproval, spec.Authorization);
        var sink = new Sink();

        var result = await Handler(KrptGovEmergencyActionHandler.Id, registry, sink)
            .HandleAsync(Envelope(spec) with { ExecutionMode = KrptExecutionMode.EmergencyStop });

        Assert.False(result.Executed);
        Assert.Equal("UNSUPPORTED_MODE", result.Detail);
    }

    /// <summary>DELEGATE and REVOKE move authority, which is why the catalog rates them CRITICAL.</summary>
    [Fact]
    public void Delegate_and_revoke_are_critical_and_gated()
    {
        var registry = Registry();
        foreach (var id in new[] { KrptGovDelegateHandler.Id, KrptGovRevokeHandler.Id })
        {
            Assert.True(registry.TryGet(id, out var spec));
            Assert.Equal(KrptRisk.Critical, spec.Risk);
        }
    }

    [Theory]
    [InlineData("", Tenant, "SUBJECT_REFERENCE_MISSING")]
    [InlineData(SubjectRef, "", "TENANT_MISSING")]
    public async Task Unattributable_governance_claims_are_refused(string entityId, string tenant, string expected)
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptGovDelegateHandler.Id, out var spec));
        var sink = new Sink();

        var result = await Handler(KrptGovDelegateHandler.Id, registry, sink)
            .HandleAsync(Envelope(spec) with { EntityId = entityId, OrganizationId = tenant });

        Assert.False(result.Executed);
        Assert.Equal(expected, result.Detail);
        Assert.EndsWith(".refused", sink.Events.Single().EventType, StringComparison.Ordinal);
    }

    [Fact]
    public async Task A_governance_claim_with_no_source_system_is_refused()
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptGovVoteHandler.Id, out var spec));
        var sink = new Sink();

        var result = await Handler(KrptGovVoteHandler.Id, registry, sink)
            .HandleAsync(Envelope(spec) with { SourceSystem = string.Empty });

        Assert.False(result.Executed);
        Assert.Equal("SOURCE_SYSTEM_MISSING", result.Detail);
    }

    [Theory]
    [MemberData(nameof(EveryGovTrigger))]
    public async Task The_raw_subject_identifier_never_reaches_an_audit_or_a_result(string triggerId)
    {
        var registry = Registry();
        Assert.True(registry.TryGet(triggerId, out var spec));
        var sink = new Sink();

        var result = await Handler(triggerId, registry, sink).HandleAsync(Envelope(spec));

        Assert.DoesNotContain(SubjectRef, result.Detail!, StringComparison.Ordinal);
        Assert.DoesNotContain(SubjectRef, JsonSerializer.Serialize(sink.Events.Single()), StringComparison.Ordinal);
        Assert.Contains(KrptPii.Reference(SubjectRef), result.Detail!, StringComparison.Ordinal);
    }

    /// <summary>
    /// The catalog attaches "No automatic authority escalation. Rule 0.16." to DELEGATE. An
    /// immutable record asserting a grant could later be read as the grant itself.
    /// </summary>
    [Theory]
    [InlineData("{\"authorityGranted\":\"reported\"}", "authorityGranted")]
    [InlineData("{\"delegatedAuthority\":\"reported\"}", "delegatedAuthority")]
    [InlineData("{\"grantedRole\":\"reported\"}", "grantedRole")]
    [InlineData("{\"quorumReached\":\"reported\"}", "quorumReached")]
    public void A_payload_asserting_an_authority_claim_is_refused(string payload, string field)
    {
        var error = Assert.Throws<InvalidOperationException>(() =>
            KrptGovHandlerBase.AssertReportsNoMeasuredFigure(payload, KrptGovDelegateHandler.Id));

        Assert.Contains(field, error.Message, StringComparison.Ordinal);
        Assert.Contains("Rule 0.16", error.Message, StringComparison.Ordinal);
    }

    [Theory]
    [InlineData("{\"voteCount\":\"reported\"}", "voteCount")]
    [InlineData("{\"tally\":\"reported\"}", "tally")]
    [InlineData("{\"votingPower\":\"reported\"}", "votingPower")]
    public void A_payload_naming_an_uncounted_tally_is_refused(string payload, string field)
    {
        var error = Assert.Throws<InvalidOperationException>(() =>
            KrptGovHandlerBase.AssertReportsNoMeasuredFigure(payload, KrptGovVoteHandler.Id));

        Assert.Contains(field, error.Message, StringComparison.Ordinal);
    }

    /// <summary>A vote count is just a number, which is the other reason numbers are refused.</summary>
    [Theory]
    [InlineData("{\"value\":7}")]
    [InlineData("{\"nested\":{\"value\":0.66}}")]
    [InlineData("[{\"value\":100}]")]
    public void A_payload_carrying_any_number_is_refused(string payload)
    {
        Assert.Throws<InvalidOperationException>(() =>
            KrptGovHandlerBase.AssertReportsNoMeasuredFigure(payload, KrptGovApproveHandler.Id));
    }

    [Fact]
    public void A_payload_echoing_the_raw_subject_identifier_is_refused()
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptGovProposalHandler.Id, out var spec));

        var error = Assert.Throws<InvalidOperationException>(() =>
            KrptGovHandlerBase.AssertNoRawSubject($"{{\"voter\":\"{SubjectRef}\"}}", Envelope(spec)));

        Assert.Contains("EntityId", error.Message, StringComparison.Ordinal);
    }

    [Fact]
    public async Task An_envelope_naming_a_different_trigger_is_refused_before_any_audit()
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptGovRejectHandler.Id, out var spec));
        var sink = new Sink();

        var result = await Handler(KrptGovRejectHandler.Id, registry, sink)
            .HandleAsync(Envelope(spec) with { TriggerId = KrptGovApproveHandler.Id });

        Assert.False(result.Executed);
        Assert.Equal("TRIGGER_MISMATCH", result.Detail);
        Assert.Empty(sink.Events);
    }

    [Fact]
    public async Task A_sink_that_never_completes_is_bounded_rather_than_hanging()
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptGovAuditHandler.Id, out var spec));
        var sink = new Sink { OnPublish = (_, ct) => Task.Delay(Timeout.Infinite, ct) };

        var handling = Handler(KrptGovAuditHandler.Id, registry, sink).HandleAsync(Envelope(spec));

        await Assert.ThrowsAnyAsync<Exception>(() => handling.WaitAsync(KrptTestTimeouts.HarnessGuard));
    }
}
