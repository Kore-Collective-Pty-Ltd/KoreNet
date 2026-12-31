using FluentAssertions;
using KoreNet.OmegaEngine.Capabilities;
using Xunit;

namespace KoreNet.OmegaEngine.Tests;

public sealed class Omega111Tests
{
    [Fact]
    public void Totality_requires_complete_unique_valid_and_healthy_evidence()
    {
        var service = new OmegaSupremeTotalityService();
        var valid = Probe("a");

        service.Assess(["a"], [valid]).Complete.Should().BeTrue();
        service.Assess([], []).Issues.Should().Contain(i => i.Code == "EMPTY_SCOPE");
        new Omega111SentinelSupremeService().Find(new OmegaTotalityAssessment(1, 0, []))
            .Should().ContainSingle(f => f.Code == "INCOMPLETE_ASSESSMENT");
        var result = service.Assess(["a", "b"],
        [
            valid with { Operational = false, EvidenceDigest = "invalid", Findings = ["failure"] },
            valid,
            Probe("unexpected")
        ]);
        result.Complete.Should().BeFalse();
        result.Issues.Select(i => i.Code).Should().BeEquivalentTo(
            ["NON_OPERATIONAL", "INVALID_DIGEST", "PROBE_FINDINGS", "DUPLICATE_PROBE",
             "UNEXPECTED_PROBE", "MISSING_PROBE"]);
        service.Invoking(s => s.Assess(["a", "a"], []))
            .Should().Throw<ArgumentException>();
    }

    [Fact]
    public async Task Sweep_limits_parallel_probes_to_five_and_collects_all_results()
    {
        var tracker = new ProbeTracker();
        var capabilities = Enumerable.Range(0, 12)
            .Select(i => (IOmegaCapabilityService)new ControlledCapability($"cap-{i:D2}", tracker))
            .ToArray();

        var sweep = new Omega111Service().SweepAsync(capabilities);
        try
        {
            await tracker.FiveStarted.Task.WaitAsync(TimeSpan.FromSeconds(10));
            tracker.Peak.Should().Be(5);
        }
        finally
        {
            tracker.Release.TrySetResult();
        }

        var result = await sweep;
        result.Complete.Should().BeTrue();
        result.ExpectedCount.Should().Be(12);
        result.ReceivedCount.Should().Be(12);
        tracker.Peak.Should().Be(5);
    }

    [Fact]
    public async Task Sweep_surfaces_failed_probes_and_cancellation()
    {
        var service = new Omega111Service();
        var result = await service.SweepAsync([new FailingCapability()]);
        result.Complete.Should().BeFalse();
        result.Issues.Should().Contain(i => i.Code == "NON_OPERATIONAL" && i.CapabilityId == "failure");
        var findings = new Omega111SentinelSupremeService().Find(result);
        findings.Should().Contain(f => f.Code == "NON_OPERATIONAL" && f.CapabilityId == "failure");

        using var cts = new CancellationTokenSource();
        cts.Cancel();
        await service.Invoking(s => s.SweepAsync([new FailingCapability()], cts.Token))
            .Should().ThrowAsync<OperationCanceledException>();
    }

    [Fact]
    public async Task Sweep_cancels_running_and_waiting_probes()
    {
        var tracker = new ProbeTracker();
        var capabilities = Enumerable.Range(0, 8)
            .Select(i => (IOmegaCapabilityService)new ControlledCapability($"cap-{i:D2}", tracker))
            .ToArray();
        using var cts = new CancellationTokenSource();
        var sweep = new Omega111Service().SweepAsync(capabilities, cts.Token);
        try
        {
            await tracker.FiveStarted.Task.WaitAsync(TimeSpan.FromSeconds(10));
            cts.Cancel();
            await sweep.Invoking(async task => await task)
                .Should().ThrowAsync<OperationCanceledException>();
        }
        finally
        {
            tracker.Release.TrySetResult();
        }
    }

    private static OmegaCapabilityProbe Probe(string id) =>
        new(id, true, new Dictionary<string, string>(), [], OmegaProbeDigest.Of([id]));

    private sealed class ProbeTracker
    {
        private readonly object _lock = new();
        private int _active;
        public int Peak { get; private set; }
        public TaskCompletionSource FiveStarted { get; } = new(TaskCreationOptions.RunContinuationsAsynchronously);
        public TaskCompletionSource Release { get; } = new(TaskCreationOptions.RunContinuationsAsynchronously);

        public void Enter()
        {
            lock (_lock)
            {
                _active++;
                Peak = Math.Max(Peak, _active);
                if (_active == 5)
                    FiveStarted.TrySetResult();
            }
        }

        public void Exit()
        {
            lock (_lock)
                _active--;
        }
    }

    private sealed class ControlledCapability(string id, ProbeTracker tracker) : IOmegaCapabilityService
    {
        public OmegaCapabilityDescriptor Descriptor { get; } =
            new(id, id, "test", [], new Dictionary<string, string>());

        public async Task<OmegaCapabilityProbe> ProbeAsync(CancellationToken cancellationToken = default)
        {
            tracker.Enter();
            try
            {
                await tracker.Release.Task.WaitAsync(cancellationToken);
                return Probe(id);
            }
            finally
            {
                tracker.Exit();
            }
        }
    }

    private sealed class FailingCapability : IOmegaCapabilityService
    {
        public OmegaCapabilityDescriptor Descriptor { get; } =
            new("failure", "failure", "test", [], new Dictionary<string, string>());
        public Task<OmegaCapabilityProbe> ProbeAsync(CancellationToken cancellationToken = default) =>
            throw new InvalidOperationException("probe failed");
    }
}
