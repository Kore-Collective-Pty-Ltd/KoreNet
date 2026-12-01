using System.Security.Claims;
using System.Text.Json;
using Common.Fabric.Audit;
using KoreNet.Common.Krpt;
using KoreOps.PNR.Module.Models;
using KoreOps.PNR.Module.Services;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging.Abstractions;
using Xunit;

namespace KoreOps.PNR.Module.Tests;

public sealed class KrptSystemEmergencyStopAdapterTests
{
    private static readonly DateTimeOffset RequestedAt = new(2026, 9, 14, 10, 0, 0, TimeSpan.Zero);

    [Theory]
    [InlineData(true, true, KrptSystemEmergencyStopDisposition.Stopped)]
    [InlineData(false, true, KrptSystemEmergencyStopDisposition.StoppedDeliveryIncomplete)]
    [InlineData(true, false, KrptSystemEmergencyStopDisposition.StoppedDeliveryIncomplete)]
    public async Task Actual_service_result_maps_without_reexecuting_control(
        bool published, bool anchored, KrptSystemEmergencyStopDisposition expected)
    {
        var state = new PnrGoLiveStateStore();
        var bus = new TestBus(published);
        var crm = new TestCrm(anchored);
        var audit = new TestAudit();
        var service = Service(state, bus, crm, audit);
        var context = Context() with { RequestedAt = DateTimeOffset.UtcNow };

        var result = await service.ArmAsync(Request());
        context = context with { ObservedAt = DateTimeOffset.UtcNow };
        var evidence = Adapter().MapAuthorizedResult(Principal(), context, Request(), result);

        Assert.True(state.IsKillSwitchArmed);
        Assert.False(state.IsGoLiveArmed);
        Assert.Equal(expected, evidence.Disposition);
        Assert.Equal(result.ArmedAtUtc, evidence.ArmedAtUtc);
        var emitted = Assert.Single(bus.Events);
        Assert.Equal(PnrTopicRegistry.KillArmed, emitted.EventType);
        Assert.Equal("test-tenant", emitted.TenantId);
        Assert.Equal(emitted.CorrelationId, evidence.PnrCorrelationId);
        Assert.Equal(emitted.CausationId, evidence.PnrCausationId);
        Assert.Equal("KILL_SWITCHED", Assert.Single(crm.Statuses));
        Assert.Equal("PnrKillSwitchArmed", Assert.Single(audit.Actions));

        var replay = Adapter().MapAuthorizedResult(Principal(), context, Request(), result);
        Assert.Equal(JsonSerializer.Serialize(evidence), JsonSerializer.Serialize(replay));
        Assert.Single(bus.Events);
        Assert.Single(crm.Statuses);
        Assert.Single(audit.Actions);

        var duplicate = await service.ArmAsync(Request());
        var duplicateEvidence = Adapter().MapAuthorizedResult(Principal(), context, Request(), duplicate);
        Assert.Equal(KrptSystemEmergencyStopDisposition.Rejected, duplicateEvidence.Disposition);
        Assert.Null(duplicateEvidence.Envelope.CurrentState);
        Assert.True(state.IsKillSwitchArmed);
        Assert.Single(bus.Events);
    }

    [Fact]
    public async Task Actual_audit_failure_after_local_stop_has_no_success_acknowledgement()
    {
        var state = new PnrGoLiveStateStore();
        var service = Service(state, new TestBus(true), new TestCrm(true), new TestAudit(fail: true));
        var context = Context() with { RequestedAt = DateTimeOffset.UtcNow };

        await Assert.ThrowsAsync<InvalidOperationException>(() => service.ArmAsync(Request()));

        Assert.True(state.IsKillSwitchArmed);
        var evidence = Adapter().MapAuthorizedResult(Principal(),
            context with { ObservedAt = DateTimeOffset.UtcNow }, Request(), null);
        Assert.Equal(KrptSystemEmergencyStopDisposition.Unknown, evidence.Disposition);
        Assert.Equal(KrptOutcome.Pending, evidence.Envelope.Outcome);
        Assert.Null(evidence.Envelope.CurrentState);
        Assert.Null(evidence.EventBusPublished);
    }

    private static PnrKillSwitchService Service(PnrGoLiveStateStore state, TestBus bus, TestCrm crm, TestAudit audit) =>
        new(state, bus, crm, audit, new ConfigurationBuilder().AddInMemoryCollection(
            new Dictionary<string, string?> { ["PnrControlPlane:TenantId"] = "test-tenant" }).Build(),
            NullLogger<PnrKillSwitchService>.Instance);

