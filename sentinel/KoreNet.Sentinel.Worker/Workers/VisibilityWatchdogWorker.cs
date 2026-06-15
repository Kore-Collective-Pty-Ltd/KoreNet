using Microsoft.Extensions.Options;
using KoreNet.Sentinel.Worker.Services;

namespace KoreNet.Sentinel.Worker.Workers;

/// <summary>
/// Background worker that runs the visibility watchdog escalation loop.
/// Checks every minute for payments due for escalation.
/// </summary>
public class VisibilityWatchdogWorker : BackgroundService
{
    private readonly IServiceProvider _serviceProvider;
    private readonly VisibilityWatchdogOptions _options;
    private readonly ILogger<VisibilityWatchdogWorker> _logger;

    public VisibilityWatchdogWorker(
        IServiceProvider serviceProvider,
        IOptions<VisibilityWatchdogOptions> options,
        ILogger<VisibilityWatchdogWorker> logger)
    {
        _serviceProvider = serviceProvider;
        _options = options.Value;
        _logger = logger;
    }

    protected override async Task ExecuteAsync(CancellationToken stoppingToken)
    {
        _logger.LogInformation(
            "VisibilityWatchdogWorker starting with interval {Interval}s, enabled: {Enabled}",
            _options.CheckIntervalSeconds, _options.Enabled);

        if (!_options.Enabled)
        {
            _logger.LogWarning("Visibility watchdog is disabled. Worker will not check for escalations.");
            return;
        }

        while (!stoppingToken.IsCancellationRequested)
        {
            try
            {
                await CheckForEscalationsAsync(stoppingToken);
            }
            catch (OperationCanceledException)
            {
                break;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error in visibility watchdog loop");
            }

            await Task.Delay(TimeSpan.FromSeconds(_options.CheckIntervalSeconds), stoppingToken);
        }

        _logger.LogInformation("VisibilityWatchdogWorker stopped");
    }

    private async Task CheckForEscalationsAsync(CancellationToken cancellationToken)
    {
        _logger.LogDebug("Checking for visibility escalations...");

        using var scope = _serviceProvider.CreateScope();
        var watchdogService = scope.ServiceProvider.GetRequiredService<IVisibilityWatchdogService>();

        try
        {
            var paymentsDue = await watchdogService.GetPaymentsDueForEscalationAsync(_options.MaxPaymentsPerBatch);

            if (paymentsDue.Count == 0)
            {
                _logger.LogDebug("No payments due for escalation");
                return;
            }

            _logger.LogInformation("Found {Count} payments due for escalation", paymentsDue.Count);

            foreach (var payment in paymentsDue)
            {
                if (cancellationToken.IsCancellationRequested)
                    break;

                try
                {
                    var result = await watchdogService.ExecuteEscalationAsync(payment);

                    if (!result.Success)
                    {
                        _logger.LogWarning(
                            "Escalation failed for KoreId {KoreId}: {Error}",
                            payment.KoreId, result.Error);
                    }
                }
                catch (Exception ex)
                {
                    _logger.LogError(ex, "Error processing escalation for KoreId {KoreId}", payment.KoreId);
                }
            }
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error checking for visibility escalations");
        }
    }
}

/// <summary>
/// Configuration options for the visibility watchdog worker.
/// </summary>
public class VisibilityWatchdogOptions
{
    /// <summary>
    /// Enable or disable the visibility watchdog worker.
    /// </summary>
    public bool Enabled { get; set; } = true;

    /// <summary>
    /// Interval in seconds between escalation checks (default: 60 = 1 minute).
    /// </summary>
    public int CheckIntervalSeconds { get; set; } = 60;

    /// <summary>
    /// Maximum number of payments to process per batch.
    /// </summary>
    public int MaxPaymentsPerBatch { get; set; } = 100;
}
