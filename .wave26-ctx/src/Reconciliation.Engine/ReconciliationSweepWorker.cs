using KoreNet.Reconciliation.Engine.Services;

namespace KoreNet.Reconciliation.Engine;

public sealed class ReconciliationSweepWorker : BackgroundService
{
    private readonly ReconciliationEngineService _svc;
    private readonly ILogger<ReconciliationSweepWorker> _log;
    private static readonly TimeSpan SweepInterval = TimeSpan.FromMinutes(30);
    private static readonly TimeSpan StaleThreshold = TimeSpan.FromHours(4);

    public ReconciliationSweepWorker(
        ReconciliationEngineService svc,
        ILogger<ReconciliationSweepWorker> log)
    {
        _svc = svc;
        _log = log;
    }

    protected override async Task ExecuteAsync(CancellationToken stoppingToken)
    {
        while (!stoppingToken.IsCancellationRequested)
        {
            try
            {
                await _svc.SweepUnmatchedAsync(StaleThreshold, stoppingToken);
            }
            catch (Exception ex) when (ex is not OperationCanceledException)
            {
                _log.LogError(ex, "Reconciliation sweep failed");
            }
            await Task.Delay(SweepInterval, stoppingToken);
        }
    }
}
