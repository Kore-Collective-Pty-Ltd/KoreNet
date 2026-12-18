using Microsoft.Extensions.Hosting;
using Microsoft.Extensions.Logging;
using Stp.Module.Models;

namespace Stp.Module.Services;

/// <summary>
/// Active reconciliation loop (handoff KORE-NO-INTERNAL-HOLDS-STP-FIX-001).
///
/// A transfer whose external outcome was indeterminate at submission time sits in
/// RECONCILING — an actively-reconciling disposition, never a manual hold. Without
/// this loop the synchronous resolution attempt at submission time would be the
/// only one ever made: connector pipelines run tens of seconds to minutes, so
/// first-pass evidence is almost always inconclusive and the transfer would never
/// move again. This monitor re-drives evidence resolution for every RECONCILING
/// transfer on an interval:
///
///   - provider/UETR/ledger evidence resolved SETTLED  → forward machine completes
///     (USETTLE posting, reconciliation, FINAL) with the resolution evidence —
///     the instruction is NEVER resubmitted
///   - authenticated provider failure evidence          → deterministic terminal exception
///   - evidence still inconclusive                      → remains RECONCILING, next pass
///
/// Per-transfer failures are isolated: one poisoned record never stalls the scan.
/// </summary>
public sealed class ReconciliationMonitor : BackgroundService
{
    private readonly IStpStore _store;
    private readonly StpOrchestrator _orchestrator;
    private readonly ILogger<ReconciliationMonitor> _logger;
    private readonly TimeSpan _interval;
    private readonly int _batchSize;

    public ReconciliationMonitor(
        IStpStore store,
        StpOrchestrator orchestrator,
        ILogger<ReconciliationMonitor> logger,
        Microsoft.Extensions.Configuration.IConfiguration? configuration = null)
    {
        _store = store;
        _orchestrator = orchestrator;
        _logger = logger;
        var seconds = 60;
        if (configuration is not null &&
            int.TryParse(configuration["Stp:Reconciliation:IntervalSeconds"], out var configured) &&
            configured is >= 5 and <= 3600)
            seconds = configured;
        _interval = TimeSpan.FromSeconds(seconds);
        _batchSize = configuration is not null &&
            int.TryParse(configuration["Stp:Reconciliation:BatchSize"], out var batch) &&
            batch is >= 1 and <= 500
                ? batch
                : 100;
    }

    protected override async Task ExecuteAsync(CancellationToken stoppingToken)
    {
        // Small startup delay — let persistence warm before the first scan.
        try { await Task.Delay(TimeSpan.FromSeconds(15), stoppingToken); }
        catch (OperationCanceledException) { return; }

        using var timer = new PeriodicTimer(_interval);
        while (!stoppingToken.IsCancellationRequested)
        {
            try
            {
                await ScanAsync(stoppingToken);
            }
            catch (OperationCanceledException) when (stoppingToken.IsCancellationRequested)
            {
                return;
            }
            catch (Exception ex)
            {
                // The scan itself faulting (store unreachable etc.) must never kill
                // the loop — reconciliation is the spec's liveness guarantee.
                _logger.LogWarning(ex, "reconciliation scan faulted — retrying next interval");
            }

            try
            {
                if (!await timer.WaitForNextTickAsync(stoppingToken))
                    return;
            }
            catch (OperationCanceledException)
            {
                return;
            }
        }
    }

    private async Task ScanAsync(CancellationToken ct)
    {
        var ids = await _store.ListByStateAsync(StpExceptionStates.RECONCILING, _batchSize, ct);
        if (ids.Count == 0)
            return;

        _logger.LogInformation("reconciliation scan: {Count} transfer(s) in RECONCILING", ids.Count);
        foreach (var paymentId in ids)
        {
            ct.ThrowIfCancellationRequested();
            try
            {
                var before = (await _store.GetByPaymentIdAsync(paymentId, ct))?.State;
                await _orchestrator.ResumeReconcilingAsync(paymentId, ct);
                var after = (await _store.GetByPaymentIdAsync(paymentId, ct))?.State;
                if (!string.Equals(before, after, StringComparison.Ordinal))
                    _logger.LogInformation(
                        "reconciliation resolved {PaymentId}: {Before} → {After}", paymentId, before, after);
            }
            catch (OperationCanceledException) when (ct.IsCancellationRequested)
            {
                throw;
            }
            catch (Exception ex)
            {
                // Isolated: log and continue the scan. The transfer remains in
                // RECONCILING — resolution retried next interval.
                _logger.LogWarning(ex, "reconciliation resume faulted for {PaymentId}", paymentId);
            }
        }
    }
}
