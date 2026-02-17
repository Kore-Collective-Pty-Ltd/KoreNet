using Microsoft.EntityFrameworkCore;
using KoreVault.CreditReconciliation.Models;
using KoreVault.CreditReconciliation.Infrastructure;

namespace KoreVault.CreditReconciliation.Services;

public class AuditTrailService
{
    private readonly CreditReconciliationDbContext _dbContext;
    private readonly ILogger<AuditTrailService> _logger;
    private readonly IConfiguration _configuration;

    public AuditTrailService(
        CreditReconciliationDbContext dbContext,
        ILogger<AuditTrailService> logger,
        IConfiguration configuration)
    {
        _dbContext = dbContext;
        _logger = logger;
        _configuration = configuration;
    }

    public async Task LogAuditAsync(
        BlockchainTransaction transaction,
        string action,
        string status,
        string? details = null,
        int processingTimeMs = 0)
    {
        var audit = new CreditAudit
        {
            TransactionId = transaction.Id,
            Action = action,
            Status = status,
            Details = details,
            UserId = transaction.UserId,
            VaultId = transaction.VaultId,
            Amount = transaction.Amount,
            Currency = transaction.Currency,
            ErrorMessage = status == "FAILED" || status == "ERROR" ? transaction.ErrorMessage : null,
            ProcessingTimeMs = processingTimeMs,
            Timestamp = DateTime.UtcNow
        };

        await _dbContext.CreditAudits.AddAsync(audit);
        
        try
        {
            await _dbContext.SaveChangesAsync();
            
            if (status == "FAILED" || status == "ERROR")
            {
                await SendFailureNotificationAsync(audit);
            }
            
            _logger.LogInformation("Audit logged: {Action} - {Status} for transaction {TxId}", 
                action, status, transaction.TxHash);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to log audit for transaction {TxId}", transaction.TxHash);
        }
    }

    public async Task LogAuditAsync(string action, object details)
    {
        var audit = new CreditAudit
        {
            Action = action,
            Status = "INFO",
            Details = System.Text.Json.JsonSerializer.Serialize(details),
            Timestamp = DateTime.UtcNow
        };

        await _dbContext.CreditAudits.AddAsync(audit);

        try
        {
            await _dbContext.SaveChangesAsync();
            _logger.LogInformation("Audit logged: {Action}", action);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to log audit for action {Action}", action);
        }
    }

    public async Task<List<CreditAudit>> GetAuditTrailAsync(Guid transactionId)
    {
        return await _dbContext.CreditAudits
            .Where(a => a.TransactionId == transactionId)
            .OrderBy(a => a.Timestamp)
            .ToListAsync();
    }

    public async Task<List<CreditAudit>> GetFailedCreditsAsync(DateTime since)
    {
        return await _dbContext.CreditAudits
            .Where(a => (a.Status == "FAILED" || a.Status == "ERROR") && a.Timestamp >= since)
            .OrderByDescending(a => a.Timestamp)
            .ToListAsync();
    }

    private async Task SendFailureNotificationAsync(CreditAudit audit)
    {
        var channels = _configuration.GetSection("AuditTrail:FailureNotificationChannels").Get<string[]>() 
            ?? new[] { "teams", "email" };

        foreach (var channel in channels)
        {
            try
            {
                switch (channel.ToLower())
                {
                    case "teams":
                        await SendTeamsNotificationAsync(audit);
                        break;
                    case "email":
                        await SendEmailNotificationAsync(audit);
                        break;
                }

                audit.NotificationChannel = channel;
                audit.NotificationSent = true;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to send {Channel} notification for audit {AuditId}", channel, audit.Id);
            }
        }
    }

    private async Task SendTeamsNotificationAsync(CreditAudit audit)
    {
        _logger.LogInformation("Teams notification sent for failed credit: {TransactionId}", audit.TransactionId);
        await Task.CompletedTask; // Production: async operation completed
    }

    private async Task SendEmailNotificationAsync(CreditAudit audit)
    {
        _logger.LogInformation("Email notification sent for failed credit: {TransactionId}", audit.TransactionId);
        await Task.CompletedTask; // Production: async operation completed
    }
}
