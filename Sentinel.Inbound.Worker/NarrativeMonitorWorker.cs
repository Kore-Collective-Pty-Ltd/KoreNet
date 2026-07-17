using System;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Hosting;
using Microsoft.Extensions.Logging;
using Sentinel.Inbound.Module.Data;
using Sentinel.Inbound.Module.Models;
using Sentinel.Inbound.Module.Services;

namespace Sentinel.Inbound.Worker;

/// <summary>
/// Narrative Monitor Worker Service.
/// Periodically checks for narrative contradictions that require escalation.
/// Monitors incidents with high contradiction counts and triggers regulator pack generation.
/// </summary>
public class NarrativeMonitorWorker : BackgroundService
{
    private readonly ILogger<NarrativeMonitorWorker> _logger;
    private readonly IServiceProvider _serviceProvider;
    private readonly TimeSpan _checkInterval = TimeSpan.FromMinutes(5);

    public NarrativeMonitorWorker(
        ILogger<NarrativeMonitorWorker> logger,
        IServiceProvider serviceProvider)
    {
        _logger = logger;
        _serviceProvider = serviceProvider;
    }

    protected override async Task ExecuteAsync(CancellationToken stoppingToken)
    {
        _logger.LogInformation("Narrative Monitor Worker starting...");

        while (!stoppingToken.IsCancellationRequested)
        {
            try
            {
                await CheckNarrativeContradictionsAsync(stoppingToken);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error in Narrative Monitor Worker");
            }

            await Task.Delay(_checkInterval, stoppingToken);
        }
    }

    private async Task CheckNarrativeContradictionsAsync(CancellationToken stoppingToken)
    {
        using var scope = _serviceProvider.CreateScope();
        var dbContext = scope.ServiceProvider.GetRequiredService<SentinelInboundDbContext>();
        var escalationRouter = scope.ServiceProvider.GetRequiredService<IBankEscalationRouter>();
        var briefingGenerator = scope.ServiceProvider.GetRequiredService<IRegulatorBriefingGenerator>();
        var submissionService = scope.ServiceProvider.GetRequiredService<IAutoSubmissionHooksService>();

        var incidentsWithContradictions = await dbContext.Incidents
            .Where(i => i.ContradictionCount > 0 &&
                       !i.RegulatorPackReady &&
                       i.IsArmed)
            .Include(i => i.Escalations)
            .Take(50)
            .ToListAsync(stoppingToken);

        foreach (var incident in incidentsWithContradictions)
        {
            if (stoppingToken.IsCancellationRequested) break;

            var highConfidenceContradictions = await dbContext.NarrativeChanges
                .Where(nc => nc.IncidentId == incident.Id &&
                            (nc.ChangeType == NarrativeChangeType.Contradiction ||
                             nc.ChangeType == NarrativeChangeType.DenialAfterAcknowledge) &&
                            nc.ConfidenceScore >= 0.7 &&
                            !nc.TriggeredEscalation)
                .ToListAsync(stoppingToken);

            if (!highConfidenceContradictions.Any()) continue;

            try
            {
                _logger.LogWarning(
                    "HIGH CONFIDENCE CONTRADICTION: IncidentId={IncidentId}, Count={Count}",
                    incident.Id, highConfidenceContradictions.Count);

                foreach (var contradiction in highConfidenceContradictions)
                {
                    contradiction.TriggeredEscalation = true;
                }

                await dbContext.SaveChangesAsync(stoppingToken);

                if (incident.EscalationLevel < 2)
                {
                    var analysisResult = new NarrativeAnalysisResult
                    {
                        ChangeDetected = true,
                        ChangeType = highConfidenceContradictions.First().ChangeType,
                        ConfidenceScore = highConfidenceContradictions.Max(c => c.ConfidenceScore),
                        TriggerEscalation = true,
                        DetectedPatterns = highConfidenceContradictions
                            .Select(c => c.LexicalDiff ?? "Pattern detected")
                            .ToList()
                    };

                    await escalationRouter.EscalateForNarrativeContradictionAsync(
                        incident.Id, analysisResult);
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error processing contradiction for incident {IncidentId}", incident.Id);
            }
        }

        var regulatorPackReadyIncidents = await dbContext.Incidents
            .Where(i => i.RegulatorPackReady &&
                       !i.LedgerPosted &&
                       !i.RejectReturned &&
                       !i.FreezeNoticeServed)
            .Include(i => i.RegulatorBriefings)
            .Where(i => !i.RegulatorBriefings.Any())
            .Take(20)
            .ToListAsync(stoppingToken);

        foreach (var incident in regulatorPackReadyIncidents)
        {
            if (stoppingToken.IsCancellationRequested) break;

            try
            {
                _logger.LogInformation(
                    "Generating regulator briefing: IncidentId={IncidentId}, Bank={Bank}",
                    incident.Id, incident.BankBrand);

                await briefingGenerator.GenerateAllBriefingsAsync(incident.Id);

                await submissionService.PrepareSubmissionKitAsync(incident.Id, incident.BankBrand);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error generating briefing for incident {IncidentId}", incident.Id);
            }
        }
    }
}
