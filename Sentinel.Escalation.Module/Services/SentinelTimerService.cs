using KoreNet.Sentinel.Contracts.DTOs;
using KoreNet.Sentinel.Contracts.Enums;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Hosting;
using Microsoft.Extensions.Logging;
using Sentinel.Escalation.Module.Data;
using Sentinel.Escalation.Module.Data.Entities;

namespace Sentinel.Escalation.Module.Services;

/// <summary>
/// Background service for processing SLA timers.
/// Rehydrates pending timers on startup and processes them when due.
/// Survives restarts by persisting timer state in the database.
/// </summary>
public sealed class SentinelTimerService : BackgroundService
{
    private readonly ILogger<SentinelTimerService> _logger;
    private readonly IServiceScopeFactory _scopeFactory;
    private readonly TimeSpan _checkInterval = TimeSpan.FromMinutes(1);

    public SentinelTimerService(
        ILogger<SentinelTimerService> logger,
        IServiceScopeFactory scopeFactory)
    {
        _logger = logger;
        _scopeFactory = scopeFactory;
    }

    protected override async Task ExecuteAsync(CancellationToken stoppingToken)
    {
        _logger.LogInformation("Sentinel Timer Service starting...");

        // Initial delay to allow other services to start
        await Task.Delay(TimeSpan.FromSeconds(10), stoppingToken);

        // Rehydrate pending timers on startup
        await RehydratePendingTimersAsync(stoppingToken);

        while (!stoppingToken.IsCancellationRequested)
        {
            try
            {
                await ProcessDueTimersAsync(stoppingToken);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error processing timers");
            }

            await Task.Delay(_checkInterval, stoppingToken);
        }

        _logger.LogInformation("Sentinel Timer Service stopping...");
    }

    private async Task RehydratePendingTimersAsync(CancellationToken cancellationToken)
    {
        using var scope = _scopeFactory.CreateScope();
        var dbContext = scope.ServiceProvider.GetRequiredService<SentinelDbContext>();

        var pendingTimers = await dbContext.Timers
            .Where(t => !t.IsProcessed && !t.IsCancelled)
            .CountAsync(cancellationToken);

        _logger.LogInformation("Rehydrated {Count} pending timers from database", pendingTimers);
    }

    private async Task ProcessDueTimersAsync(CancellationToken cancellationToken)
    {
        using var scope = _scopeFactory.CreateScope();
        var dbContext = scope.ServiceProvider.GetRequiredService<SentinelDbContext>();
        var workflowService = scope.ServiceProvider.GetRequiredService<SentinelWorkflowService>();

        var now = DateTimeOffset.UtcNow;

        // Get all due timers
        var dueTimers = await dbContext.Timers
            .Include(t => t.Case)
            .Where(t => !t.IsProcessed && !t.IsCancelled && t.DueAtUtc <= now)
            .OrderBy(t => t.DueAtUtc)
            .Take(100) // Process in batches
            .ToListAsync(cancellationToken);

        if (dueTimers.Count == 0)
        {
            return;
        }

        _logger.LogInformation("Processing {Count} due timers", dueTimers.Count);

        foreach (var timer in dueTimers)
        {
            try
            {
                await ProcessTimerAsync(timer, workflowService, dbContext, cancellationToken);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error processing timer {TimerId} for case {KoreId}",
                    timer.Id, timer.KoreId);
            }
        }

