using System.Text.Json;
using KoreNet.Common.Krpt;
using Xunit;

namespace KoreNet.Krpt.Tests;

public sealed class KrptAfraHandlerTests
{
    private const string Tenant = "8c2e5f41-79ab-4d36-b0e7-1fa4c8d29e05";
    private const string Source = "korenet-asset-registry-0";
    private const string SubjectRef = "afra-holding-za-d47b1e903c";

    private sealed class Sink : IKrptAfraAuditSink
    {
        public List<KrptAfraAudit> Events { get; } = [];
        public Func<KrptAfraAudit, CancellationToken, Task>? OnPublish { get; init; }

        public Task PublishAsync(KrptAfraAudit audit, CancellationToken ct)
        {
            Events.Add(audit);
            return OnPublish?.Invoke(audit, ct) ?? Task.CompletedTask;
        }
    }

    private static KrptTriggerRegistry Registry() => KrptConformanceTests.LoadRegistry();

    public static TheoryData<string> EveryAfraTrigger()
    {
        var data = new TheoryData<string>();
        foreach (var spec in Registry().InDomain("AFRA"))
        {
            data.Add(spec.Id);
        }

        return data;
    }

    private static KrptAfraHandlerBase Handler(string triggerId, KrptTriggerRegistry registry, Sink sink)
    {
        var type = typeof(KrptDispatcher).Assembly.GetTypes().Single(candidate =>
            !candidate.IsAbstract && typeof(KrptAfraHandlerBase).IsAssignableFrom(candidate) &&
            (string?)candidate.GetField("Id")?.GetValue(null) == triggerId);
        return (KrptAfraHandlerBase)Activator.CreateInstance(type, registry, sink)!;
    }

    private static KrptEnvelope Envelope(KrptTriggerSpec spec) => new()
    {
        TriggerId = spec.Id,
        KrptId = "krpt-" + spec.Id.ToLowerInvariant(),
        Kind = spec.Kind,
        Domain = spec.Domain,
        Version = "1.0.0",
        CorrelationId = "corr-afra-0001",
        CausationId = "cause-afra-0001",
        IdempotencyKey = "idem-afra-0001",
        ExecutionMode = KrptExecutionMode.Validate,
        Risk = spec.Risk,
        Authorization = spec.Authorization,
        Boundary = spec.Boundary,
        AuditClassification = spec.AuditClassification,
        DataClassification = spec.DataClassification,
        OrganizationId = Tenant,
        SourceSystem = Source,
        EntityId = SubjectRef,
        ExternalSystemReferences = [SubjectRef, "afra-lot-6"],
        CreatedAt = DateTimeOffset.UnixEpoch,
    };

    [Fact]
    public void Every_catalog_afra_trigger_has_a_concrete_handler()
    {
        var declared = Registry().InDomain("AFRA").Select(s => s.Id)
            .OrderBy(id => id, StringComparer.Ordinal).ToArray();
        var implemented = typeof(KrptDispatcher).Assembly.GetTypes()
            .Where(t => !t.IsAbstract && typeof(KrptAfraHandlerBase).IsAssignableFrom(t))
            .Select(t => (string?)t.GetField("Id")?.GetValue(null))
            .Where(id => id is not null).OrderBy(id => id, StringComparer.Ordinal).ToArray();

        Assert.NotEmpty(declared);
        Assert.Equal(declared, implemented);
    }

    [Theory]
    [MemberData(nameof(EveryAfraTrigger))]
    public async Task A_sourced_asset_event_is_recorded_and_nothing_is_registered(string triggerId)
    {
        var registry = Registry();
        Assert.True(registry.TryGet(triggerId, out var spec));
        var sink = new Sink();

        var result = await Handler(triggerId, registry, sink).HandleAsync(Envelope(spec));

        Assert.True(result.Executed);
        var detail = JsonDocument.Parse(result.Detail!).RootElement;
        Assert.Equal("ASSET_EVENT_RECORDED", detail.GetProperty("status").GetString());
        foreach (var claim in new[] { "assetRegisteredByHandler", "assetValuedByHandler",
            "reserveConfirmedByHandler", "certificateIssuedByHandler", "titleVerifiedByHandler",
            "transferPerformedByHandler", "reconciliationPerformedByHandler",
            "legalAuthorityVerified", "externalAuthorityVerified" })
        {
            Assert.False(detail.GetProperty(claim).GetBoolean(), claim);
        }

        Assert.EndsWith(".completed", sink.Events.Single().EventType, StringComparison.Ordinal);
    }