    private sealed class TestBus(bool published) : IPnrEventBusPublisher
    {
        public List<PnrEventEnvelope> Events { get; } = [];
        public Task<bool> PublishAsync(PnrEventEnvelope envelope, CancellationToken ct = default)
        {
            ct.ThrowIfCancellationRequested();
            Events.Add(envelope);
            return Task.FromResult(published);
        }
    }

    private sealed class TestCrm(bool anchored) : IPnrCrmGoLiveAnchoringClient
    {
        public bool IsConfigured => true;
        public List<string> Statuses { get; } = [];
        public Task<bool> SetGoLiveStatusAsync(string status, Guid correlationId, object? metadata = null,
            CancellationToken ct = default)
        {
            ct.ThrowIfCancellationRequested();
            Statuses.Add(status);
            return Task.FromResult(anchored);
        }
        public Task<PnrCrmGoLiveStatusInfo?> GetStatusAsync(CancellationToken ct = default) =>
            Task.FromResult<PnrCrmGoLiveStatusInfo?>(null);
    }

    private sealed class TestAudit(bool fail = false) : IAuditTrail
    {
        public List<string> Actions { get; } = [];
        public Task LogAsync(string action, object data)
        {
            Actions.Add(action);
            return fail ? Task.FromException(new InvalidOperationException("Test audit unavailable")) : Task.CompletedTask;
        }
        public Task LogAsync(AuditEntry entry) => throw new NotSupportedException();
        public Task LogSecurityEventAsync(string eventType, string userId, object details) => throw new NotSupportedException();
        public Task LogVaultOperationAsync(string vaultId, string operation, object details) => throw new NotSupportedException();
        public Task LogComplianceEventAsync(string complianceType, object data) => throw new NotSupportedException();
    }

    [Fact]
    public void Missing_result_is_unknown_not_stopped_or_delivered()
    {
        var evidence = Adapter().MapAuthorizedResult(Principal(), Context(), Request(), null);

        Assert.Equal(KrptSystemEmergencyStopDisposition.Unknown, evidence.Disposition);
        Assert.Equal(KrptOutcome.Pending, evidence.Envelope.Outcome);
        Assert.Null(evidence.Envelope.CurrentState);
        Assert.Null(evidence.EventBusPublished);
        Assert.Null(evidence.CrmAnchored);
        Assert.Empty(evidence.Envelope.EvidenceReferences);
    }

    [Fact]
    public void Unauthenticated_context_cannot_be_mapped()
    {
        Assert.Throws<UnauthorizedAccessException>(() =>
            Adapter().MapAuthorizedResult(new ClaimsPrincipal(), Context(), Request(), null));
    }

    [Fact]
    public void Current_catalog_inheritance_is_preserved()
    {
        var envelope = Adapter().MapAuthorizedResult(Principal(), Context(), Request(), null).Envelope;

        Assert.Equal(KrptKind.Command, envelope.Kind);
        Assert.Equal(KrptExecutionMode.EmergencyStop, envelope.ExecutionMode);
        Assert.Equal(KrptAuthorization.HumanApproval, envelope.Authorization);
        Assert.Equal(KrptRisk.Critical, envelope.Risk);
        Assert.Equal(KrptBoundary.InternalTruth, envelope.Boundary);
        Assert.Equal("OPERATIONAL", envelope.AuditClassification);
        Assert.Equal("INTERNAL", envelope.DataClassification);
    }

    [Theory]
    [InlineData(true, true, KrptSystemEmergencyStopDisposition.Stopped)]
    [InlineData(true, false, KrptSystemEmergencyStopDisposition.StoppedDeliveryIncomplete)]
    [InlineData(false, true, KrptSystemEmergencyStopDisposition.StoppedDeliveryIncomplete)]
    [InlineData(false, false, KrptSystemEmergencyStopDisposition.StoppedDeliveryIncomplete)]
    public void Stop_and_external_delivery_are_separate(
        bool published, bool anchored, KrptSystemEmergencyStopDisposition expected)
    {
        var result = Result(published: published, anchored: anchored);
        var evidence = Adapter().MapAuthorizedResult(Principal(), Context(), Request(), result);

        Assert.Equal(expected, evidence.Disposition);
        Assert.Equal(KrptOutcome.Succeeded, evidence.Envelope.Outcome);
        Assert.Equal("KILL_SWITCHED", evidence.Envelope.CurrentState);
        Assert.Equal(published, evidence.EventBusPublished);
        Assert.Equal(anchored, evidence.CrmAnchored);
        Assert.False(evidence.GoLiveRevoked);
        Assert.Equal(KrptBoundary.InternalTruth, evidence.Envelope.Boundary);
        Assert.Equal(KrptReconciliationStatus.NotReconciled, evidence.Envelope.ReconciliationStatus);
    }

