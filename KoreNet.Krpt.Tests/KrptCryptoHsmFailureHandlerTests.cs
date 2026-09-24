using System.Text.Json;
using KoreNet.Common.Krpt;
using Microsoft.Extensions.Logging.Abstractions;
using Xunit;

namespace KoreNet.Krpt.Tests;

/// <summary>
/// KRPT.CRYPTO.HSM_FAILURE records that an HSM operation failed at the module - and nothing
/// weaker. The failure-class split is the substance of the trigger, not defensive plumbing.
/// </summary>
public sealed class KrptCryptoHsmFailureHandlerTests
{
    private const string Tenant = "5c83d1fe-72ab-4d09-9e14-6b7f2a0c85d3";
    private const string KeyRef = "https://kv-korenet-cjyr25pvnbxgm.vault.azure.net/keys/korenet-lick-sign";
    private static readonly DateTimeOffset Timestamp = new(2026, 9, 18, 0, 0, 0, TimeSpan.Zero);

    private sealed class Sink : IKrptKeyLifecycleAuditSink
    {
        public List<KrptKeyLifecycleAudit> Events { get; } = [];

        public Task PublishAsync(KrptKeyLifecycleAudit audit, CancellationToken ct)
        {
            ct.ThrowIfCancellationRequested();
            Events.Add(audit);
            return Task.CompletedTask;
        }
    }

    private static KrptHsmOperationOutcome Outcome(
        KrptHsmFailureClass failureClass = KrptHsmFailureClass.ModuleFailure,
        bool completed = false) =>
        new("sign", KeyRef, completed, failureClass,
            completed ? "OK" : failureClass.ToString().ToUpperInvariant(), Timestamp.AddSeconds(-1));

    private static KrptEnvelope Envelope(KrptExecutionMode mode = KrptExecutionMode.Validate) =>
        KrptConformanceTests.EnvelopeFor(
            KrptConformanceTests.LoadRegistry().Get(KrptCryptoHsmFailureHandler.Id), mode) with
        {
            OrganizationId = Tenant,
            CreatedAt = Timestamp,
            AuditClassification = "SECURITY",
            DataClassification = "RESTRICTED",
        };

    private static KrptCryptoHsmFailureHandler Handler(KrptHsmOperationOutcome outcome, Sink sink) =>
        new(outcome, sink, NullLogger<KrptCryptoHsmFailureHandler>.Instance);

    [Fact]
    public async Task A_module_failure_observed_in_process_is_recorded()
    {
        var sink = new Sink();

        var result = await Handler(Outcome(), sink).HandleAsync(Envelope());

        Assert.True(result.Executed);
        var detail = JsonDocument.Parse(result.Detail!).RootElement;
        Assert.True(detail.GetProperty("assertionSupported").GetBoolean());
        Assert.Equal("ModuleFailure", detail.GetProperty("failureClass").GetString());
        Assert.Equal("observed-in-process", detail.GetProperty("provenance").GetString());
        Assert.Contains(sink.Events, e => e.EventType == "krpt.crypto.hsm_failure.recorded");
    }

    /// <summary>
    /// The reason this trigger needs a failure class at all. When these tests were written the
    /// korenet-api identity held no access policy on the vault containing korenet-lick-sign, so
    /// the first real call would fail with Authorization. Recording that as an HSM failure would
    /// announce a CRITICAL hardware fault that had not happened.
    /// </summary>
    [Theory]
    [InlineData(KrptHsmFailureClass.Configuration)]
    [InlineData(KrptHsmFailureClass.Authorization)]
    [InlineData(KrptHsmFailureClass.Connectivity)]
    public async Task Not_reaching_the_module_is_never_recorded_as_a_module_failure(
        KrptHsmFailureClass failureClass)
    {
        var sink = new Sink();

        var result = await Handler(Outcome(failureClass), sink).HandleAsync(Envelope());

        Assert.False(result.Executed);
        Assert.Equal(KrptRefusalReason.EvidenceMismatch, result.Refusal);
        var detail = JsonDocument.Parse(result.Detail!).RootElement;
        Assert.False(detail.GetProperty("assertionSupported").GetBoolean());
        Assert.Equal(failureClass.ToString(), detail.GetProperty("failureClass").GetString());
        Assert.Contains(sink.Events, e => e.Status.StartsWith("NOT_A_MODULE_FAILURE", StringComparison.Ordinal));
    }

    [Fact]
    public async Task A_completed_operation_supports_no_failure_assertion()
    {
        var sink = new Sink();

        var result = await Handler(Outcome(KrptHsmFailureClass.None, completed: true), sink)
            .HandleAsync(Envelope());

        Assert.False(result.Executed);
        Assert.Contains(sink.Events, e => e.Status == "OPERATION_COMPLETED");
    }

    /// <summary>Declared OBSERVE, so an Observe envelope never reaches the handler's logic.</summary>
    [Fact]
    public async Task Observe_mode_is_refused_and_validate_is_the_reachable_mode()
    {
        var spec = KrptConformanceTests.LoadRegistry().Get(KrptCryptoHsmFailureHandler.Id);
        Assert.Equal(KrptExecutionMode.Observe, spec.Mode);
        Assert.Equal(KrptKind.Alert, spec.Kind);

        var refused = await Handler(Outcome(), new Sink())
            .HandleAsync(Envelope(KrptExecutionMode.Observe));

        Assert.False(refused.Executed);
        Assert.Equal(KrptRefusalReason.ObserveMode, refused.Refusal);
    }

    /// <summary>
    /// The domain's other hazard: an audit trail for a crypto operation must not become a
    /// cryptographic claim, and must never carry key material.
    /// </summary>
    [Fact]
    public async Task The_audit_emits_a_pseudonymous_key_reference_and_claims_no_operation()
    {
        var sink = new Sink();

        var result = await Handler(Outcome(), sink).HandleAsync(Envelope());

        var detail = JsonDocument.Parse(result.Detail!).RootElement;
        Assert.False(detail.GetProperty("keyMaterialDisclosed").GetBoolean());
        Assert.False(detail.GetProperty("cryptographicOperationClaimed").GetBoolean());
        Assert.DoesNotContain("korenet-lick-sign", result.Detail!, StringComparison.Ordinal);
        Assert.All(sink.Events, e =>
        {
            Assert.Equal("pseudonymous-key-reference", e.ReferenceShape);
            Assert.DoesNotContain("korenet-lick-sign", e.SubjectReference, StringComparison.Ordinal);
        });
    }

    [Fact]
    public async Task An_outcome_observed_after_the_envelope_was_created_is_refused()
    {
        var future = Outcome() with { ObservedAtUtc = Timestamp.AddMinutes(1) };

        var result = await Handler(future, new Sink()).HandleAsync(Envelope());

        Assert.False(result.Executed);
        Assert.Equal(KrptRefusalReason.EvidenceMismatch, result.Refusal);
    }
}
