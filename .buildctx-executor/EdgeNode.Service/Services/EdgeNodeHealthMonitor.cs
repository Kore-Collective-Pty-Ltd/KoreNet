using System.Diagnostics;
using KoreNet.EdgeNode.Configuration;
using KoreNet.EdgeNode.Models;
using Microsoft.Extensions.Diagnostics.HealthChecks;
using Microsoft.Extensions.Options;

namespace KoreNet.EdgeNode.Services;

public interface IEdgeNodeHealthMonitor
{
    NodeMetrics GetCurrentMetrics();
    EdgeNodeStatus GetFullStatus();
}

public sealed class EdgeNodeHealthMonitor : IEdgeNodeHealthMonitor
{
    private readonly BankConfiguration _bank;
    private readonly IComplianceEngine _compliance;
    private readonly ITransactionRelay _transactionRelay;
    private readonly ICentralClusterClient _centralCluster;
    private readonly ILogger<EdgeNodeHealthMonitor> _logger;

    public EdgeNodeHealthMonitor(
        IOptions<BankConfiguration> bank,
        IComplianceEngine compliance,
        ITransactionRelay transactionRelay,
        ICentralClusterClient centralCluster,
        ILogger<EdgeNodeHealthMonitor> logger)
    {
        _bank = bank.Value;
        _compliance = compliance;
        _transactionRelay = transactionRelay;
        _centralCluster = centralCluster;
        _logger = logger;
    }

    public NodeMetrics GetCurrentMetrics()
    {
        var process = Process.GetCurrentProcess();
        var relayMetrics = _transactionRelay.GetMetrics();

        return new NodeMetrics
        {
            CpuUsagePercent = process.TotalProcessorTime.TotalMilliseconds /
                              (Environment.ProcessorCount * (DateTimeOffset.UtcNow - process.StartTime).TotalMilliseconds) * 100,
            MemoryUsagePercent = (double)process.WorkingSet64 / (Environment.SystemPageSize * 1024.0) * 100,
            TransactionsProcessed = relayMetrics.TotalRelayed,
            TransactionsFailed = relayMetrics.TotalFailed,
            AverageLatencyMs = relayMetrics.AverageLatencyMs,
            CurrentTps = relayMetrics.CurrentTps,
            CollectedAt = DateTimeOffset.UtcNow
        };
    }

    public EdgeNodeStatus GetFullStatus()
    {
        return new EdgeNodeStatus
        {
            NodeId = $"edge-{_bank.Code.ToLowerInvariant()}",
            BankCode = _bank.Code,
            BankName = _bank.Name,
            Region = "southafricanorth",
            Status = "OBSERVATION_ONLY",
            LastHeartbeat = DateTimeOffset.UnixEpoch,
            Tunnel = new TunnelStatus
            {
                Type = "none",
                Connected = false,
                LatencyMs = 0,
                LastHandshake = DateTimeOffset.UnixEpoch,
                BytesSent = 0,
                BytesReceived = 0
            },
            Metrics = GetCurrentMetrics(),
            Compliance = _compliance.GetCurrentStatus()
        };
    }
}

public sealed class EdgeNodeHealthCheck : IHealthCheck
{
    private readonly IEdgeNodeHealthMonitor _monitor;

    public EdgeNodeHealthCheck(IEdgeNodeHealthMonitor monitor) => _monitor = monitor;

    public Task<HealthCheckResult> CheckHealthAsync(
        HealthCheckContext context, CancellationToken cancellationToken = default)
    {
        var status = _monitor.GetFullStatus();
        return Task.FromResult(status.Status == "OBSERVATION_ONLY"
            ? HealthCheckResult.Healthy($"Edge observer {status.NodeId} is observation-only")
            : HealthCheckResult.Unhealthy($"Edge node {status.NodeId}: {status.Status}"));
    }
}

public sealed class CentralClusterHealthCheck : IHealthCheck
{
    private readonly ICentralClusterClient _client;

    public CentralClusterHealthCheck(ICentralClusterClient client) => _client = client;

    public async Task<HealthCheckResult> CheckHealthAsync(
        HealthCheckContext context, CancellationToken cancellationToken = default)
    {
        var connected = await _client.CheckConnectivityAsync();
        return connected
            ? HealthCheckResult.Healthy("Central cluster reachable")
            : HealthCheckResult.Unhealthy("Central cluster unreachable");
    }
}

public sealed class DatabaseHealthCheck : IHealthCheck
{
    private readonly IPostgresConnectionFactory _connectionFactory;

    public DatabaseHealthCheck(IPostgresConnectionFactory connectionFactory) =>
        _connectionFactory = connectionFactory;

    public async Task<HealthCheckResult> CheckHealthAsync(
        HealthCheckContext context, CancellationToken cancellationToken = default)
    {
        try
        {
            await using var connection = await _connectionFactory.OpenAsync(cancellationToken);
            await using var command = connection.CreateCommand();
            command.CommandText = "SELECT 1";
            await command.ExecuteScalarAsync(cancellationToken);
            return HealthCheckResult.Healthy(
                "Azure PostgreSQL Entra authentication and connectivity verified");
        }
        catch (PostgresConfigurationException ex)
        {
            return HealthCheckResult.Unhealthy(ex.Message);
        }
        catch (Exception ex)
        {
            return HealthCheckResult.Unhealthy(
                "Azure PostgreSQL connectivity failed", ex);
        }
    }
}
