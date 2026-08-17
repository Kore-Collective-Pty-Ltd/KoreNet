using Common.Fabric.Audit;
using Common.Fabric.Logging;
using Microsoft.Extensions.Logging;
using KoreNet.Messaging.Abstractions;
using KoreNet.Messaging.Models;
using Microsoft.Extensions.Options;

namespace MicrosoftFabric.Integration.Module.Services;

public class MicrosoftFabricIntegrationService : IMicrosoftFabricIntegrationService
{
    private readonly ILogger<MicrosoftFabricIntegrationService> _logger;
    private readonly IAuditTrail _auditTrail;
    private readonly IStructuredLogger _structuredLogger;
    private static readonly HashSet<string> RunnableItemTypes = new(StringComparer.OrdinalIgnoreCase)
    {
        "DataPipeline", "Notebook", "SparkJobDefinition", "Dataflow"
    };
    private readonly IMicrosoftFabricApiClient _fabricClient;
    private readonly IServiceProvider _serviceProvider;
    private readonly MicrosoftFabricOptions _options;

    public MicrosoftFabricIntegrationService(
        ILogger<MicrosoftFabricIntegrationService> logger,
        IAuditTrail auditTrail,
        IStructuredLogger structuredLogger,
        IMicrosoftFabricApiClient fabricClient,
        IServiceProvider serviceProvider,
        IOptions<MicrosoftFabricOptions> options)
    {
        _logger = logger;
        _auditTrail = auditTrail;
        _structuredLogger = structuredLogger;
        _fabricClient = fabricClient;
        _serviceProvider = serviceProvider;
        _options = options.Value;
    }

    public async Task<ServiceResult> ProcessAsync(ServiceRequest request, CancellationToken cancellationToken = default)
    {
        await _structuredLogger.LogAsync("MicrosoftFabric.Integration.ProcessAsync", new { request.Operation }, LogLevel.Information);

        try
        {
            var data = request.Operation switch
            {
                "workspace.get" => new Dictionary<string, object>
                {
                    ["snapshot"] = await GetWorkspaceSnapshotAsync(cancellationToken)
                },
                "items.list" => new Dictionary<string, object>
                {
                    ["items"] = await _fabricClient.ListItemsAsync(GetOptionalString(request.Parameters, "type"), cancellationToken)
                },
                "item.get" => new Dictionary<string, object>
                {
                    ["item"] = await _fabricClient.GetItemAsync(GetRequiredString(request.Parameters, "itemId"), cancellationToken)
                },
                "jobs.list" => new Dictionary<string, object>
                {
                    ["jobs"] = await _fabricClient.ListJobInstancesAsync(GetRequiredString(request.Parameters, "itemId"), cancellationToken)
                },
                _ => throw new InvalidOperationException(
                    "Unsupported operation. Allowed read-only operations: workspace.get, items.list, item.get, jobs.list")
            };

            await _auditTrail.LogAsync("MicrosoftFabric.Integration.Operation", new { request.Operation, Success = true });
            return new ServiceResult(true, "Operation completed successfully", data);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error processing operation {Operation}", request.Operation);
            await _auditTrail.LogAsync("MicrosoftFabric.Integration.Error", new { request.Operation, Error = ex.Message });
            await PublishErrorAsync("MICROSOFT_FABRIC_OPERATION_FAILED", ex.Message, request.Operation, cancellationToken);
            return new ServiceResult(false, ex.Message, new Dictionary<string, object>());
        }
    }

