using System.Text.Json;
using KoreNet.Common.Krpt;
using Xunit;

namespace KoreNet.Krpt.Tests;

public sealed class KrptSaHandlerTests
{
    private const string Tenant = "3f2a17c9-5d84-4b21-a0e6-91c7d3f8b4a2";
    private const string Source = "korenet-sentinel-sa-host-0";
    private const string Subject = "c81f4e37-6a90-4d52-b3e8-27f5a09c6d13";

    private sealed class Sink : IKrptSaAuditSink
    {
        public List<KrptSaAudit> Events { get; } = [];
        public Func<KrptSaAudit, CancellationToken, Task>? OnPublish { get; init; }

        public Task PublishAsync(KrptSaAudit audit, CancellationToken ct)
        {
            Events.Add(audit);
            return OnPublish?.Invoke(audit, ct) ?? Task.CompletedTask;
        }
    }

    private static KrptTriggerRegistry Registry() => KrptConformanceTests.LoadRegistry();

    public static TheoryData<string> EverySaTrigger()
    {
        var data = new TheoryData<string>();
        foreach (var spec in Registry().InDomain("SA"))
        {
            data.Add(spec.Id);
        }

        return data;
    }

    private static KrptSaHandlerBase Handler(string triggerId, KrptTriggerRegistry registry, Sink sink)
    {
        var type = typeof(KrptDispatcher).Assembly.GetTypes().Single(candidate =>
            !candidate.IsAbstract && typeof(KrptSaHandlerBase).IsAssignableFrom(candidate) &&
            (string?)candidate.GetField("Id")?.GetValue(null) == triggerId);
        return (KrptSaHandlerBase)Activator.CreateInstance(type, registry, sink)!;
    }

    private static KrptEnvelope Envelope(KrptTriggerSpec spec) => new()
    {
        TriggerId = spec.Id,
        KrptId = "krpt-" + spec.Id.ToLowerInvariant(),
        Kind = spec.Kind,
        Domain = spec.Domain,
        Version = "1.0.0",
        CorrelationId = "corr-sa-0001",
        CausationId = "cause-sa-0001",
        IdempotencyKey = "idem-sa-0001",
        ExecutionMode = KrptExecutionMode.Validate,
        Risk = spec.Risk,
        Authorization = spec.Authorization,
        Boundary = spec.Boundary,
        AuditClassification = spec.AuditClassification,
        DataClassification = spec.DataClassification,
        OrganizationId = Tenant,
        SourceSystem = Source,
        EntityId = Subject,
        CreatedAt = DateTimeOffset.UnixEpoch,
    };

    [Fact]
    public void Every_catalog_sa_trigger_has_a_concrete_handler()
    {
        var registry = Registry();
        var declared = registry.InDomain("SA").Select(spec => spec.Id).OrderBy(id => id, StringComparer.Ordinal);
        var implemented = KrptSaRegistration.SaHandlerTypes()
            .Select(type => (string)type.GetField("Id")!.GetValue(null)!)
            .OrderBy(id => id, StringComparer.Ordinal);

        Assert.Equal(declared, implemented);
    }

    /// <summary>
    /// The catalog and <c>SaRunbookDefinitions</c> are maintained separately, so a runbook could be
    /// renamed on one side only. KoreNet.Common cannot reference the SA module, so the agreement is
    /// asserted here instead of at runtime.
    /// </summary>
    [Fact]
    public void Every_sa_trigger_names_a_runbook_that_the_sa_module_defines()
    {
        var definitions = File.ReadAllText(LocateSaRunbookDefinitions());

        foreach (var spec in Registry().InDomain("SA"))
        {
            Assert.False(string.IsNullOrEmpty(spec.RunbookId));
            Assert.Contains($"Id = \"{spec.RunbookId}\"", definitions, StringComparison.Ordinal);
            Assert.Contains($"TriggerId = \"{spec.Id}\"", definitions, StringComparison.Ordinal);
        }
    }

    private static string LocateSaRunbookDefinitions()
    {
        const string Relative =
            "src/modules/KoreNet.Sentinel.SA/KoreNet.Sentinel.SA.Core/Runbooks/SaRunbookDefinitions.cs";
        for (var dir = AppContext.BaseDirectory; dir is not null; dir = Path.GetDirectoryName(dir))
        {
            var candidate = Path.Combine(dir, Relative.Replace('/', Path.DirectorySeparatorChar));
            if (File.Exists(candidate))
            {
                return candidate;
            }
        }

        throw new FileNotFoundException($"Could not locate {Relative}.");
    }

    [Theory]
    [MemberData(nameof(EverySaTrigger))]
    public async Task Records_the_request_without_claiming_the_runbook_ran(string triggerId)
    {
        var registry = Registry();
        var sink = new Sink();
        var spec = registry.Get(triggerId);

        var result = await Handler(triggerId, registry, sink).HandleAsync(Envelope(spec));

        Assert.True(result.Executed);
        Assert.Equal(KrptRefusalReason.None, result.Refusal);
        var detail = JsonDocument.Parse(result.Detail!).RootElement;
        Assert.Equal("SA_RUNBOOK_REQUEST_RECORDED", detail.GetProperty("status").GetString());
        // The runbook that was ASKED FOR, never one that was started.
        Assert.Equal(spec.RunbookId, detail.GetProperty("requestedRunbookId").GetString());
        foreach (var negative in new[]
        {
            "runbookExecutedByHandler", "remediatedByHandler", "sweepPerformedByHandler",
            "caseOpenedByHandler", "approvalGrantedByHandler", "approvalPolicyEvaluatedByHandler",
            "rbacVerifiedByHandler", "bankNotifiedByHandler", "bankResponseObservedByHandler",
            "complianceHoldClassifiedByHandler", "financialStateChanged", "externalAuthorityVerified",
        })
        {
            Assert.False(detail.GetProperty(negative).GetBoolean());
        }

        var audit = Assert.Single(sink.Events);
        Assert.EndsWith(".completed", audit.EventType, StringComparison.Ordinal);
        Assert.Equal(spec.RunbookId, audit.RunbookId);
        Assert.DoesNotContain(Subject, JsonSerializer.Serialize(audit), StringComparison.Ordinal);
    }