        await dbContext.SaveChangesAsync(cancellationToken);
    }

    private async Task ProcessTimerAsync(
        SentinelTimerEntity timer,
        SentinelWorkflowService workflowService,
        SentinelDbContext dbContext,
        CancellationToken cancellationToken)
    {
        if (timer.Case == null)
        {
            _logger.LogWarning("Timer {TimerId} has no associated case", timer.Id);
            timer.IsProcessed = true;
            timer.ProcessedAtUtc = DateTimeOffset.UtcNow;
            return;
        }

        // Skip if case is already terminal
        if (timer.Case.IsTerminal)
        {
            _logger.LogDebug("Skipping timer {TimerId} - case {KoreId} is terminal",
                timer.Id, timer.KoreId);
            timer.IsCancelled = true;
            timer.CancelledAtUtc = DateTimeOffset.UtcNow;
            timer.CancellationReason = "Case is terminal";
            return;
        }

        _logger.LogInformation("Processing {TimerType} timer for case {KoreId}, tier {Tier}",
            timer.TimerType, timer.KoreId, timer.Tier);

        // Create escalation request based on timer type
        var request = CreateEscalationRequest(timer);

        if (request != null)
        {
            var result = await workflowService.ProcessActionAsync(request, cancellationToken);

            if (result.Ok)
            {
                _logger.LogInformation("Timer {TimerId} processed successfully - case {KoreId} escalated",
                    timer.Id, timer.KoreId);
            }
            else
            {
                _logger.LogWarning("Timer {TimerId} processing failed: {Errors}",
                    timer.Id, string.Join(", ", result.Errors));
            }
        }

        timer.IsProcessed = true;
        timer.ProcessedAtUtc = DateTimeOffset.UtcNow;
    }

    private SentinelCaseActionRequestDto? CreateEscalationRequest(SentinelTimerEntity timer)
    {
        if (timer.Case == null)
        {
            return null;
        }

        var nextTier = timer.Tier + 1;

        // Don't auto-escalate beyond tier 4 (tier 5 requires human gate)
        if (nextTier > 4)
        {
            _logger.LogInformation("Timer {TimerId} - tier 5 requires human gate, not auto-escalating",
                timer.Id);
            return null;
        }

        return new SentinelCaseActionRequestDto
        {
            RequestId = $"TIMER-{timer.Id:N}",
            TimestampUtc = DateTimeOffset.UtcNow,
            Actor = new ActorDto
            {
                Type = ActorType.SYSTEM,
                Email = null
            },
            HumanGate = new HumanGateDto
            {
                Required = false,
                Mode = "SINGLE_STEP",
                AllowedActors = new List<string> { "bryan@korenet.cloud" },
                Ack = new HumanGateAckDto { Present = false }
            },
            Case = new CaseDto
            {
                KoreId = timer.Case.KoreId,
                CorrelationId = timer.Case.CorrelationId,
                Uetr = timer.Case.Uetr,
                Bank = timer.Case.Bank,
                SwiftBic = timer.Case.SwiftBic,
                Channel = timer.Case.Channel,
                Amount = timer.Case.Amount,
                Currency = timer.Case.Currency,
                ValueDate = timer.Case.ValueDate,
                PostedAtUtc = timer.Case.PostedAtUtc,
                LedgerHashSha256 = timer.Case.LedgerHashSha256,
                PostingReference = timer.Case.PostingReference,
                AckStatus = timer.Case.AckStatus,
                AckTypesSeen = System.Text.Json.JsonSerializer.Deserialize<List<string>>(timer.Case.AckTypesSeenJson) ?? new List<string>(),
                CurrentTier = timer.Case.CurrentTier,
                CurrentState = timer.Case.CurrentState,
                RiskFlags = System.Text.Json.JsonSerializer.Deserialize<List<string>>(timer.Case.RiskFlagsJson) ?? new List<string>(),
                LastResponseClassification = timer.Case.LastResponseClassification
            },
            Action = new ActionDto
            {
                Type = TierActionType.ENTER_TIER,
                TargetTier = nextTier,
                Reason = $"SLA breach - auto-escalation from tier {timer.Tier} to tier {nextTier} ({timer.TimerType})",
                Evidence = new EvidenceDto
                {
                    AbsenceOfAckProof = $"SLA_BREACH:{timer.TimerType}:TIER_{timer.Tier}:DUE_{timer.DueAtUtc:O}",
                    Attachments = new List<AttachmentDto>()
                }
            },
            Options = new OptionsDto
            {
                DryRun = false,
                GenerateDocuments = true,
                Notify = true
            }
        };
    }
}
