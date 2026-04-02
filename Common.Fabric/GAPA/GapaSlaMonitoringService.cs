using System;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Hosting;
using Microsoft.Extensions.Logging;

namespace Common.Fabric.GAPA
{
    /// <summary>
    /// GAPA SLA Monitoring Background Service
    /// Periodically invokes LocalPostingExecutionTracker.RunSlaMonitoringCycleAsync
    /// to detect and escalate overdue posting executions.
    /// Interval is configurable via GAPA_SLA_MONITOR_INTERVAL_SECONDS (default: 60s).
    /// Version: 777.7.7
    /// </summary>
    public class GapaSlaMonitoringService : BackgroundService
    {
        private readonly IServiceScopeFactory _scopeFactory;
        private readonly ILogger<GapaSlaMonitoringService> _logger;
        private readonly TimeSpan _monitorInterval;

        public GapaSlaMonitoringService(
            IServiceScopeFactory scopeFactory,
            ILogger<GapaSlaMonitoringService> logger,
            IConfiguration configuration)
        {
            _scopeFactory = scopeFactory;
            _logger = logger;

            var intervalSeconds = configuration.GetValue<int>("GAPA_SLA_MONITOR_INTERVAL_SECONDS", 60);
            _monitorInterval = TimeSpan.FromSeconds(intervalSeconds);
        }

        protected override async Task ExecuteAsync(CancellationToken stoppingToken)
        {
            _logger.LogInformation("GAPA SLA Monitoring Service started. Interval: {Interval}s", _monitorInterval.TotalSeconds);

            while (!stoppingToken.IsCancellationRequested)
            {
                try
                {
                    await Task.Delay(_monitorInterval, stoppingToken);

                    using var scope = _scopeFactory.CreateScope();

                    var tracker = scope.ServiceProvider
                        .GetRequiredService<ILocalPostingExecutionTracker>();

                    await tracker.RunSlaMonitoringCycleAsync(stoppingToken);

                    var executionService = scope.ServiceProvider
                        .GetRequiredService<IPostCertificateExecutionService>();

                    await executionService.CheckAndEscalateOverdueExecutionsAsync(stoppingToken);
                }
                catch (OperationCanceledException)
                {
                    // Stopping — exit cleanly
                    break;
                }
                catch (Exception ex)
                {
                    _logger.LogError(ex, "GAPA SLA Monitoring Service encountered an error. Will retry in {Interval}s.", _monitorInterval.TotalSeconds);
                }
            }

            _logger.LogInformation("GAPA SLA Monitoring Service stopped.");
        }
    }
}