    [Fact]
    public void Source_ids_and_host_ids_remain_distinct_and_exact()
    {
        var context = Context();
        var result = Result();
        var evidence = Adapter().MapAuthorizedResult(Principal(), context, Request(), result);

        Assert.Equal(context.EventId.ToString("D"), evidence.Envelope.KrptId);
        Assert.Equal(context.EventId.ToString("D"), evidence.Envelope.SourceEventId);
        Assert.Equal(context.CorrelationId.ToString("D"), evidence.Envelope.CorrelationId);
        Assert.Equal(context.CausationId?.ToString("D"), evidence.Envelope.CausationId);
        Assert.Equal(context.IdempotencyKey, evidence.Envelope.IdempotencyKey);
        Assert.Equal(context.TenantId, evidence.Envelope.OrganizationId);
        Assert.Equal(context.RequestedAt, evidence.Envelope.CreatedAt);
        Assert.Equal(context.ObservedAt, evidence.Envelope.UpdatedAt);
        Assert.Equal(result.CorrelationId, evidence.PnrCorrelationId);
        Assert.Equal(result.CausationId, evidence.PnrCausationId);
        Assert.Equal(result.ArmedAtUtc, evidence.ArmedAtUtc);
        Assert.Contains($"pnr:correlation:{result.CorrelationId:D}", evidence.Envelope.EvidenceReferences);
        Assert.Contains($"pnr:causation:{result.CausationId:D}", evidence.Envelope.EvidenceReferences);
    }

    [Theory]
    [InlineData("Kill-switch already armed")]
    [InlineData("ArmedBy and Reason are required")]
    public void Explicit_rejection_does_not_assert_current_switch_state(string error)
    {
        var evidence = Adapter().MapAuthorizedResult(Principal(), Context(), Request(),
            new PnrKillSwitchResult { Success = false, Error = error });

        Assert.Equal(KrptSystemEmergencyStopDisposition.Rejected, evidence.Disposition);
        Assert.Equal(KrptOutcome.Rejected, evidence.Envelope.Outcome);
        Assert.Null(evidence.Envelope.CurrentState);
        Assert.Null(evidence.ArmedAtUtc);
    }

    [Theory]
    [MemberData(nameof(UncertainResults))]
    public void Incomplete_stale_or_conflicting_result_is_unknown(PnrKillSwitchResult result)
    {
        var evidence = Adapter().MapAuthorizedResult(Principal(), Context(), Request(), result);

        Assert.Equal(KrptSystemEmergencyStopDisposition.Unknown, evidence.Disposition);
        Assert.Equal(KrptOutcome.Pending, evidence.Envelope.Outcome);
        Assert.Null(evidence.Envelope.CurrentState);
    }

    public static IEnumerable<object[]> UncertainResults()
    {
        yield return [new PnrKillSwitchResult()];
        yield return [new PnrKillSwitchResult { Success = true }];
        yield return [Result(armed: false)];
        yield return [Result(error: "Contradictory result")];
        yield return [Result(correlation: Guid.Empty)];
        yield return [Result(armedAt: RequestedAt.AddSeconds(-1).UtcDateTime)];
        yield return [Result(armedAt: RequestedAt.AddSeconds(11).UtcDateTime)];
        yield return [Result(armedAt: DateTime.SpecifyKind(RequestedAt.UtcDateTime, DateTimeKind.Unspecified))];
        yield return [Result(success: false, error: "Failure after mutation")];
        yield return [new PnrKillSwitchResult { Success = false, Error = "Failure", EventBusPublished = true }];
        yield return [new PnrKillSwitchResult
        {
            Success = true, KillSwitchArmed = true,
            CorrelationId = Guid.NewGuid(), ArmedAtUtc = RequestedAt.UtcDateTime,
        }];
    }

    [Theory]
    [InlineData(false, "test-operator", true)]
    [InlineData(true, "test-operator", false)]
    [InlineData(true, "", true)]
    public void Missing_trusted_operator_fields_fail_closed(bool authenticated, string name, bool permitted)
    {
        var principal = new ClaimsPrincipal(new ClaimsIdentity(
            [new Claim(ClaimTypes.Name, name), new Claim("permission", permitted ? "sentinel.admin" : "reader")],
            authenticated ? "test-only" : null));

        Assert.Throws<UnauthorizedAccessException>(() =>
            Adapter().MapAuthorizedResult(principal, Context(), Request(), Result()));
    }