    [Theory]
    [MemberData(nameof(EveryAfraTrigger))]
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
    /// ASSET.VERIFY is the one trigger already declared VALIDATE. The other seven refuse theirs,
    /// including TRANSFER, which is CONTROLLED_EXECUTION - nothing here moves title.
    /// </summary>
    [Theory]
    [MemberData(nameof(EveryAfraTrigger))]
    public async Task A_trigger_declaring_a_mode_other_than_validate_refuses_its_own_mode(string triggerId)
    {
        var registry = Registry();
        Assert.True(registry.TryGet(triggerId, out var spec));
        if (spec.Mode == KrptExecutionMode.Validate)
        {
            return;
        }

        var sink = new Sink();

        var result = await Handler(triggerId, registry, sink)
            .HandleAsync(Envelope(spec) with { ExecutionMode = spec.Mode });

        Assert.False(result.Executed, $"{triggerId} performed its declared {spec.Mode}");
        Assert.Equal("UNSUPPORTED_MODE", result.Detail);
        Assert.Empty(sink.Events);
    }

    /// <summary>Guards the test above: ASSET.VERIFY must remain the sole VALIDATE trigger.</summary>
    [Fact]
    public void Asset_verify_is_the_only_afra_trigger_declared_validate()
    {
        var byMode = Registry().InDomain("AFRA").ToLookup(s => s.Mode == KrptExecutionMode.Validate);

        Assert.Equal(KrptAfraAssetVerifyHandler.Id, Assert.Single(byMode[true]).Id);
        Assert.Equal(7, byMode[false].Count());
    }

    /// <summary>The triggers that would move property or state a figure, pinned explicitly.</summary>
    [Fact]
    public void Transfer_and_value_are_critical_and_gated()
    {
        var registry = Registry();

        Assert.True(registry.TryGet(KrptAfraTransferHandler.Id, out var transfer));
        Assert.Equal(KrptExecutionMode.ControlledExecution, transfer.Mode);
        Assert.Equal(KrptRisk.Critical, transfer.Risk);
        Assert.Equal(KrptAuthorization.HumanApproval, transfer.Authorization);

        Assert.True(registry.TryGet(KrptAfraAssetValueHandler.Id, out var value));
        Assert.Equal(KrptRisk.Critical, value.Risk);
        Assert.Equal(KrptAuthorization.Quorum, value.Authorization);
    }

    /// <summary>VERIFY and CERTIFICATE are the LEGAL_AUTHORITY triggers, and AFRA is a regulator.</summary>
    [Fact]
    public void Verify_and_certificate_require_a_legal_authority()
    {
        var registry = Registry();
        foreach (var id in new[] { KrptAfraAssetVerifyHandler.Id, KrptAfraCertificateHandler.Id })
        {
            Assert.True(registry.TryGet(id, out var spec));
            Assert.Equal(KrptAuthorization.LegalAuthority, spec.Authorization);
            Assert.Equal("REGULATED", spec.AuditClassification);
        }
    }

