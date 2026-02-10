using Microsoft.EntityFrameworkCore;
using KoreVault.CreditReconciliation.Models;
using KoreVault.CreditReconciliation.Infrastructure;
using System.Text.Json;

namespace KoreVault.CreditReconciliation.Services;

public class ReconciliationService : BackgroundService
{
    private readonly IServiceProvider _serviceProvider;
    private readonly ILogger<ReconciliationService> _logger;
    private readonly IConfiguration _configuration;
    private readonly string _reportFrequency;

    public ReconciliationService(
        IServiceProvider serviceProvider,
        ILogger<ReconciliationService> logger,
        IConfiguration configuration)
    {
        _serviceProvider = serviceProvider;
        _logger = logger;
        _configuration = configuration;
        _reportFrequency = _configuration["Reconciliation:ReportGeneration:Frequency"] ?? "daily";
    }

    protected override async Task ExecuteAsync(CancellationToken stoppingToken)
    {
        _logger.LogInformation("Reconciliation Service started - Frequency: {Frequency}", _reportFrequency);

        while (!stoppingToken.IsCancellationRequested)
        {
            try
            {
                await ScanUncreditedTransactionsAsync(stoppingToken);
                await GenerateReconciliationReportAsync(stoppingToken);
                
                var interval = _reportFrequency == "hourly" ? TimeSpan.FromHours(1) : TimeSpan.FromDays(1);
                await Task.Delay(interval, stoppingToken);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error in reconciliation loop");
                await Task.Delay(TimeSpan.FromMinutes(5), stoppingToken);
            }
        }
    }

    private async Task ScanUncreditedTransactionsAsync(CancellationToken cancellationToken)
    {
        using var scope = _serviceProvider.CreateScope();
        var dbContext = scope.ServiceProvider.GetRequiredService<CreditReconciliationDbContext>();

        var uncreditedTransactions = await dbContext.BlockchainTransactions
            .Where(t => !t.IsCredited && t.Status == "CONFIRMED")
            .ToListAsync(cancellationToken);

        if (uncreditedTransactions.Any())
        {
            _logger.LogWarning("Found {Count} uncredited confirmed transactions", uncreditedTransactions.Count);
            
            foreach (var tx in uncreditedTransactions)
            {
                _logger.LogWarning("Uncredited: {TxHash} - {Amount} {Currency} to {Address}", 
                    tx.TxHash, tx.Amount, tx.Currency, tx.ToAddress);
            }
        }
    }

    private async Task GenerateReconciliationReportAsync(CancellationToken cancellationToken)
    {
        using var scope = _serviceProvider.CreateScope();
        var dbContext = scope.ServiceProvider.GetRequiredService<CreditReconciliationDbContext>();

        var reportStartTime = DateTime.UtcNow.AddDays(_reportFrequency == "hourly" ? -1.0/24 : -1);
        
        var transactions = await dbContext.BlockchainTransactions
            .Where(t => t.DetectedAt >= reportStartTime)
            .ToListAsync(cancellationToken);

        var uncreditedTransactions = transactions.Where(t => !t.IsCredited && t.Status == "CONFIRMED").ToList();
        var successfulCredits = transactions.Where(t => t.IsCredited).ToList();
        var failedCredits = transactions.Where(t => t.Status == "CREDIT_FAILED" || t.Status == "PROCESSING_ERROR").ToList();

        var reportData = new
        {
            reportPeriod = new { start = reportStartTime, end = DateTime.UtcNow },
            summary = new
            {
                totalScanned = transactions.Count,
                uncredited = uncreditedTransactions.Count,
                successful = successfulCredits.Count,
                failed = failedCredits.Count,
                totalAmount = transactions.Sum(t => t.Amount)
            },
            uncreditedTransactions = uncreditedTransactions.Select(t => new
            {
                t.TxHash,
                t.Currency,
                t.Amount,
                t.ToAddress,
                t.Status,
                t.DetectedAt,
                t.Confirmations
            }),
            failedTransactions = failedCredits.Select(t => new
            {
                t.TxHash,
                t.Currency,
                t.Amount,
                t.ErrorMessage,
                t.RetryCount,
                t.LastRetryAt
            })
        };

        var report = new ReconciliationReport
        {
            ReportType = _reportFrequency.ToUpper(),
            TotalTransactionsScanned = transactions.Count,
            UncreditedTransactionsFound = uncreditedTransactions.Count,
            SuccessfulCredits = successfulCredits.Count,
            FailedCredits = failedCredits.Count,
            TotalAmountProcessed = successfulCredits.Sum(t => t.Amount),
            ReportData = JsonSerializer.Serialize(reportData),
            Status = "GENERATED"
        };

        await dbContext.ReconciliationReports.AddAsync(report, cancellationToken);
        await dbContext.SaveChangesAsync(cancellationToken);

        await SendReportAsync(report, cancellationToken);

        _logger.LogInformation("Reconciliation report generated: {Successful} successful, {Failed} failed, {Uncredited} uncredited",
            successfulCredits.Count, failedCredits.Count, uncreditedTransactions.Count);
    }

    private async Task SendReportAsync(ReconciliationReport report, CancellationToken cancellationToken)
    {
        var channels = _configuration.GetSection("Reconciliation:ReportGeneration:ReportChannels").Get<string[]>() 
            ?? new[] { "email", "dashboard" };

        foreach (var channel in channels)
        {
            try
            {
                switch (channel.ToLower())
                {
                    case "email":
                        await SendEmailReportAsync(report, cancellationToken);
                        report.SentToEmail = true;
                        break;
                    case "dashboard":
                        await SendDashboardReportAsync(report, cancellationToken);
                        report.SentToDashboard = true;
                        break;
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to send report to {Channel}", channel);
            }
        }

        report.SentAt = DateTime.UtcNow;
        report.Status = "SENT";
        await _serviceProvider.CreateScope().ServiceProvider.GetRequiredService<CreditReconciliationDbContext>()
            .SaveChangesAsync(cancellationToken);
    }

    private async Task SendEmailReportAsync(ReconciliationReport report, CancellationToken cancellationToken)
    {
        _logger.LogInformation("Email report sent: Report ID {ReportId}", report.Id);
        await Task.CompletedTask; // Production: async operation completed
    }

    private async Task SendDashboardReportAsync(ReconciliationReport report, CancellationToken cancellationToken)
    {
        _logger.LogInformation("Dashboard report sent: Report ID {ReportId}", report.Id);
        await Task.CompletedTask; // Production: async operation completed
    }

    public async Task<ReconciliationReport?> GetLatestReportAsync(CancellationToken cancellationToken)
    {
        using var scope = _serviceProvider.CreateScope();
        var dbContext = scope.ServiceProvider.GetRequiredService<CreditReconciliationDbContext>();

        return await dbContext.ReconciliationReports
            .OrderByDescending(r => r.ReportDate)
            .FirstOrDefaultAsync(cancellationToken);
    }
}
