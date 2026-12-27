using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Hosting;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;

namespace KoreNet.Teams.CardProgramGates;

/// <summary>
/// Runs the automated card-program workflow (spec §18) for each configured
/// program: evidence re-evaluation continues while approvals are pending, and
/// drift re-validates approvals. Human decisions are only read, never made.
/// </summary>
public sealed class CardProgramGateMonitor(
    IServiceScopeFactory scopeFactory,
    IOptions<CardProgramGateOptions> options,
    ILogger<CardProgramGateMonitor> logger) : BackgroundService
{
    protected override async Task ExecuteAsync(CancellationToken stoppingToken)
    {
        var settings = options.Value;
        if (!settings.MonitorEnabled || settings.ProgramIds.Count == 0)
        {
            logger.LogInformation("Card program gate monitor idle; enabled={Enabled} programs={Count}",
                settings.MonitorEnabled, settings.ProgramIds.Count);
            return;
        }

        var interval = TimeSpan.FromSeconds(Math.Max(30, settings.MonitorIntervalSeconds));
        using var timer = new PeriodicTimer(interval);
        do
        {
            foreach (var programId in settings.ProgramIds.Where(p => !string.IsNullOrWhiteSpace(p)))
                await AdvanceProgramAsync(programId.Trim(), stoppingToken);
        }
        while (await timer.WaitForNextTickAsync(stoppingToken));
    }

    private async Task AdvanceProgramAsync(string programId, CancellationToken stoppingToken)
    {
        var correlationId = Guid.NewGuid();
        try
        {
            await using var scope = scopeFactory.CreateAsyncScope();
            var gates = scope.ServiceProvider.GetRequiredService<ICardProgramApprovalGateService>();
            var result = await gates.AdvanceAsync(programId, correlationId, stoppingToken);
            logger.LogInformation(
                "Card program workflow advanced; program={ProgramId} steps={Steps} correlationId={CorrelationId}",
                programId, string.Join(" -> ", result.Steps), correlationId);
        }
        catch (OperationCanceledException) when (stoppingToken.IsCancellationRequested)
        {
        }
        catch (Exception error)
        {
            // Logged with correlation; the store's audit outbox carries gate-level error events.
            logger.LogError(
                "Card program workflow pass failed; program={ProgramId} errorType={ErrorType} severity=HIGH topic=korenet-infrastructure-errors correlationId={CorrelationId}",
                programId, error.GetType().Name, correlationId);
            try
            {
                await using var scope = scopeFactory.CreateAsyncScope();
                var store = scope.ServiceProvider.GetRequiredService<ICardProgramGateStore>();
                await store.AuditAsync("CARD_PROGRAM_WORKFLOW_FAILED", correlationId, success: false,
                    options.Value.RequestingAgentId, new { programId, errorType = error.GetType().Name },
                    "ROUTE_WORKFLOW_FAILED", stoppingToken);
            }
            catch (Exception auditError) when (auditError is not OperationCanceledException)
            {
                logger.LogError("Card program workflow failure could not be audited; errorType={ErrorType} correlationId={CorrelationId}",
                    auditError.GetType().Name, correlationId);
            }
        }
    }
}