    [Theory]
    [InlineData("", Tenant, "SUBJECT_REFERENCE_MISSING")]
    [InlineData(SubjectRef, "", "TENANT_MISSING")]
    public async Task Unattributable_asset_claims_are_refused(string entityId, string tenant, string expected)
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptAfraAssetVerifyHandler.Id, out var spec));
        var sink = new Sink();

        var result = await Handler(KrptAfraAssetVerifyHandler.Id, registry, sink)
            .HandleAsync(Envelope(spec) with { EntityId = entityId, OrganizationId = tenant });

        Assert.False(result.Executed);
        Assert.Equal(expected, result.Detail);
        Assert.EndsWith(".refused", sink.Events.Single().EventType, StringComparison.Ordinal);
    }

    [Fact]
    public async Task An_asset_claim_with_no_source_system_is_refused()
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptAfraAssetVerifyHandler.Id, out var spec));
        var sink = new Sink();

        var result = await Handler(KrptAfraAssetVerifyHandler.Id, registry, sink)
            .HandleAsync(Envelope(spec) with { SourceSystem = string.Empty });

        Assert.False(result.Executed);
        Assert.Equal("SOURCE_SYSTEM_MISSING", result.Detail);
    }

    [Theory]
    [MemberData(nameof(EveryAfraTrigger))]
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
    /// AFRA is the African Financial Regulatory Authority, and these records are REGULATED. A
    /// payload asserting title, certification or a licensing determination is refused outright -
    /// an emitted certification is the artefact most likely to be read as the certificate itself.
    /// </summary>
    [Theory]
    [InlineData("{\"titleVerified\":\"reported\"}", "titleVerified")]
    [InlineData("{\"ownershipConfirmed\":\"reported\"}", "ownershipConfirmed")]
    [InlineData("{\"licensed\":\"reported\"}", "licensed")]
    [InlineData("{\"regulatorApproved\":\"reported\"}", "regulatorApproved")]
    [InlineData("{\"complianceStatus\":\"reported\"}", "complianceStatus")]
    public void A_payload_asserting_title_or_a_regulatory_determination_is_refused(string payload, string field)
    {
        var error = Assert.Throws<InvalidOperationException>(() =>
            KrptAfraHandlerBase.AssertReportsNoMeasuredFigure(payload, KrptAfraCertificateHandler.Id));

        Assert.Contains(field, error.Message, StringComparison.Ordinal);
        Assert.Contains("regulatory determination", error.Message, StringComparison.Ordinal);
    }

    [Theory]
    [InlineData("{\"valuation\":\"reported\"}", "valuation")]
    [InlineData("{\"tonnage\":\"reported\"}", "tonnage")]
    [InlineData("{\"hectares\":\"reported\"}", "hectares")]
    public void A_payload_naming_an_unmeasured_valuation_is_refused(string payload, string field)
    {
        var error = Assert.Throws<InvalidOperationException>(() =>
            KrptAfraHandlerBase.AssertReportsNoMeasuredFigure(payload, KrptAfraAssetValueHandler.Id));

        Assert.Contains(field, error.Message, StringComparison.Ordinal);
    }

    /// <summary>A tonnage is just a number, which is the other reason numbers are refused.</summary>
    [Theory]
    [InlineData("{\"reading\":48200}")]
    [InlineData("{\"nested\":{\"reading\":3.41}}")]
    [InlineData("[{\"reading\":7}]")]
    public void A_payload_carrying_any_number_is_refused(string payload)
    {
        Assert.Throws<InvalidOperationException>(() =>
            KrptAfraHandlerBase.AssertReportsNoMeasuredFigure(payload, KrptAfraReserveHandler.Id));
    }

    [Fact]
    public void A_payload_echoing_the_raw_subject_identifier_is_refused()
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptAfraAssetRegisterHandler.Id, out var spec));

        var error = Assert.Throws<InvalidOperationException>(() =>
            KrptAfraHandlerBase.AssertNoRawSubject($"{{\"holder\":\"{SubjectRef}\"}}", Envelope(spec)));

        Assert.Contains("EntityId", error.Message, StringComparison.Ordinal);
    }

    [Fact]
    public async Task An_envelope_naming_a_different_trigger_is_refused_before_any_audit()
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptAfraDisputeHandler.Id, out var spec));
        var sink = new Sink();

        var result = await Handler(KrptAfraDisputeHandler.Id, registry, sink)
            .HandleAsync(Envelope(spec) with { TriggerId = KrptAfraTransferHandler.Id });

        Assert.False(result.Executed);
        Assert.Equal("TRIGGER_MISMATCH", result.Detail);
        Assert.Empty(sink.Events);
    }

    [Fact]
    public async Task A_sink_that_never_completes_is_bounded_rather_than_hanging()
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptAfraReconcileHandler.Id, out var spec));
        var sink = new Sink { OnPublish = (_, ct) => Task.Delay(Timeout.Infinite, ct) };

        var handling = Handler(KrptAfraReconcileHandler.Id, registry, sink).HandleAsync(Envelope(spec));

        await Assert.ThrowsAnyAsync<Exception>(() => handling.WaitAsync(KrptTestTimeouts.HarnessGuard));
    }
}