    /// <summary>
    /// No KRPT handler actuates, so the trigger's own declared mode is refused too. Honouring
    /// OBSERVE or CONTROLLED_EXECUTION would let a caller believe a sweep had run.
    /// </summary>
    [Theory]
    [MemberData(nameof(EverySaTrigger))]
    public async Task Refuses_every_mode_except_validate(string triggerId)
    {
        var registry = Registry();
        var sink = new Sink();
        var spec = registry.Get(triggerId);

        foreach (var mode in Enum.GetValues<KrptExecutionMode>().Where(m => m != KrptExecutionMode.Validate))
        {
            var result = await Handler(triggerId, registry, sink)
                .HandleAsync(Envelope(spec) with { ExecutionMode = mode });

            Assert.False(result.Executed);
            Assert.Equal("UNSUPPORTED_MODE", result.Detail);
        }

        Assert.Empty(sink.Events);
    }

    [Theory]
    [MemberData(nameof(EverySaTrigger))]
    public async Task Refuses_an_unattributable_request(string triggerId)
    {
        var registry = Registry();
        var spec = registry.Get(triggerId);

        foreach (var (mutate, expected) in new (Func<KrptEnvelope, KrptEnvelope>, string)[]
        {
            (envelope => envelope with { EntityId = string.Empty }, "SA_SUBJECT_MISSING"),
            (envelope => envelope with { OrganizationId = string.Empty }, "TENANT_MISSING"),
            (envelope => envelope with { SourceSystem = string.Empty }, "SOURCE_SYSTEM_MISSING"),
        })
        {
            var sink = new Sink();
            var result = await Handler(triggerId, registry, sink).HandleAsync(mutate(Envelope(spec)));

            Assert.False(result.Executed);
            Assert.Equal(expected, result.Detail);
            // A refusal is still recorded: an unattributable remediation request is the governance
            // event worth keeping.
            Assert.EndsWith(".refused", Assert.Single(sink.Events).EventType, StringComparison.Ordinal);
        }
    }

    [Theory]
    [MemberData(nameof(EverySaTrigger))]
    public async Task Refuses_a_mismatched_envelope(string triggerId)
    {
        var registry = Registry();
        var sink = new Sink();
        var spec = registry.Get(triggerId);

        var wrongTrigger = await Handler(triggerId, registry, sink)
            .HandleAsync(Envelope(spec) with { TriggerId = "KRPT.SYSTEM.HEALTH_CHECK" });
        Assert.Equal("TRIGGER_MISMATCH", wrongTrigger.Detail);

        var wrongRisk = await Handler(triggerId, registry, sink)
            .HandleAsync(Envelope(spec) with { Risk = spec.Risk == KrptRisk.High ? KrptRisk.Low : KrptRisk.High });
        Assert.Equal("INVALID_METADATA", wrongRisk.Detail);

        Assert.Empty(sink.Events);
    }

    [Theory]
    [InlineData("{\"remediated\":true}")]
    [InlineData("{\"approvalGranted\":true}")]
    [InlineData("{\"rbacSatisfied\":true}")]
    [InlineData("{\"bankAcknowledged\":true}")]
    [InlineData("{\"holdClassified\":\"SANCTIONS\"}")]
    [InlineData("{\"nested\":{\"escalated\":true}}")]
    [InlineData("{\"items\":[{\"swept\":true}]}")]
    [InlineData("{\"amount\":1000}")]
    [InlineData("{\"transactionCount\":42}")]
    public void Refuses_a_payload_that_asserts_an_outcome_or_a_figure(string payload)
    {
        Assert.Throws<InvalidOperationException>(() =>
            KrptSaEvidence.AssertMakesNoRemediationClaim(payload, "KRPT.SA.CASE.OPEN"));
    }

    /// <summary>
    /// The guard must match property NAMES, not substrings: the record's own
    /// <c>"domain":"SA"</c> and its <c>SA_RUNBOOK_REQUEST_RECORDED</c> status both contain banned
    /// words, and a substring test would reject correct payloads while proving nothing.
    /// </summary>
    [Fact]
    public void Accepts_the_handlers_own_negative_attestations()
    {
        const string payload = """
            {"status":"SA_RUNBOOK_REQUEST_RECORDED","domain":"SA","requestedRunbookId":"RB-SA-001",
             "remediatedByHandler":false,"approvalGrantedByHandler":false,"rbacVerifiedByHandler":false}
            """;

        KrptSaEvidence.AssertMakesNoRemediationClaim(payload, "KRPT.SA.CASE.OPEN");
    }
}
