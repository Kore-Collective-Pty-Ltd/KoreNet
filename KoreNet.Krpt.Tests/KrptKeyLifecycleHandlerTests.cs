using System.Text.Json;
using KoreNet.Common.Krpt;
using Xunit;

namespace KoreNet.Krpt.Tests;

public sealed class KrptKeyLifecycleHandlerTests
{
    private const string Tenant = "5c83d1fe-72ab-4d09-9e14-6b7f2a0c85d3";
    private const string Source = "korenet-hsm-observer-0";
    private const string KeyRef = "kore-signing-" + "fixture";

    /// <summary>
    /// VERIFY and SIGNATURE_FAILURE are implemented elsewhere. HSM_FAILURE is implemented nowhere,
    /// but not because OBSERVE blocks it: SIGNATURE_FAILURE is ALERT + OBSERVE too and still has a
    /// handler. HSM_FAILURE simply has no producer and no declared evidence contract.
    /// </summary>
    private static readonly string[] NotInThisFamily =
        ["KRPT.CRYPTO.VERIFY", "KRPT.CRYPTO.SIGNATURE_FAILURE", "KRPT.CRYPTO.HSM_FAILURE"];

    private sealed class Sink : IKrptKeyLifecycleAuditSink
    {
        public List<KrptKeyLifecycleAudit> Events { get; } = [];
        public Func<KrptKeyLifecycleAudit, CancellationToken, Task>? OnPublish { get; init; }

        public Task PublishAsync(KrptKeyLifecycleAudit audit, CancellationToken ct)
        {
            Events.Add(audit);
            return OnPublish?.Invoke(audit, ct) ?? Task.CompletedTask;
        }
    }

    private static KrptTriggerRegistry Registry() => KrptConformanceTests.LoadRegistry();

    public static TheoryData<string> EveryKeyLifecycleTrigger()
    {
        var data = new TheoryData<string>();
        foreach (var spec in Registry().InDomain("CRYPTO")
            .Where(spec => !NotInThisFamily.Contains(spec.Id)))
        {
            data.Add(spec.Id);
        }

        return data;
    }

    private static KrptKeyLifecycleHandlerBase Handler(
        string triggerId, KrptTriggerRegistry registry, Sink sink)
    {
        var type = typeof(KrptDispatcher).Assembly.GetTypes().Single(candidate =>
            !candidate.IsAbstract && typeof(KrptKeyLifecycleHandlerBase).IsAssignableFrom(candidate) &&
            (string?)candidate.GetField("Id")?.GetValue(null) == triggerId);
        return (KrptKeyLifecycleHandlerBase)Activator.CreateInstance(type, registry, sink)!;
    }

    private static KrptEnvelope Envelope(KrptTriggerSpec spec) => new()
    {
        TriggerId = spec.Id,
        KrptId = "krpt-" + spec.Id.ToLowerInvariant(),
        Kind = spec.Kind,
        Domain = spec.Domain,
        Version = "1.0.0",
        CorrelationId = "corr-crypto-0001",
        CausationId = "cause-crypto-0001",
        IdempotencyKey = string.Concat("idem-", "crypto-", "fixture"),
        ExecutionMode = KrptExecutionMode.Validate,
        Risk = spec.Risk,
        Authorization = spec.Authorization,
        Boundary = spec.Boundary,
        AuditClassification = spec.AuditClassification,
        DataClassification = spec.DataClassification,
        OrganizationId = Tenant,
        SourceSystem = Source,
        EntityId = KeyRef,
        ExternalSystemReferences = [KeyRef, "hsm-slot-3"],
        CreatedAt = DateTimeOffset.UnixEpoch,
    };

    [Fact]
    public void Every_key_lifecycle_trigger_has_a_concrete_handler()
    {
        var declared = Registry().InDomain("CRYPTO").Select(spec => spec.Id)
            .Where(id => !NotInThisFamily.Contains(id))
            .OrderBy(id => id, StringComparer.Ordinal).ToArray();
        var implemented = typeof(KrptDispatcher).Assembly.GetTypes()
            .Where(type => !type.IsAbstract && typeof(KrptKeyLifecycleHandlerBase).IsAssignableFrom(type))
            .Select(type => (string?)type.GetField("Id")?.GetValue(null))
            .Where(id => id is not null).OrderBy(id => id, StringComparer.Ordinal).ToArray();

        Assert.NotEmpty(declared);
        Assert.Equal(declared, implemented);
    }