    [Fact]
    public void Different_tenant_cannot_relabel_global_control_evidence()
    {
        Assert.Throws<UnauthorizedAccessException>(() => Adapter().MapAuthorizedResult(
            Principal(), Context() with { TenantId = "other-tenant" }, Request(), Result()));
    }

    [Fact]
    public void Invalid_context_fails_before_mapping()
    {
        var contexts = new[]
        {
            Context() with { EventId = Guid.Empty },
            Context() with { CorrelationId = Guid.Empty },
            Context() with { CausationId = Guid.Empty },
            Context() with { RequestedAt = default },
            Context() with { ObservedAt = RequestedAt.AddSeconds(-1) },
            Context() with { IdempotencyKey = "" },
        };
        foreach (var context in contexts)
            Assert.Throws<ArgumentException>(() => Adapter().MapAuthorizedResult(Principal(), context, Request(), Result()));
    }

    [Fact]
    public void Request_text_is_not_exported_and_actor_comes_from_host()
    {
        var evidence = Adapter().MapAuthorizedResult(Principal(), Context(), Request(), Result());
        var serialized = JsonSerializer.Serialize(evidence);

        Assert.Equal("test-operator", evidence.Envelope.ActorId);
        Assert.DoesNotContain(Request().ArmedBy, serialized);
        Assert.DoesNotContain(Request().Reason, serialized);
    }

    [Fact]
    public async Task Mapping_is_deterministic_under_concurrency_and_adapter_recreation()
    {
        var result = Result();
        var expected = JsonSerializer.Serialize(Adapter().MapAuthorizedResult(Principal(), Context(), Request(), result));
        var actual = await Task.WhenAll(Enumerable.Range(0, 12).Select(_ => Task.Run(() =>
            JsonSerializer.Serialize(Adapter().MapAuthorizedResult(Principal(), Context(), Request(), result)))));

        Assert.All(actual, serialized => Assert.Equal(expected, serialized));
    }

    [Fact]
    public async Task Mapped_result_is_not_an_approval_to_dispatch_an_emergency_command()
    {
        var envelope = Adapter().MapAuthorizedResult(Principal(), Context(), Request(), Result()).Envelope;
        var dispatch = await new KrptDispatcher(Registry()).DispatchAsync(envelope);

        Assert.False(dispatch.Executed);
        Assert.Equal(KrptRefusalReason.NotAuthorized, dispatch.Refusal);
    }

    private static PnrKillSwitchResult Result(bool success = true, bool armed = true,
        bool published = true, bool anchored = true, string? error = null,
        Guid? correlation = null, DateTime? armedAt = null) => new()
    {
        Success = success,
        KillSwitchArmed = armed,
        EventBusPublished = published,
        CrmAnchored = anchored,
        Error = error,
        CorrelationId = correlation ?? Guid.Parse("ca706a70-8b2c-45f8-bdc8-eb379c516a4e"),
        CausationId = Guid.Parse("8f721dc4-fd6e-49e7-ad36-59c19c58c0b8"),
        ArmedAtUtc = armedAt ?? RequestedAt.AddSeconds(1).UtcDateTime,
    };

    private static KrptSystemEmergencyStopAdapter Adapter() => new(Registry(), "test-tenant");

    private static KrptTriggerRegistry Registry()
    {
        var directory = new DirectoryInfo(AppContext.BaseDirectory);
        while (directory is not null)
        {
            var catalog = Path.Combine(directory.FullName, "config", "krpt", "canonical-trigger-catalog.json");
            if (File.Exists(catalog))
                return KrptTriggerRegistry.LoadFromFile(catalog);
            directory = directory.Parent;
        }
        throw new FileNotFoundException("Canonical trigger catalog not found.");
    }

    private static ClaimsPrincipal Principal() => new(new ClaimsIdentity(
        [new Claim(ClaimTypes.Name, "test-operator"), new Claim("permission", "sentinel.admin")], "test-only"));

    private static PnrKillSwitchArmRequest Request() => new()
    {
        ArmedBy = "body-declared-name",
        Reason = "test-only-sensitive-reason",
    };

    private static KrptSystemEmergencyStopContext Context() => new(
        "test-tenant", Guid.Parse("558f63bd-6e43-4c39-8288-d2044b950501"),
        Guid.Parse("be01817b-4d8b-4472-a1d2-7d60fd4e0725"),
        Guid.Parse("96780416-26f5-48e6-8bb9-4e557f1e1067"),
        "test-stop-request", RequestedAt, RequestedAt.AddSeconds(10));
}
