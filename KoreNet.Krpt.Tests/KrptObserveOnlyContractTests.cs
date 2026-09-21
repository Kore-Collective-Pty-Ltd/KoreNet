using KoreNet.Common.Krpt;
using Xunit;

namespace KoreNet.Krpt.Tests;

/// <summary>
/// OBSERVE-declared triggers split in two, and the difference decides whether writing a handler
/// would be useful or dead code.
///
/// A COMMAND declared OBSERVE can never execute: KrptDispatcher refuses it whatever mode the
/// caller selects, because taking the mode from the envelope alone would let any caller escalate
/// it. A handler registered for one is unreachable.
///
/// An EVENT or ALERT declared OBSERVE is only refused when the *envelope* carries Observe. The
/// dispatcher deliberately permits read-only assertions on those, so a handler does run when a
/// caller dispatches one under VALIDATE. Those are unimplemented, not unimplementable - a
/// distinction worth a test, because reading "OBSERVE" alone suggests the opposite.
/// </summary>
public sealed class KrptObserveOnlyContractTests
{
    /// <summary>COMMAND + OBSERVE. Unreachable by construction; must stay handler-less.</summary>
    private static readonly string[] NeverExecutable =
        ["KRPT.SYSTEM.RESTART", "KRPT.VERSION.ROLLBACK"];

    /// <summary>EVENT/ALERT + OBSERVE. Reachable under a caller-selected VALIDATE.</summary>
    private static readonly string[] ObserveButReachable =
    [
        "KRPT.OBSERVABILITY.LOG",
        "KRPT.OBSERVABILITY.TRACE",
        "KRPT.OBSERVABILITY.ALERT",
        "KRPT.OBSERVABILITY.RECOVERY",
        "KRPT.CRYPTO.HSM_FAILURE",
    ];

    public static TheoryData<string> EveryNeverExecutableTrigger() => Data(NeverExecutable);

    public static TheoryData<string> EveryReachableObserveTrigger() => Data(ObserveButReachable);

    private static TheoryData<string> Data(string[] triggerIds)
    {
        var data = new TheoryData<string>();
        foreach (var triggerId in triggerIds)
        {
            data.Add(triggerId);
        }

        return data;
    }

    [Theory]
    [MemberData(nameof(EveryNeverExecutableTrigger))]
    public void A_never_executable_trigger_is_a_command_declared_observe(string triggerId)
    {
        var spec = KrptConformanceTests.LoadRegistry().Get(triggerId);

        Assert.Equal(KrptKind.Command, spec.Kind);
        Assert.Equal(KrptExecutionMode.Observe, spec.Mode);
    }

    /// <summary>
    /// The guard that matters: not that these are unimplemented, but that implementing one would
    /// change nothing. If this fails, the dispatcher's anti-escalation rule has moved.
    /// </summary>
    [Theory]
    [MemberData(nameof(EveryNeverExecutableTrigger))]
    public async Task No_caller_selected_mode_can_execute_a_never_executable_trigger(string triggerId)
    {
        var registry = KrptConformanceTests.LoadRegistry();
        var handler = new RecordingHandler(triggerId);

        foreach (var mode in Enum.GetValues<KrptExecutionMode>())
        {
            var envelope = Envelope(registry.Get(triggerId)) with { ExecutionMode = mode };

            var result = await new KrptDispatcher(registry, [handler]).DispatchAsync(envelope);

            Assert.False(result.Executed, $"{triggerId} executed under {mode}");
            Assert.Equal(KrptRefusalReason.ObserveMode, result.Refusal);
        }

        Assert.Equal(0, handler.Calls);
    }

    /// <summary>
    /// A caller-written grant is not evidence. Supplying one must not move a COMMAND declared
    /// OBSERVE, or the gate would be satisfiable by the party it constrains.
    /// </summary>
    [Theory]
    [MemberData(nameof(EveryNeverExecutableTrigger))]
    public async Task A_caller_written_grant_cannot_override_the_catalog(string triggerId)
    {
        var registry = KrptConformanceTests.LoadRegistry();
        var handler = new RecordingHandler(triggerId);
        var envelope = Envelope(registry.Get(triggerId)) with
        {
            ExecutionMode = KrptExecutionMode.LiveExecution,
            Authorization = KrptAuthorization.None,
            Boundary = KrptBoundary.AuthorizedAction,
        };
        var grant = new KrptAuthorizationGrant
        {
            TriggerId = triggerId,
            CorrelationId = envelope.CorrelationId,
            ApprovalReference = "caller-written-not-verified",
            Approvers = [new KrptApprover { Identity = "caller", Roles = ["operator"] }],
        };

        var result = await new KrptDispatcher(registry, [handler]).DispatchAsync(envelope, grant);

        Assert.Equal(0, handler.Calls);
        Assert.False(result.Executed);
        Assert.Equal(KrptRefusalReason.ObserveMode, result.Refusal);
    }

