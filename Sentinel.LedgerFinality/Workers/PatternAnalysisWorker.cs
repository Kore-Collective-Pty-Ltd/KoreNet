using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Hosting;
using Microsoft.Extensions.Logging;
using Sentinel.LedgerFinality.Data;
using Sentinel.LedgerFinality.Enums;
using Sentinel.LedgerFinality.Services;

namespace Sentinel.LedgerFinality.Workers;

/// <summary>
/// Background worker that analyzes transactions for patterns and generates exposure reports.
/// Runs on a configurable interval (default: 5 minutes).
/// Exposes systemic behavior quietly for regulator escalation.
/// </summary>
public class PatternAnalysisWorker : BackgroundService
{
    private readonly IServiceProvider _serviceProvider;
    private readonly ILogger<PatternAnalysisWorker> _logger;
    private readonly TimeSpan _analysisInterval;

    public PatternAnalysisWorker(
        IServiceProvider serviceProvider,
        ILogger<PatternAnalysisWorker> logger)
    {
        _serviceProvider = serviceProvider;
        _logger = logger;
        _analysisInterval = TimeSpan.FromMinutes(5); // Analyze every 5 minutes
    }

    protected override async Task ExecuteAsync(CancellationToken stoppingToken)
    {
        _logger.LogInformation("Pattern Analysis Worker started. Analysis interval: {Interval}m", _analysisInterval.TotalMinutes);

        while (!stoppingToken.IsCancellationRequested)
        {
            try
            {
                await AnalyzePatternsAsync(stoppingToken);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error during pattern analysis cycle");
            }

            await Task.Delay(_analysisInterval, stoppingToken);
        }

        _logger.LogInformation("Pattern Analysis Worker stopped");
    }

    private async Task AnalyzePatternsAsync(CancellationToken stoppingToken)
    {
        using var scope = _serviceProvider.CreateScope();
        var dbContext = scope.ServiceProvider.GetRequiredService<LedgerFinalityDbContext>();
        var patternCorrelationService = scope.ServiceProvider.GetRequiredService<IPatternCorrelationService>();

        _logger.LogDebug("Starting pattern analysis cycle");

        // Get transactions that need pattern analysis (in violation or delayed)
        var transactionsToAnalyze = await dbContext.Transactions
            .Where(t => t.IsInViolation || 
                       (t.CurrentState == LedgerState.SETTLED && t.SettledAt < DateTime.UtcNow.AddHours(-4)))
            .Take(100) // Process in batches
            .ToListAsync(stoppingToken);

        foreach (var transaction in transactionsToAnalyze)
        {
            if (stoppingToken.IsCancellationRequested) break;

            try
            {
                await patternCorrelationService.AnalyzeTransactionAsync(transaction.Id);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error analyzing transaction {TransactionId} for patterns", transaction.Id);
            }
        }

        _logger.LogDebug("Completed pattern analysis cycle. Analyzed {Count} transactions", transactionsToAnalyze.Count);
    }
}
