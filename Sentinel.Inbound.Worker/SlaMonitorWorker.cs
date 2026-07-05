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
/// SLA Monitor Worker Service.
/// Periodically checks for armed incidents that have breached their SLA.
/// Marks violations and triggers escalations.
/// </summary>
public class SlaMonitorWorker : BackgroundService
{
    private readonly ILogger<SlaMonitorWorker> _logger;
    private readonly IServiceProvider _serviceProvider;
    private readonly TimeSpan _checkInterval = TimeSpan.FromSeconds(60);

    public SlaMonitorWorker(
        ILogger<SlaMonitorWorker> logger,
        IServiceProvider serviceProvider)
    {
        _logger = logger;
        _serviceProvider = serviceProvider;
    }

    protected override async Task ExecuteAsync(CancellationToken stoppingToken)
    {
        _logger.LogInformation("SLA Monitor Worker starting...");

        while (!stoppingToken.IsCancellationRequested)
        {
            try
            {
                await CheckSlaBreachesAsync(stoppingToken);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error in SLA Monitor Worker");
            }

            await Task.Delay(_checkInterval, stoppingToken);
        }
    }

    private async Task CheckSlaBreachesAsync(CancellationToken stoppingToken)
    {
        using var scope = _serviceProvider.CreateScope();
        var dbContext = scope.ServiceProvider.GetRequiredService<SentinelInboundDbContext>();
        var violationDetector = scope.ServiceProvider.GetRequiredService<IViolationDetector>();
        var escalationRouter = scope.ServiceProvider.GetRequiredService<IBankEscalationRouter>();
        var evidencePackGenerator = scope.ServiceProvider.GetRequiredService<IEvidencePackGenerator>();
        var briefingGenerator = scope.ServiceProvider.GetRequiredService<IRegulatorBriefingGenerator>();

        var now = DateTime.UtcNow;

        var armedIncidents = await dbContext.Incidents
            .Where(i => i.IsArmed &&
                       !i.IsViolation &&
                       i.SlaDueAtUtc.HasValue &&
                       i.SlaDueAtUtc.Value <= now &&
                       !i.LedgerPosted &&
                       !i.RejectReturned &&
                       !i.FreezeNoticeServed)
            .Take(100)
            .ToListAsync(stoppingToken);

        if (!armedIncidents.Any())
        {
            return;
        }

        _logger.LogInformation("Found {Count} incidents with SLA breaches", armedIncidents.Count);

        foreach (var incident in armedIncidents)
        {
            if (stoppingToken.IsCancellationRequested) break;

            try
            {
                _logger.LogWarning(
                    "SLA BREACH: IncidentId={IncidentId}, KoreId={KoreId}, SlaDue={SlaDue}",
                    incident.Id, incident.KoreId, incident.SlaDueAtUtc);

                var violationResult = await violationDetector.MarkViolationAsync(incident.Id);

                if (violationResult.Success)
                {
                    var escalationResult = await escalationRouter.EscalateAsync(
                        incident.Id,
                        1,
                        $"SLA breach at {now:O}: Settlement confirmed but funds not posted nor rejected");

                    if (escalationResult.Success)
                    {
                        await evidencePackGenerator.GenerateEvidencePackAsync(incident.Id);
                    }
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error processing SLA breach for incident {IncidentId}", incident.Id);
            }
        }

        var l1EscalatedIncidents = await dbContext.Incidents
            .Where(i => i.IsViolation &&
                       i.EscalationLevel == 1 &&
                       !i.RegulatorPackReady &&
                       !i.LedgerPosted &&
                       !i.RejectReturned &&
                       !i.FreezeNoticeServed)
            .Include(i => i.Escalations)
            .Take(50)
            .ToListAsync(stoppingToken);

        foreach (var incident in l1EscalatedIncidents)
        {
            if (stoppingToken.IsCancellationRequested) break;

            var l1Escalation = incident.Escalations
                .FirstOrDefault(e => e.Level == 1);

            if (l1Escalation == null) continue;

            var timeSinceL1 = now - l1Escalation.CreatedAtUtc;
            if (timeSinceL1 < TimeSpan.FromMinutes(45)) continue;

            try
            {
                _logger.LogWarning(
                    "L2 ESCALATION TRIGGERED: IncidentId={IncidentId}, TimeSinceL1={TimeSinceL1}",
                    incident.Id, timeSinceL1);

                var escalationResult = await escalationRouter.EscalateAsync(
                    incident.Id,
                    2,
                    $"45 minutes elapsed since L1 escalation without resolution");

                if (escalationResult.Success && escalationResult.RegulatorPackReady)
                {
                    await briefingGenerator.GenerateAllBriefingsAsync(incident.Id);
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error processing L2 escalation for incident {IncidentId}", incident.Id);
            }
        }
    }
}
