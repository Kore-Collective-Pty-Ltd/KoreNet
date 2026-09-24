namespace KoreNet.Ops.Dashboard.Services;

using Azure.Messaging.ServiceBus.Administration;
using KoreNet.Ops.Dashboard.Models;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

public sealed class QueueHealthService
{
    private readonly ServiceBusAdministrationClient _adminClient;
    private readonly ILogger<QueueHealthService> _logger;

    private static readonly string[] MonitoredQueues =
    {
        "korenet-instructions",
        "korenet-uv-reconciliation",
        "korenet-escalations"
    };

    private const long DeadLetterThreshold = 100;

    public QueueHealthService(IConfiguration configuration, ILogger<QueueHealthService> logger)
    {
        var connectionString = configuration["ServiceBus:ConnectionString"]
            ?? throw new InvalidOperationException("ServiceBus:ConnectionString is required.");
        _adminClient = new ServiceBusAdministrationClient(connectionString);
        _logger = logger;
    }

    public async Task<List<QueueHealthStatus>> GetHealthAsync(CancellationToken ct = default)
    {
        var results = new List<QueueHealthStatus>();

        foreach (var queueName in MonitoredQueues)
        {
            try
            {
                var properties = await _adminClient.GetQueueRuntimePropertiesAsync(queueName, ct);
                var props = properties.Value;

                results.Add(new QueueHealthStatus
                {
                    QueueName = queueName,
                    ActiveMessageCount = props.ActiveMessageCount,
                    DeadLetterMessageCount = props.DeadLetterMessageCount,
                    IsHealthy = props.DeadLetterMessageCount < DeadLetterThreshold,
                    CheckedAt = DateTimeOffset.UtcNow
                });
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Failed to get health for queue {QueueName}", queueName);
                results.Add(new QueueHealthStatus
                {
                    QueueName = queueName,
                    ActiveMessageCount = -1,
                    DeadLetterMessageCount = -1,
                    IsHealthy = false,
                    CheckedAt = DateTimeOffset.UtcNow
                });
            }
        }

        return results;
    }
}
