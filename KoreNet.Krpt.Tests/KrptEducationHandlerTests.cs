using System.Text.Json;
using KoreNet.Common.Krpt;
using Xunit;

namespace KoreNet.Krpt.Tests;

public sealed class KrptEducationHandlerTests
{
    private const string Tenant = "282c9942-82b1-41ce-a2a2-a927b0e27670";
    private const string Source = "education-registry-fixture";
    private const string Subject = "student-reference-fixture";

    private sealed class Sink : IKrptEducationAuditSink
    {
        public List<KrptEducationAudit> Events { get; } = [];
        public Task PublishAsync(KrptEducationAudit audit, CancellationToken ct)
        {
            Events.Add(audit);
            return Task.CompletedTask;
        }
    }

    private static KrptTriggerRegistry Registry() => KrptConformanceTests.LoadRegistry();

    public static TheoryData<string> EveryEducationTrigger()
    {
        var data = new TheoryData<string>();
        foreach (var spec in Registry().InDomain("EDUCATION")) data.Add(spec.Id);
        return data;
    }

    private static KrptEducationHandlerBase Handler(
        string triggerId, KrptTriggerRegistry registry, Sink sink)
    {
        var type = KrptEducationRegistration.EducationHandlerTypes().Single(candidate =>
            (string?)candidate.GetField("Id")?.GetValue(null) == triggerId);
        return (KrptEducationHandlerBase)Activator.CreateInstance(type, registry, sink)!;
    }

    private static KrptEnvelope Envelope(KrptTriggerSpec spec) => new()
    {
        TriggerId = spec.Id,
        KrptId = "krpt-" + spec.Id.ToLowerInvariant(),
        Kind = spec.Kind,
        Domain = spec.Domain,
        Version = "1.0.0",
        CorrelationId = "corr-education-fixture",
        CausationId = "cause-education-fixture",
        IdempotencyKey = string.Concat("idem-", "education-", "fixture"),
        ExecutionMode = KrptExecutionMode.Validate,
        Risk = spec.Risk,
        Authorization = spec.Authorization,
        Boundary = spec.Boundary,
        AuditClassification = spec.AuditClassification,
        DataClassification = spec.DataClassification,
        OrganizationId = Tenant,
        SourceSystem = Source,
        EntityId = Subject,
        ExternalSystemReferences = ["record-reference-fixture"],
        CreatedAt = DateTimeOffset.UnixEpoch,
    };

    [Fact]
    public void Every_education_trigger_has_a_concrete_handler()
    {
        var declared = Registry().InDomain("EDUCATION").Select(spec => spec.Id)
            .OrderBy(id => id, StringComparer.Ordinal).ToArray();
        var implemented = KrptEducationRegistration.EducationHandlerTypes()
            .Select(type => (string?)type.GetField("Id")?.GetValue(null))
            .Where(id => id is not null).OrderBy(id => id, StringComparer.Ordinal).ToArray();
        Assert.Equal(6, declared.Length);
        Assert.Equal(declared, implemented);
    }

    [Theory]
    [MemberData(nameof(EveryEducationTrigger))]
    public async Task Validation_records_no_education_or_payment_outcome(string triggerId)
    {
        var registry = Registry();
        Assert.True(registry.TryGet(triggerId, out var spec));
        var sink = new Sink();
        var result = await Handler(triggerId, registry, sink)
            .HandleAsync(Envelope(spec)).WaitAsync(KrptTestTimeouts.HarnessGuard);
        Assert.True(result.Executed);
        var detail = JsonDocument.Parse(result.Detail!).RootElement;
        foreach (var claim in new[] { "identityVerifiedByHandler", "enrolmentRecordedByHandler",
            "credentialIssuedByHandler", "verificationPerformedByHandler",
            "grantApprovedByHandler", "paymentExecutedByHandler", "makerCheckerVerified" })
            Assert.False(detail.GetProperty(claim).GetBoolean(), claim);
        Assert.DoesNotContain(Subject, result.Detail!, StringComparison.Ordinal);
        Assert.EndsWith(".completed", sink.Events.Single().EventType, StringComparison.Ordinal);
    }

    [Fact]
    public void Credential_and_money_steps_preserve_catalog_authority()
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptEducationCredentialHandler.Id, out var credential));
        Assert.True(registry.TryGet(KrptEducationGrantHandler.Id, out var grant));
        Assert.True(registry.TryGet(KrptEducationPaymentHandler.Id, out var payment));
        Assert.Equal(KrptAuthorization.MakerChecker, credential.Authorization);
        Assert.Equal(KrptAuthorization.MakerChecker, grant.Authorization);
        Assert.Equal(KrptAuthorization.MakerChecker, payment.Authorization);
        Assert.Equal(KrptExecutionMode.ApprovalRequired, grant.Mode);
        Assert.Equal(KrptExecutionMode.ControlledExecution, payment.Mode);
        Assert.Equal(KrptRisk.Critical, payment.Risk);
    }

    [Theory]
    [InlineData(KrptEducationGrantHandler.Id)]
    [InlineData(KrptEducationPaymentHandler.Id)]
    public async Task Mutating_modes_are_refused(string triggerId)
    {
        var registry = Registry();
        Assert.True(registry.TryGet(triggerId, out var spec));
        var result = await Handler(triggerId, registry, new Sink())
            .HandleAsync(Envelope(spec) with { ExecutionMode = spec.Mode })
            .WaitAsync(KrptTestTimeouts.HarnessGuard);
        Assert.False(result.Executed);
        Assert.Equal("UNSUPPORTED_MODE", result.Detail);
    }

    [Theory]
    [InlineData("{\"awarded\":true}")]
    [InlineData("{\"transcript\":\"fixture\"}")]
    [InlineData("{\"paymentAmount\":1}")]
    [InlineData("{\"harmless\":7}")]
    public void Academic_outcomes_content_and_numbers_are_rejected(string payload) =>
        Assert.Throws<InvalidOperationException>(() =>
            KrptEducationHandlerBase.AssertAwardsNothing(payload, KrptEducationCredentialHandler.Id));
}