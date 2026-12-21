namespace UmbrellaSnapshotter;

public sealed class SnapshotWorker(
    SnapshotOrchestrator orchestrator,
    IConfiguration configuration,
    ILogger<SnapshotWorker> logger) : BackgroundService
{
    protected override async Task ExecuteAsync(CancellationToken stoppingToken)
    {
        var intervalSeconds = ConfigurationHelper.PositiveInt(configuration, "SNAPSHOT_INTERVAL_SECONDS",
            ConfigurationHelper.PositiveInt(configuration, "UMBRELLA_DASHBOARD_SNAPSHOT_INTERVAL_SECONDS", 300, 30, 86400), 30, 86400);

        while (!stoppingToken.IsCancellationRequested)
        {
            var started = DateTimeOffset.UtcNow;
            var result = await orchestrator.ExecuteAsync("continuous", stoppingToken);
            if (!result.Successful)
                logger.LogError("Umbrella snapshot cycle failed without terminating the service; retrying at the next interval. errorType={ErrorType}",
                    result.Error?.Split(':', 2)[0]);

            var elapsed = DateTimeOffset.UtcNow - started;
            var delay = TimeSpan.FromSeconds(intervalSeconds) - elapsed;
            if (delay < TimeSpan.FromSeconds(1)) delay = TimeSpan.FromSeconds(1);
            await Task.Delay(delay, stoppingToken);
        }
    }
}