    /// <summary>
    /// Guards the exclusion above. HSM_FAILURE must stay OBSERVE: if the catalog ever promoted it,
    /// this fails rather than leaving a trigger silently unhandled.
    /// </summary>
    [Fact]
    public void Hsm_failure_is_observe_and_has_no_key_lifecycle_handler()
    {
        var registry = Registry();
        Assert.True(registry.TryGet("KRPT.CRYPTO.HSM_FAILURE", out var spec));

        Assert.Equal(KrptExecutionMode.Observe, spec.Mode);
        Assert.DoesNotContain(typeof(KrptDispatcher).Assembly.GetTypes()
            .Where(type => !type.IsAbstract && typeof(KrptKeyLifecycleHandlerBase).IsAssignableFrom(type))
            .Select(type => (string?)type.GetField("Id")?.GetValue(null)), id => id == spec.Id);
    }

    /// <summary>
    /// Why HSM_FAILURE is not in this family, pinned so the reason cannot drift back to the wrong one.
    ///
    /// Three comments here once said OBSERVE made it unreachable, so a handler "can never run".
    /// That was false, and it is now demonstrably so: HSM_FAILURE has a handler, and so does
    /// SIGNATURE_FAILURE, which declares the identical kind and mode. OBSERVE excludes a handler
    /// only for a COMMAND, which the dispatcher refuses whatever mode the caller selects. For an
    /// ALERT it does not - both of these are reachable under VALIDATE. HSM_FAILURE simply belongs
    /// to its own producer-fed path rather than to the key-lifecycle base.
    /// </summary>
    [Fact]
    public void Observe_alone_is_not_what_excludes_hsm_failure_because_signature_failure_matches_it()
    {
        var registry = Registry();
        Assert.True(registry.TryGet("KRPT.CRYPTO.HSM_FAILURE", out var hsmFailure));
        Assert.True(registry.TryGet("KRPT.CRYPTO.SIGNATURE_FAILURE", out var signatureFailure));

        Assert.Equal(signatureFailure.Kind, hsmFailure.Kind);
        Assert.Equal(signatureFailure.Mode, hsmFailure.Mode);
        Assert.Equal(KrptExecutionMode.Observe, hsmFailure.Mode);
        Assert.NotEqual(KrptKind.Command, hsmFailure.Kind);

        var implementedElsewhere = typeof(KrptDispatcher).Assembly.GetTypes()
            .Where(type => !type.IsAbstract && typeof(IKrptTriggerHandler).IsAssignableFrom(type))
            .Select(type => (string?)type.GetField("Id")?.GetValue(null))
            .ToArray();

        // Both declare ALERT + OBSERVE and both are implemented, which is the point.
        Assert.Contains(signatureFailure.Id, implementedElsewhere);
        Assert.Contains(hsmFailure.Id, implementedElsewhere);
    }

    [Theory]
    [MemberData(nameof(EveryKeyLifecycleTrigger))]
    public async Task A_sourced_observation_is_recorded_and_no_crypto_operation_is_claimed(string triggerId)
    {
        var registry = Registry();
        Assert.True(registry.TryGet(triggerId, out var spec));
        var sink = new Sink();

        var result = await Handler(triggerId, registry, sink)
            .HandleAsync(Envelope(spec)).WaitAsync(KrptTestTimeouts.HarnessGuard);

        Assert.True(result.Executed);
        var detail = JsonDocument.Parse(result.Detail!).RootElement;
        Assert.Equal("KEY_LIFECYCLE_EVENT_RECORDED", detail.GetProperty("status").GetString());
        foreach (var claim in new[] { "keyCreatedByHandler", "keyRotatedByHandler",
            "keyRevokedByHandler", "signatureProducedByHandler", "keyMaterialAccessed",
            "hsmAttestationVerified", "externalAuthorityVerified" })
        {
            Assert.False(detail.GetProperty(claim).GetBoolean(), claim);
        }

        Assert.EndsWith(".completed", sink.Events.Single().EventType, StringComparison.Ordinal);
    }

