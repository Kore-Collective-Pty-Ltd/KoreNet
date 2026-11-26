using System;
using System.Threading;
using System.Threading.Tasks;
using KoreNet.Common.Interfaces;
using KoreNet.TransactionGate.Holds;
using Microsoft.Extensions.Hosting;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;

namespace KoreNet.API.Services.Holds
{
    /// <summary>
    /// Periodic stale-hold cleanup sweep (stale_hold_cleanup.enabled): revalidates
    /// every active hold on <see cref="TransferHoldManagementOptions.SweepIntervalSeconds"/>
    /// cadence. Resolved internal holds auto-clear; unresolved holds are kept.
    /// Sweep failures are routed to the payment error topic — never silent.
    /// </summary>
    public sealed class TransferHoldSweepHostedService : BackgroundService
    {
        private const string ServiceName = "KoreNet.TransferHoldSweep";

        private readonly ITransferHoldManager _holdManager;
        private readonly IErrorEventBus _errorBus;
        private readonly TransferHoldManagementOptions _options;
        private readonly ILogger<TransferHoldSweepHostedService> _logger;

        public TransferHoldSweepHostedService(
            ITransferHoldManager holdManager,
            IErrorEventBus errorBus,
            IOptions<TransferHoldManagementOptions> options,
            ILogger<TransferHoldSweepHostedService> logger)
        {
            _holdManager = holdManager;
            _errorBus = errorBus;
            _options = options.Value;
            _logger = logger;
        }

        protected override async Task ExecuteAsync(CancellationToken stoppingToken)
        {
            var interval = TimeSpan.FromSeconds(Math.Max(15, _options.SweepIntervalSeconds));
            _logger.LogInformation(
                "Transfer hold sweep started — interval {Interval}, policy {PolicyId}",
                interval, _options.PolicyId);

            while (!stoppingToken.IsCancellationRequested)
            {
                try
                {
                    var outcomes = await _holdManager.CleanupStaleHoldsAsync(stoppingToken);
                    var cleared = 0;
                    var released = 0;
                    var kept = 0;
                    var stopped = 0;
                    foreach (var o in outcomes)
                    {
                        switch (o.Decision)
                        {
                            case HoldRevalidationDecision.ClearedAndResumed: cleared++; break;
                            case HoldRevalidationDecision.ReleasedAndResumed: released++; break;
                            case HoldRevalidationDecision.Stopped: stopped++; break;
                            default: kept++; break;
                        }
                    }

                    if (outcomes.Count > 0)
                    {
                        _logger.LogInformation(
                            "Hold sweep: {Cleared} cleared, {Released} released, {Stopped} stopped, {Kept} kept",
                            cleared, released, stopped, kept);
                    }
                }
                catch (OperationCanceledException) when (stoppingToken.IsCancellationRequested)
                {
                    break;
                }
                catch (Exception ex)
                {
                    // silent_failure: false — a broken sweep is itself an error event.
                    _logger.LogError(ex, "Transfer hold sweep failed");
                    try
                    {
                        await _errorBus.PublishErrorAsync(
                            ErrorEvent.FromException(ex, ServiceName, "CleanupStaleHolds"), stoppingToken);
                    }
                    catch (Exception publishEx)
                    {
                        _logger.LogCritical(publishEx, "Failed to publish sweep failure to the error bus");
                    }
                }

                try
                {
                    await Task.Delay(interval, stoppingToken);
                }
                catch (OperationCanceledException) when (stoppingToken.IsCancellationRequested)
                {
                    break;
                }
            }
        }
    }
}
