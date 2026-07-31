using KoreOps.PNR.Module.Services;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging.Abstractions;
using Xunit;

namespace KoreOps.PNR.Module.Tests;

public sealed class PnrGoLiveBootstrapHostedServiceTests
{
    [Fact]
    public async Task StartAsync_reconciles_persisted_armed_state_to_crm()
    {
        var correlationId = Guid.NewGuid();
        var state = new PnrGoLiveStateStore(new SnapshotPersistence(new()
        {
            GoLiveArmed = true,
            GoLiveArmedBy = "Bryan Maiden",
            GoLiveArmedAtUtc = DateTime.UtcNow,
            LastCorrelationId = correlationId
        }));
        var crm = new RecordingCrmClient(configured: true);

        await CreateService(state, crm).StartAsync(CancellationToken.None);

        Assert.Equal("ARMED", crm.Status);
        Assert.Equal(correlationId, crm.CorrelationId);
        Assert.Equal(1, crm.Calls);
    }

    [Fact]
    public async Task StartAsync_prioritizes_kill_switch_state()
    {
        var state = new PnrGoLiveStateStore(new SnapshotPersistence(new()
        {
            GoLiveArmed = true,
            KillSwitchArmed = true,
            LastCorrelationId = Guid.NewGuid()
        }));
        var crm = new RecordingCrmClient(configured: true);

        await CreateService(state, crm).StartAsync(CancellationToken.None);

        Assert.Equal("KILL_SWITCH_ARMED", crm.Status);
    }

    [Fact]
    public async Task StartAsync_does_not_call_unconfigured_crm()
    {
        var state = new PnrGoLiveStateStore();
        var crm = new RecordingCrmClient(configured: false);

        await CreateService(state, crm).StartAsync(CancellationToken.None);

        Assert.Equal(0, crm.Calls);
    }

    private static PnrGoLiveBootstrapHostedService CreateService(
        IPnrGoLiveStateStore state,
        IPnrCrmGoLiveAnchoringClient crm)
        => new(
            state,
            crm,
            new ConfigurationBuilder().Build(),
            NullLogger<PnrGoLiveBootstrapHostedService>.Instance);

    private sealed class RecordingCrmClient(bool configured) : IPnrCrmGoLiveAnchoringClient
    {
        public bool IsConfigured => configured;
        public int Calls { get; private set; }
        public string? Status { get; private set; }
        public Guid CorrelationId { get; private set; }

        public Task<bool> SetGoLiveStatusAsync(
            string status,
            Guid correlationId,
            object? metadata = null,
            CancellationToken ct = default)
        {
            Calls++;
            Status = status;
            CorrelationId = correlationId;
            return Task.FromResult(true);
        }
    }

    private sealed class SnapshotPersistence(PnrGoLiveStateSnapshot snapshot) : IPnrGoLiveStatePersistence
    {
        public bool IsDurable => true;
        public long Version => 1;
        public PnrGoLiveStateSnapshot? Load() => snapshot;
        public void Save(PnrGoLiveStateSnapshot value) { }
    }
}