    [Theory]
    [MemberData(nameof(EveryKeyLifecycleTrigger))]
    public async Task The_key_identifier_is_pseudonymised(string triggerId)
    {
        var registry = Registry();
        Assert.True(registry.TryGet(triggerId, out var spec));
        var sink = new Sink();

        var result = await Handler(triggerId, registry, sink)
            .HandleAsync(Envelope(spec)).WaitAsync(KrptTestTimeouts.HarnessGuard);

        Assert.DoesNotContain(KeyRef, result.Detail!, StringComparison.Ordinal);
        Assert.Equal(KrptPii.Reference(KeyRef),
            JsonDocument.Parse(result.Detail!).RootElement.GetProperty("keyReference").GetString());
        Assert.DoesNotContain(KeyRef, JsonSerializer.Serialize(sink.Events.Single()), StringComparison.Ordinal);
    }

    [Theory]
    [MemberData(nameof(EveryKeyLifecycleTrigger))]
    public async Task Every_mode_other_than_validate_is_refused(string triggerId)
    {
        var registry = Registry();
        Assert.True(registry.TryGet(triggerId, out var spec));
        var sink = new Sink();

        foreach (var mode in Enum.GetValues<KrptExecutionMode>()
            .Where(mode => mode != KrptExecutionMode.Validate))
        {
            var result = await Handler(triggerId, registry, sink)
                .HandleAsync(Envelope(spec) with { ExecutionMode = mode }).WaitAsync(KrptTestTimeouts.HarnessGuard);

            Assert.False(result.Executed, $"{triggerId} accepted {mode}");
            Assert.Equal("UNSUPPORTED_MODE", result.Detail);
        }

        Assert.Empty(sink.Events);
    }

    /// <summary>
    /// Accepting the declared mode would be the actuation this layer does not perform: a handler
    /// that ran on CONTROLLED_EXECUTION would be asserting the key was rotated.
    /// </summary>
    [Theory]
    [MemberData(nameof(EveryKeyLifecycleTrigger))]
    public async Task Each_trigger_refuses_the_mode_it_declares(string triggerId)
    {
        var registry = Registry();
        Assert.True(registry.TryGet(triggerId, out var spec));
        Assert.NotEqual(KrptExecutionMode.Validate, spec.Mode);
        var sink = new Sink();

        var result = await Handler(triggerId, registry, sink)
            .HandleAsync(Envelope(spec) with { ExecutionMode = spec.Mode }).WaitAsync(KrptTestTimeouts.HarnessGuard);

        Assert.False(result.Executed, $"{triggerId} accepted its declared {spec.Mode}");
        Assert.Equal("UNSUPPORTED_MODE", result.Detail);
    }

    /// <summary>Guards the test above: if the catalog changed, it would silently go vacuous.</summary>
    [Fact]
    public void All_four_are_critical_and_none_declares_validate()
    {
        var specs = Registry().InDomain("CRYPTO")
            .Where(spec => !NotInThisFamily.Contains(spec.Id)).ToArray();

        Assert.Equal(4, specs.Length);
        Assert.All(specs, spec => Assert.Equal(KrptRisk.Critical, spec.Risk));
        Assert.All(specs, spec => Assert.NotEqual(KrptExecutionMode.Validate, spec.Mode));
        Assert.Single(specs.Where(spec => spec.Mode == KrptExecutionMode.ApprovalRequired));
    }

