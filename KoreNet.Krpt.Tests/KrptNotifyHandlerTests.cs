using System.Text.Json;
using KoreNet.Common.Krpt;
using Xunit;

namespace KoreNet.Krpt.Tests;

public sealed class KrptNotifyHandlerTests
{
    private const string Tenant = "1f6c40b2-95ad-4e73-8c21-de5079b4a3e8";
    private const string Source = "korenet-notify-fanout-3";
    private const string Recipient = "notify-recipient-8a2f61bd";

    private sealed class Sink : IKrptNotifyAuditSink
    {
        public List<KrptNotifyAudit> Events { get; } = [];
        public Func<KrptNotifyAudit, CancellationToken, Task>? OnPublish { get; init; }

        public Task PublishAsync(KrptNotifyAudit audit, CancellationToken ct)
        {
            Events.Add(audit);
            return OnPublish?.Invoke(audit, ct) ?? Task.CompletedTask;
        }
    }

    private static KrptTriggerRegistry Registry() => KrptConformanceTests.LoadRegistry();

    public static TheoryData<string> EveryNotifyTrigger()
    {
        var data = new TheoryData<string>();
        foreach (var spec in Registry().InDomain("NOTIFY"))
        {
            data.Add(spec.Id);
        }

        return data;
    }

    private static KrptNotifyHandlerBase Handler(string triggerId, KrptTriggerRegistry registry, Sink sink)
    {
        var type = typeof(KrptDispatcher).Assembly.GetTypes().Single(candidate =>
            !candidate.IsAbstract && typeof(KrptNotifyHandlerBase).IsAssignableFrom(candidate) &&
            (string?)candidate.GetField("Id")?.GetValue(null) == triggerId);
        return (KrptNotifyHandlerBase)Activator.CreateInstance(type, registry, sink)!;
    }

    private static KrptEnvelope Envelope(KrptTriggerSpec spec) => new()
    {
        TriggerId = spec.Id,
        KrptId = "krpt-" + spec.Id.ToLowerInvariant(),
        Kind = spec.Kind,
        Domain = spec.Domain,
        Version = "1.0.0",
        CorrelationId = "corr-notify-0001",
        CausationId = "cause-notify-0001",
        IdempotencyKey = "idem-notify-0001",
        ExecutionMode = KrptExecutionMode.Validate,
        Risk = spec.Risk,
        Authorization = spec.Authorization,
        Boundary = spec.Boundary,
        AuditClassification = spec.AuditClassification,
        DataClassification = spec.DataClassification,
        OrganizationId = Tenant,
        SourceSystem = Source,
        EntityId = Recipient,
        ExternalSystemReferences = [Recipient, "channel-batch-5"],
        CreatedAt = DateTimeOffset.UnixEpoch,
    };

    [Fact]
    public void Every_notify_trigger_has_a_concrete_handler()
    {
        var declared = Registry().InDomain("NOTIFY").Select(spec => spec.Id)
            .OrderBy(id => id, StringComparer.Ordinal).ToArray();
        var implemented = typeof(KrptDispatcher).Assembly.GetTypes()
            .Where(type => !type.IsAbstract && typeof(KrptNotifyHandlerBase).IsAssignableFrom(type))
            .Select(type => (string?)type.GetField("Id")?.GetValue(null))
            .Where(id => id is not null).OrderBy(id => id, StringComparer.Ordinal).ToArray();

        Assert.Equal(7, declared.Length);
        Assert.Equal(declared, implemented);
    }

    [Theory]
    [MemberData(nameof(EveryNotifyTrigger))]
    public async Task A_sourced_observation_is_recorded_and_no_delivery_is_claimed(string triggerId)
    {
        var registry = Registry();
        Assert.True(registry.TryGet(triggerId, out var spec));
        var sink = new Sink();

        var result = await Handler(triggerId, registry, sink)
            .HandleAsync(Envelope(spec)).WaitAsync(KrptTestTimeouts.HarnessGuard);

        Assert.True(result.Executed);
        var detail = JsonDocument.Parse(result.Detail!).RootElement;
        Assert.Equal("NOTIFICATION_EVENT_RECORDED", detail.GetProperty("status").GetString());
        foreach (var claim in new[] { "notificationSentByHandler", "recipientContactedByHandler",
            "deliveryConfirmedByHandler", "regulatorNotifiedByHandler", "escalationRaisedByHandler",
            "humanApprovalVerified" })
        {
            Assert.False(detail.GetProperty(claim).GetBoolean(), claim);
        }

        Assert.EndsWith(".completed", sink.Events.Single().EventType, StringComparison.Ordinal);
    }