    [Theory]
    [MemberData(nameof(EveryReachableObserveTrigger))]
    public void A_reachable_observe_trigger_is_not_a_command(string triggerId)
    {
        var spec = KrptConformanceTests.LoadRegistry().Get(triggerId);

        Assert.Equal(KrptExecutionMode.Observe, spec.Mode);
        Assert.NotEqual(KrptKind.Command, spec.Kind);
    }

    /// <summary>
    /// Records the asymmetry explicitly. These five are reachable under VALIDATE, so leaving them
    /// unimplemented is a backlog item rather than a design decision - and a future handler for
    /// one of them will run, unlike a handler for KRPT.SYSTEM.RESTART.
    /// </summary>
    [Theory]
    [MemberData(nameof(EveryReachableObserveTrigger))]
    public async Task A_reachable_observe_trigger_reaches_its_handler_under_validate(string triggerId)
    {
        var registry = KrptConformanceTests.LoadRegistry();
        var handler = new RecordingHandler(triggerId);
        var envelope = Envelope(registry.Get(triggerId)) with
        {
            ExecutionMode = KrptExecutionMode.Validate,
        };

        var result = await new KrptDispatcher(registry, [handler]).DispatchAsync(envelope);

        Assert.Equal(1, handler.Calls);
        Assert.True(result.Executed);
    }

    [Theory]
    [MemberData(nameof(EveryReachableObserveTrigger))]
    public async Task A_reachable_observe_trigger_is_still_refused_under_observe(string triggerId)
    {
        var registry = KrptConformanceTests.LoadRegistry();
        var handler = new RecordingHandler(triggerId);
        var envelope = Envelope(registry.Get(triggerId)) with
        {
            ExecutionMode = KrptExecutionMode.Observe,
        };

        var result = await new KrptDispatcher(registry, [handler]).DispatchAsync(envelope);

        Assert.Equal(0, handler.Calls);
        Assert.False(result.Executed);
        Assert.Equal(KrptRefusalReason.ObserveMode, result.Refusal);
    }

    [Theory]
    [MemberData(nameof(EveryNeverExecutableTrigger))]
    [MemberData(nameof(EveryReachableObserveTrigger))]
    public async Task Unregistered_it_reports_not_implemented_rather_than_execution(string triggerId)
    {
        var registry = KrptConformanceTests.LoadRegistry();

        var result = await new KrptDispatcher(registry).DispatchAsync(Envelope(registry.Get(triggerId)));

        Assert.False(result.Executed);
        Assert.Equal(KrptRefusalReason.NotImplemented, result.Refusal);
    }

    private static KrptEnvelope Envelope(KrptTriggerSpec spec) => new()
    {
        TriggerId = spec.Id,
        KrptId = "observe-only-test-event",
        Kind = spec.Kind,
        Domain = spec.Domain,
        Version = "1.0.0",
        CorrelationId = "observe-only-test-correlation",
        CausationId = "observe-only-test-cause",
        IdempotencyKey = "observe-only-test-idempotency",
        ExecutionMode = spec.Mode,
        Risk = spec.Risk,
        Authorization = spec.Authorization,
        Boundary = spec.Boundary,
        CreatedAt = DateTimeOffset.Parse("2026-09-18T00:00:00Z"),
    };

    private sealed class RecordingHandler(string triggerId) : IKrptTriggerHandler
    {
        public string TriggerId => triggerId;
        public int Calls { get; private set; }

        public Task<KrptDispatchResult> HandleAsync(KrptEnvelope envelope, CancellationToken ct = default)
        {
            Calls++;
            return Task.FromResult(KrptDispatchResult.Ran(TriggerId, envelope.CorrelationId));
        }
    }
}
