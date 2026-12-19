using KoreNet.EdgeNode.Configuration;
using KoreNet.EdgeNode.Models;
using Microsoft.Extensions.Options;

namespace KoreNet.EdgeNode.Services;

public sealed class HeartbeatService : BackgroundService
{
    private readonly ICentralClusterClient _centralCluster;
    private readonly IComplianceEngine _compliance;
    private readonly IEdgeNodeHealthMonitor _healthMonitor;
    private readonly BankConfiguration _bank;
    private readonly CentralClusterConfig _clusterConfig;
    private readonly ILogger<HeartbeatService> _logger;

    public HeartbeatService(
        ICentralClusterClient centralCluster,
        IComplianceEngine compliance,
        IEdgeNodeHealthMonitor healthMonitor,
        IOptions<BankConfiguration> bank,
        IOptions<EdgeNodeConfiguration> edgeConfig,
        ILogger<HeartbeatService> logger)
    {
        _centralCluster = centralCluster;
        _compliance = compliance;
        _healthMonitor = healthMonitor;
        _bank = bank.Value;
        _clusterConfig = edgeConfig.Value.CentralCluster;
        _logger = logger;
    }

    protected override async Task ExecuteAsync(CancellationToken stoppingToken)
    {
        _logger.LogInformation(
            "Heartbeat service started for edge-{BankCode}, interval={Interval}s",
            _bank.Code.ToLowerInvariant(), _clusterConfig.HeartbeatIntervalSeconds);

        while (!stoppingToken.IsCancellationRequested)
        {
            try
            {
                var heartbeat = new HeartbeatMessage
                {
                    NodeId = $"edge-{_bank.Code.ToLowerInvariant()}",
                    BankCode = _bank.Code,
                    Timestamp = DateTimeOffset.UtcNow,
                    Version = typeof(HeartbeatService).Assembly.GetName().Version?.ToString() ?? "1.0.0",
                    Metrics = _healthMonitor.GetCurrentMetrics(),
                    Compliance = _compliance.GetCurrentStatus()
                };

                await _centralCluster.SendHeartbeatAsync(heartbeat);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Heartbeat failed for edge-{BankCode}", _bank.Code.ToLowerInvariant());
            }

            await Task.Delay(
                TimeSpan.FromSeconds(_clusterConfig.HeartbeatIntervalSeconds),
                stoppingToken);
        }
    }
}

public sealed class ComplianceReportingService : BackgroundService
{
    private readonly IComplianceEngine _compliance;
    private readonly BankConfiguration _bank;
    private readonly ComplianceConfiguration _complianceConfig;
    private readonly ILogger<ComplianceReportingService> _logger;

    public ComplianceReportingService(
        IComplianceEngine compliance,
        IOptions<BankConfiguration> bank,
        IOptions<ComplianceConfiguration> complianceConfig,
        ILogger<ComplianceReportingService> logger)
    {
        _compliance = compliance;
        _bank = bank.Value;
        _complianceConfig = complianceConfig.Value;
        _logger = logger;
    }

    protected override async Task ExecuteAsync(CancellationToken stoppingToken)
    {
        if (!_complianceConfig.RealTimeReporting)
        {
            _logger.LogInformation("Real-time compliance reporting is disabled for {BankCode}", _bank.Code);
            return;
        }

        _logger.LogInformation("Compliance reporting service started for {BankCode}", _bank.Code);

        while (!stoppingToken.IsCancellationRequested)
        {
            try
            {
                await _compliance.SubmitRegulatoryReportAsync("DAILY_SUMMARY", new
                {
                    BankCode = _bank.Code,
                    ReportDate = DateTimeOffset.UtcNow,
                    Status = _compliance.GetCurrentStatus()
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Compliance report submission failed for {BankCode}", _bank.Code);
            }

            // Report daily
            await Task.Delay(TimeSpan.FromHours(24), stoppingToken);
        }
    }
}