    /// <summary>
    /// The catalog says this domain respects data classification, but every trigger is declared
    /// INTERNAL so the shared PII guard never engages. An address, a number and a device token are
    /// personal data regardless, which is what the family-local guard is for.
    /// </summary>
    [Theory]
    [MemberData(nameof(EveryNotifyTrigger))]
    public async Task The_recipient_is_pseudonymised_even_though_the_trigger_is_declared_internal(
        string triggerId)
    {
        var registry = Registry();
        Assert.True(registry.TryGet(triggerId, out var spec));
        Assert.Equal("INTERNAL", spec.DataClassification);
        var sink = new Sink();

        var result = await Handler(triggerId, registry, sink)
            .HandleAsync(Envelope(spec)).WaitAsync(KrptTestTimeouts.HarnessGuard);

        Assert.DoesNotContain(Recipient, result.Detail!, StringComparison.Ordinal);
        Assert.Equal(KrptPii.Reference(Recipient),
            JsonDocument.Parse(result.Detail!).RootElement.GetProperty("recipientReference").GetString());
        Assert.DoesNotContain(Recipient, JsonSerializer.Serialize(sink.Events.Single()), StringComparison.Ordinal);
    }

    [Theory]
    [MemberData(nameof(EveryNotifyTrigger))]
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

    /// <summary>
    /// Every trigger refuses the mode it declares. A handler that ran on APPROVAL_REQUIRED would be
    /// the regulatory notification rather than a record of one.
    /// </summary>
    [Theory]
    [MemberData(nameof(EveryNotifyTrigger))]
    public async Task Each_trigger_refuses_the_mode_it_declares(string triggerId)
    {
        var registry = Registry();
        Assert.True(registry.TryGet(triggerId, out var spec));
        Assert.NotEqual(KrptExecutionMode.Validate, spec.Mode);
        var sink = new Sink();

        var result = await Handler(triggerId, registry, sink)
            .HandleAsync(Envelope(spec) with { ExecutionMode = spec.Mode })
            .WaitAsync(KrptTestTimeouts.HarnessGuard);

        Assert.False(result.Executed);
        Assert.Equal("UNSUPPORTED_MODE", result.Detail);
    }

    /// <summary>Guards the split above: a catalog edit must not quietly relax the regulatory
    /// trigger to the same tier as an email.</summary>
    [Fact]
    public void Only_the_regulatory_trigger_is_critical_and_regulated()
    {
        var byRegulated = Registry().InDomain("NOTIFY")
            .ToLookup(spec => spec.AuditClassification == "REGULATED");

        Assert.Equal(6, byRegulated[false].Count());
        var regulatory = Assert.Single(byRegulated[true]);
        Assert.Equal(KrptNotifyRegulatoryHandler.Id, regulatory.Id);
        Assert.Equal(KrptRisk.Critical, regulatory.Risk);
        Assert.Equal(KrptAuthorization.HumanApproval, regulatory.Authorization);
        Assert.Equal(KrptExecutionMode.ApprovalRequired, regulatory.Mode);
    }

