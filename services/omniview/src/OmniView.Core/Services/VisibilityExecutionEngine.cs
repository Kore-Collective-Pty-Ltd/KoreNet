using Microsoft.Extensions.Logging;
using OmniView.Core.Connectors;
using OmniView.Core.Models;

namespace OmniView.Core.Services;

/// <summary>
/// Executes visibility repair actions by routing to appropriate connectors
/// and updating record statuses based on results.
/// </summary>
public sealed class VisibilityExecutionEngine : IVisibilityExecutionEngine
{
    private readonly IVisibilityService _visibilityService;
    private readonly IVisibilityConnectorRegistry _connectorRegistry;
    private readonly ILogger<VisibilityExecutionEngine> _logger;

    public VisibilityExecutionEngine(
        IVisibilityService visibilityService,
        IVisibilityConnectorRegistry connectorRegistry,
        ILogger<VisibilityExecutionEngine> logger)
    {
        _visibilityService = visibilityService;
        _connectorRegistry = connectorRegistry;
        _logger = logger;
    }

    public async Task<ExecutionSummary> ExecuteAllAsync(CancellationToken ct = default)
    {
        _logger.LogInformation("Starting execution of all visibility gaps");

        var gaps = await _visibilityService.FindGapsAsync(ct);
        return await ExecuteRecordsAsync(gaps, ct);
    }

    public async Task<ExecutionSummary> ExecuteByIdsAsync(IEnumerable<Guid> recordIds, CancellationToken ct = default)
    {
        var idSet = recordIds.ToHashSet();
        _logger.LogInformation("Starting execution for {Count} specific record IDs", idSet.Count);

        var allRecords = await _visibilityService.GetRecentAsync(1000, ct);
        var targetRecords = allRecords.Where(r => idSet.Contains(r.Id)).ToList();

        if (targetRecords.Count < idSet.Count)
        {
            _logger.LogWarning(
                "Only found {Found} of {Requested} requested records",
                targetRecords.Count, idSet.Count);
        }

        return await ExecuteRecordsAsync(targetRecords, ct);
    }

    public async Task<RecordExecutionResult> ExecuteSingleAsync(VisibilityRecord record, CancellationToken ct = default)
    {
        var connector = _connectorRegistry.Resolve(record);

        if (connector is null)
        {
            _logger.LogWarning(
                "No connector available for record {RecordId}",
                record.Id);

            return new RecordExecutionResult
            {
                RecordId = record.Id,
                BankName = record.BankName,
                Success = false,
                Message = "No connector available",
                NewStatus = record.Status
            };
        }

        _logger.LogInformation(
            "Executing connector {ConnectorName} for record {RecordId} (bank: {BankName})",
            connector.Name, record.Id, record.BankName);

        var result = await connector.ExecuteAsync(record, ct);

        // Update record status based on result
        var newStatus = result.Success ? "Visible" : "Error";
        record.Status = newStatus;

        if (!result.Success)
        {
            record.ErrorCode = "CONNECTOR_FAILURE";
            record.ErrorDescription = result.Message;
        }
        else
        {
            record.ErrorCode = null;
            record.ErrorDescription = null;
        }

        await _visibilityService.AddOrUpdateAsync(record, ct);

        _logger.LogInformation(
            "Record {RecordId} updated to status {Status} after connector execution",
            record.Id, newStatus);

        return new RecordExecutionResult
        {
            RecordId = record.Id,
            BankName = record.BankName,
            Success = result.Success,
            Message = result.Message,
            ExternalRef = result.ExternalRef,
            ConnectorUsed = connector.Name,
            NewStatus = newStatus
        };
    }

    private async Task<ExecutionSummary> ExecuteRecordsAsync(
        IEnumerable<VisibilityRecord> records,
        CancellationToken ct)
    {
        var summary = new ExecutionSummary();
        var recordList = records.ToList();

        summary.TotalAttempted = recordList.Count;

        foreach (var record in recordList)
        {
            if (ct.IsCancellationRequested)
            {
                _logger.LogWarning("Execution cancelled");
                break;
            }

            try
            {
                var result = await ExecuteSingleAsync(record, ct);
                summary.Results.Add(result);

                if (result.Success)
                    summary.Succeeded++;
                else
                    summary.Failed++;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex,
                    "Unexpected error executing repair for record {RecordId}",
                    record.Id);

                summary.Results.Add(new RecordExecutionResult
                {
                    RecordId = record.Id,
                    BankName = record.BankName,
                    Success = false,
                    Message = $"Unexpected error: {ex.Message}"
                });
                summary.Failed++;
            }
        }

        _logger.LogInformation(
            "Execution complete: {Succeeded} succeeded, {Failed} failed out of {Total}",
            summary.Succeeded, summary.Failed, summary.TotalAttempted);

        return summary;
    }
}