    public async Task<FabricWorkspaceSnapshot> GetWorkspaceSnapshotAsync(CancellationToken cancellationToken = default)
    {
        var workspace = await _fabricClient.GetWorkspaceAsync(cancellationToken);
        var items = await _fabricClient.ListItemsAsync(cancellationToken: cancellationToken);
        if (!string.Equals(workspace.CapacityId, _options.CapacityId, StringComparison.OrdinalIgnoreCase))
        {
            throw new InvalidOperationException("Microsoft Fabric workspace capacity binding does not match configuration");
        }
        if (!string.Equals(workspace.CapacityAssignmentProgress, "Completed", StringComparison.OrdinalIgnoreCase))
        {
            throw new InvalidOperationException(
                $"Microsoft Fabric capacity assignment is {workspace.CapacityAssignmentProgress ?? "unknown"}, not Completed");
        }
        var capacity = new FabricCapacity(
            _options.CapacityId,
            _options.CapacityId,
            string.Empty,
            workspace.CapacityRegion ?? string.Empty,
            "Active");
        if (!string.Equals(workspace.DisplayName, _options.ExpectedWorkspaceName, StringComparison.Ordinal))
        {
            throw new InvalidOperationException("Microsoft Fabric workspace name does not match configuration");
        }
        if (!items.Any(item => item.Id == _options.LakehouseId && item.Type == "Lakehouse"))
        {
            throw new InvalidOperationException("Configured Microsoft Fabric Lakehouse is missing");
        }
        if (!items.Any(item => item.Id == _options.SqlEndpointId && item.Type == "SQLEndpoint"))
        {
            throw new InvalidOperationException("Configured Microsoft Fabric SQL endpoint is missing");
        }

        var runningJobs = 0;
        foreach (var item in items.Where(item => RunnableItemTypes.Contains(item.Type)))
        {
            var jobs = await _fabricClient.ListJobInstancesAsync(item.Id, cancellationToken);
            runningJobs += jobs.Count(job =>
                string.Equals(job.Status, "InProgress", StringComparison.OrdinalIgnoreCase)
                || string.Equals(job.Status, "NotStarted", StringComparison.OrdinalIgnoreCase));
        }
        return new FabricWorkspaceSnapshot(workspace, capacity, items, runningJobs, DateTime.UtcNow);
    }

    public async Task<HealthCheckResult> GetHealthAsync()
    {
        try
        {
            var snapshot = await GetWorkspaceSnapshotAsync();
            return new HealthCheckResult(
                true, "8.0.0", DateTime.UtcNow, 1, snapshot.RunningJobs,
                snapshot.Workspace.Id, snapshot.Capacity.Id, snapshot.Capacity.State,
                snapshot.Items.Count, null);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Microsoft Fabric health check failed");
            await PublishErrorAsync("MICROSOFT_FABRIC_HEALTH_FAILED", ex.Message, "health", CancellationToken.None);
            return new HealthCheckResult(false, "8.0.0", DateTime.UtcNow, 0, 0, null, null, null, 0, ex.Message);
        }
    }

    private async Task PublishErrorAsync(string code, string message, string operation, CancellationToken cancellationToken)
    {
        try
        {
            var correlationId = Guid.NewGuid().ToString();
            await _serviceProvider.GetRequiredService<IEventPublisher>().PublishAsync(
                "korenet-infrastructure-errors",
                new KoreNetEvent
                {
                    EventType = "microsoftfabric.error",
                    Topic = "korenet-infrastructure-errors",
                    CorrelationId = correlationId,
                    Source = "MicrosoftFabric.Integration.Module",
                    Timestamp = DateTime.UtcNow,
                    Payload = new { code, severity = "HIGH", message, operation }
                },
                cancellationToken);
        }
        catch (Exception publishError)
        {
            _logger.LogCritical(publishError, "Failed to publish Microsoft Fabric error {Code}", code);
        }
    }

    private static string GetRequiredString(IReadOnlyDictionary<string, object> parameters, string name)
    {
        var value = GetOptionalString(parameters, name);
        return string.IsNullOrWhiteSpace(value)
            ? throw new ArgumentException($"{name} is required", name)
            : value;
    }

    private static string? GetOptionalString(IReadOnlyDictionary<string, object> parameters, string name)
    {
        return parameters.TryGetValue(name, out var value) ? value?.ToString() : null;
    }
}