    [Theory]
    [InlineData("", Tenant, Source, "RECIPIENT_REFERENCE_MISSING")]
    [InlineData(Recipient, "", Source, "TENANT_MISSING")]
    [InlineData(Recipient, Tenant, "", "SOURCE_SYSTEM_MISSING")]
    public async Task Unattributable_observations_are_refused(
        string entityId, string tenant, string source, string expected)
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptNotifyRegulatoryHandler.Id, out var spec));
        var sink = new Sink();

        var result = await Handler(KrptNotifyRegulatoryHandler.Id, registry, sink).HandleAsync(
            Envelope(spec) with { EntityId = entityId, OrganizationId = tenant, SourceSystem = source })
            .WaitAsync(KrptTestTimeouts.HarnessGuard);

        Assert.False(result.Executed);
        Assert.Equal(expected, result.Detail);
        Assert.EndsWith(".refused", sink.Events.Single().EventType, StringComparison.Ordinal);
    }

    [Theory]
    [InlineData("{\"sent\":true}")]
    [InlineData("{\"delivered\":false}")]
    [InlineData("{\"regulatorNotified\":true}")]
    [InlineData("{\"acknowledged\":true}")]
    [InlineData("{\"nested\":{\"bounced\":false}}")]
    public void A_payload_asserting_a_delivery_is_refused(string payload)
    {
        var error = Assert.Throws<InvalidOperationException>(() =>
            KrptNotifyHandlerBase.AssertDeliversNothing(payload, KrptNotifyRegulatoryHandler.Id));

        Assert.Contains("asserts a delivery", error.Message, StringComparison.Ordinal);
    }

    [Theory]
    [InlineData("{\"recipientCount\":12}")]
    [InlineData("{\"deliveryMs\":340}")]
    [InlineData("{\"retryCount\":0}")]
    public void A_payload_reporting_an_unmeasured_figure_is_refused(string payload)
    {
        Assert.Throws<InvalidOperationException>(() =>
            KrptNotifyHandlerBase.AssertDeliversNothing(payload, KrptNotifyEmailHandler.Id));
    }

    [Fact]
    public void Any_numeric_value_is_refused_whatever_it_is_called()
    {
        var error = Assert.Throws<InvalidOperationException>(() =>
            KrptNotifyHandlerBase.AssertDeliversNothing(
                "{\"somethingHarmless\":7}", KrptNotifySmsHandler.Id));

        Assert.Contains("carries a numeric value", error.Message, StringComparison.Ordinal);
    }

    [Fact]
    public void A_payload_carrying_the_raw_recipient_is_refused()
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptNotifyEmailHandler.Id, out var spec));

        var error = Assert.Throws<InvalidOperationException>(() =>
            KrptNotifyHandlerBase.AssertNoRawRecipient(
                "{\"to\":\"" + Recipient + "\"}", Envelope(spec)));

        Assert.Contains("contains the raw value", error.Message, StringComparison.Ordinal);
    }

    [Fact]
    public async Task An_unconfirmed_audit_delivery_fails_the_dispatch()
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptNotifyEscalationHandler.Id, out var spec));
        var sink = new Sink { OnPublish = (_, _) => throw new InvalidOperationException("bus down") };

        await Assert.ThrowsAsync<InvalidOperationException>(() =>
            Handler(KrptNotifyEscalationHandler.Id, registry, sink)
                .HandleAsync(Envelope(spec)).WaitAsync(KrptTestTimeouts.HarnessGuard));
    }

    [Fact]
    public async Task An_envelope_whose_metadata_contradicts_the_catalog_is_refused()
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptNotifyWebhookHandler.Id, out var spec));
        var sink = new Sink();

        var result = await Handler(KrptNotifyWebhookHandler.Id, registry, sink).HandleAsync(
            Envelope(spec) with { Risk = KrptRisk.Low }).WaitAsync(KrptTestTimeouts.HarnessGuard);

        Assert.False(result.Executed);
        Assert.Equal("INVALID_METADATA", result.Detail);
        Assert.Empty(sink.Events);
    }

    [Fact]
    public async Task An_envelope_addressed_to_another_channel_is_refused()
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptNotifyEmailHandler.Id, out var spec));
        var sink = new Sink();

        var result = await Handler(KrptNotifyEmailHandler.Id, registry, sink).HandleAsync(
            Envelope(spec) with { TriggerId = KrptNotifySmsHandler.Id })
            .WaitAsync(KrptTestTimeouts.HarnessGuard);

        Assert.False(result.Executed);
        Assert.Equal("TRIGGER_MISMATCH", result.Detail);
        Assert.Empty(sink.Events);
    }
}