    [Theory]
    [InlineData("", Tenant, Source, "KEY_REFERENCE_MISSING")]
    [InlineData(KeyRef, "", Source, "TENANT_MISSING")]
    [InlineData(KeyRef, Tenant, "", "SOURCE_SYSTEM_MISSING")]
    public async Task Unattributable_observations_are_refused(
        string entityId, string tenant, string source, string expected)
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptCryptoKeyRevokeHandler.Id, out var spec));
        var sink = new Sink();

        var result = await Handler(KrptCryptoKeyRevokeHandler.Id, registry, sink).HandleAsync(
            Envelope(spec) with { EntityId = entityId, OrganizationId = tenant, SourceSystem = source })
            .WaitAsync(KrptTestTimeouts.HarnessGuard);

        Assert.False(result.Executed);
        Assert.Equal(expected, result.Detail);
        Assert.EndsWith(".refused", sink.Events.Single().EventType, StringComparison.Ordinal);
    }

    /// <summary>
    /// A disclosure, not merely a false claim: key material in a SECURITY audit trail is the
    /// failure that cannot be walked back once published.
    /// </summary>
    [Theory]
    [InlineData("{\"privateKey\":\"x\"}")]
    [InlineData("{\"keyMaterial\":\"x\"}")]
    [InlineData("{\"mnemonic\":\"x\"}")]
    [InlineData("{\"nested\":{\"sharedSecret\":\"x\"}}")]
    public void A_payload_naming_key_material_is_refused(string payload)
    {
        var error = Assert.Throws<InvalidOperationException>(() =>
            KrptKeyLifecycleHandlerBase.AssertReportsNoMeasuredFigure(payload, KrptCryptoSignHandler.Id));

        Assert.Contains("would place key material", error.Message, StringComparison.Ordinal);
    }

    [Theory]
    [InlineData("{\"keyRotated\":true}")]
    [InlineData("{\"signed\":true}")]
    [InlineData("{\"signatureValid\":false}")]
    [InlineData("{\"nested\":{\"keyRevoked\":false}}")]
    public void A_payload_claiming_a_crypto_operation_is_refused(string payload)
    {
        var error = Assert.Throws<InvalidOperationException>(() =>
            KrptKeyLifecycleHandlerBase.AssertReportsNoMeasuredFigure(payload, KrptCryptoKeyRotateHandler.Id));

        Assert.Contains("asserts a cryptographic operation", error.Message, StringComparison.Ordinal);
    }

    [Theory]
    [InlineData("{\"keyLength\":256}")]
    [InlineData("{\"entropyBits\":128}")]
    public void A_payload_reporting_an_unmeasured_figure_is_refused(string payload)
    {
        Assert.Throws<InvalidOperationException>(() =>
            KrptKeyLifecycleHandlerBase.AssertReportsNoMeasuredFigure(payload, KrptCryptoKeyCreateHandler.Id));
    }

    /// <summary>
    /// A bare number is refused before any name check, because a digit-matching guard also matches
    /// the digits inside a timestamp - and a key length is just a number.
    /// </summary>
    [Fact]
    public void Any_numeric_value_is_refused_whatever_it_is_called()
    {
        var error = Assert.Throws<InvalidOperationException>(() =>
            KrptKeyLifecycleHandlerBase.AssertReportsNoMeasuredFigure(
                "{\"somethingHarmless\":7}", KrptCryptoSignHandler.Id));

        Assert.Contains("carries a numeric value", error.Message, StringComparison.Ordinal);
    }

    [Fact]
    public void A_payload_carrying_the_raw_key_identifier_is_refused()
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptCryptoSignHandler.Id, out var spec));

        var error = Assert.Throws<InvalidOperationException>(() =>
            KrptKeyLifecycleHandlerBase.AssertNoRawSubject(
                "{\"key\":\"" + KeyRef + "\"}", Envelope(spec)));

        Assert.Contains("contains the raw value", error.Message, StringComparison.Ordinal);
    }

    [Fact]
    public async Task An_unconfirmed_audit_delivery_fails_the_dispatch()
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptCryptoKeyCreateHandler.Id, out var spec));
        var sink = new Sink { OnPublish = (_, _) => throw new InvalidOperationException("bus down") };

        await Assert.ThrowsAsync<InvalidOperationException>(() =>
            Handler(KrptCryptoKeyCreateHandler.Id, registry, sink)
                .HandleAsync(Envelope(spec)).WaitAsync(KrptTestTimeouts.HarnessGuard));
    }

    [Fact]
    public async Task An_envelope_whose_metadata_contradicts_the_catalog_is_refused()
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptCryptoKeyRotateHandler.Id, out var spec));
        var sink = new Sink();

        var result = await Handler(KrptCryptoKeyRotateHandler.Id, registry, sink).HandleAsync(
            Envelope(spec) with { Risk = KrptRisk.Low }).WaitAsync(KrptTestTimeouts.HarnessGuard);

        Assert.False(result.Executed);
        Assert.Equal("INVALID_METADATA", result.Detail);
        Assert.Empty(sink.Events);
    }

    [Fact]
    public async Task An_envelope_addressed_to_another_trigger_is_refused()
    {
        var registry = Registry();
        Assert.True(registry.TryGet(KrptCryptoSignHandler.Id, out var spec));
        var sink = new Sink();

        var result = await Handler(KrptCryptoSignHandler.Id, registry, sink).HandleAsync(
            Envelope(spec) with { TriggerId = KrptCryptoKeyRevokeHandler.Id })
            .WaitAsync(KrptTestTimeouts.HarnessGuard);

        Assert.False(result.Executed);
        Assert.Equal("TRIGGER_MISMATCH", result.Detail);
        Assert.Empty(sink.Events);
    }
}
