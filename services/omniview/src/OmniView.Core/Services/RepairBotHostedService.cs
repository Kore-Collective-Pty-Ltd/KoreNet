using System.Text.Json;
using Microsoft.Extensions.Hosting;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;
using OmniView.Core.Models;

namespace OmniView.Core.Services;

/// <summary>
/// Background service that periodically queries visibility gaps and creates repair batches.
/// Integrates with KRPT for publishing repair triggers.
/// </summary>
public sealed class RepairBotHostedService : BackgroundService
{
    private readonly IRepairBotService _repairBotService;
    private readonly IRepairBotKrptPublisher _krptPublisher;
    private readonly ILogger<RepairBotHostedService> _logger;
    private readonly RepairBotOptions _options;

    public RepairBotHostedService(
        IRepairBotService repairBotService,
        IRepairBotKrptPublisher krptPublisher,
        IOptions<RepairBotOptions> options,
        ILogger<RepairBotHostedService> logger)
    {
        _repairBotService = repairBotService;
        _krptPublisher = krptPublisher;
        _options = options.Value;
        _logger = logger;
    }

    protected override async Task ExecuteAsync(CancellationToken stoppingToken)
    {
        if (!_options.Enabled)
        {
            _logger.LogInformation("RepairBot is disabled. Set RepairBot:Enabled=true to enable.");
            return;
        }

        _logger.LogInformation(
            "RepairBot started. Interval: {IntervalSeconds}s, AutoCreateJobs: {AutoCreateJobs}, PublishKrpt: {PublishKrpt}",
            _options.IntervalSeconds,
            _options.AutoCreateJobs,
            _options.PublishKrptTriggers);

        var interval = TimeSpan.FromSeconds(_options.IntervalSeconds);

        while (!stoppingToken.IsCancellationRequested)
        {
            try
            {
                await ProcessRepairCycleAsync(stoppingToken);
            }
            catch (OperationCanceledException) when (stoppingToken.IsCancellationRequested)
            {
                break;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error during RepairBot cycle. Will retry after interval.");
            }

            try
            {
                await Task.Delay(interval, stoppingToken);
            }
            catch (OperationCanceledException)
            {
                break;
            }
        }

        _logger.LogInformation("RepairBot stopped.");
    }

    private async Task ProcessRepairCycleAsync(CancellationToken ct)
    {
        _logger.LogDebug("RepairBot: Starting repair cycle...");

        var batch = await _repairBotService.CreateBatchAsync(ct);

        if (batch.Actions.Count == 0)
        {
            _logger.LogDebug("RepairBot: No repair actions needed.");
            return;
        }

        _logger.LogInformation(
            "RepairBot: Created batch {BatchId} with {ActionCount} actions. Severity: Critical={Critical}, Warn={Warn}, Info={Info}",
            batch.Id,
            batch.Counts.TotalActions,
            batch.SeveritySummary.Critical,
            batch.SeveritySummary.Warn,
            batch.SeveritySummary.Info);

        if (_options.PublishKrptTriggers)
        {
            await PublishKrptTriggerAsync(batch, ct);
        }

        if (_options.AutoCreateJobs && ShouldCreateJob(batch))
        {
            var job = await _repairBotService.CreateJobFromBatchAsync(batch, ct);
            _logger.LogInformation(
                "RepairBot: Created job {JobId} from batch {BatchId} with status {Status}",
                job.Id,
                batch.Id,
                job.Status);
        }
    }

    private bool ShouldCreateJob(RepairBotBatch batch)
    {
        return _options.MinimumSeverityForJobs switch
        {
            "critical" => batch.SeveritySummary.Critical > 0,
            "warn" => batch.SeveritySummary.Critical > 0 || batch.SeveritySummary.Warn > 0,
            _ => batch.Actions.Count > 0
        };
    }

    private async Task PublishKrptTriggerAsync(RepairBotBatch batch, CancellationToken ct)
    {
        try
        {
            await _krptPublisher.PublishRepairBotBatchAsync(batch, ct);
            _logger.LogDebug("RepairBot: Published KRPT trigger for batch {BatchId}", batch.Id);
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "RepairBot: Failed to publish KRPT trigger for batch {BatchId}", batch.Id);
        }
    }
}
