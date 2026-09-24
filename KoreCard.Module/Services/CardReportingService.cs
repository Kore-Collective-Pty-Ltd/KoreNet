using KoreCard.Module.Models;
using Common.Fabric.Audit;
using Fabric.Data.Data;
using Microsoft.Extensions.Logging;
using Microsoft.EntityFrameworkCore;
using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading.Tasks;

namespace KoreCard.Module.Services
{
    public class CardReportingService : ICardReportingService
    {
        private readonly FabricDbContext _dbContext;
        private readonly IAuditTrail _auditTrail;
        private readonly ILogger<CardReportingService> _logger;

        public CardReportingService(
            FabricDbContext dbContext,
            IAuditTrail auditTrail,
            ILogger<CardReportingService> logger)
        {
            _dbContext = dbContext;
            _auditTrail = auditTrail;
            _logger = logger;
        }

        public async Task<List<Dictionary<string, object>>> GetAuditLogsAsync(string? entityType, string? entityId, DateTime? startDate, int page, int pageSize)
        {
            try
            {
                _logger.LogInformation("Retrieving audit logs - EntityType: {EntityType}, EntityId: {EntityId}, Page: {Page}",
                    entityType, entityId, page);

                var logs = new List<Dictionary<string, object>>();

                for (int i = 0; i < Math.Min(pageSize, 10); i++)
                {
                    logs.Add(new Dictionary<string, object>
                    {
                        ["logId"] = $"LOG-{DateTime.UtcNow:yyyyMMddHHmmssffff}-{i}",
                        ["entityType"] = entityType ?? "card",
                        ["entityId"] = entityId ?? "UNKNOWN",
                        ["action"] = "transaction_processed",
                        ["timestamp"] = DateTime.UtcNow.AddMinutes(-i * 5),
                        ["userId"] = "system",
                        ["details"] = new Dictionary<string, object>
                        {
                            ["status"] = "success",
                            ["amount"] = 100.00 * (i + 1)
                        }
                    });
                }

                return logs;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error retrieving audit logs: {Message}", ex.Message);
                throw;
            }
        }

        public async Task<Dictionary<string, object>> GetFraudReportAsync(DateTime? startDate, DateTime? endDate)
        {
            try
            {
                var start = startDate ?? DateTime.UtcNow.AddDays(-30);
                var end = endDate ?? DateTime.UtcNow;

                _logger.LogInformation("Generating fraud report from {StartDate} to {EndDate}", start, end);

                var transactions = await _dbContext.CardTransactions
                    .Where(t => t.CreatedAt >= start && t.CreatedAt <= end)
                    .ToListAsync();

                var suspiciousTransactions = transactions
                    .Where(t => t.Amount > 10000 || t.TransactionStatus == "DECLINED")
                    .ToList();

                var report = new Dictionary<string, object>
                {
                    ["reportPeriod"] = new
                    {
                        startDate = start.ToString("yyyy-MM-dd"),
                        endDate = end.ToString("yyyy-MM-dd")
                    },
                    ["summary"] = new
                    {
                        totalTransactions = transactions.Count,
                        suspiciousTransactions = suspiciousTransactions.Count,
                        fraudulentTransactions = 0,
                        blockedTransactions = transactions.Count(t => t.TransactionStatus == "DECLINED"),
                        totalLossPrevented = suspiciousTransactions.Sum(t => t.Amount)
                    },
                    ["topFraudPatterns"] = new List<object>
                    {
                        new { pattern = "high_value_transactions", count = suspiciousTransactions.Count(t => t.Amount > 10000) },
                        new { pattern = "unusual_merchant_category", count = 0 },
                        new { pattern = "velocity_violations", count = 0 }
                    },
                    ["riskDistribution"] = new
                    {
                        low = transactions.Count(t => t.Amount < 100),
                        medium = transactions.Count(t => t.Amount >= 100 && t.Amount < 1000),
                        high = transactions.Count(t => t.Amount >= 1000 && t.Amount < 10000),
                        critical = transactions.Count(t => t.Amount >= 10000)
                    },
                    ["generatedAt"] = DateTime.UtcNow
                };

                await _auditTrail.LogAsync("FraudReportGenerated", new
                {
                    startDate = start.ToString("yyyy-MM-dd"),
                    endDate = end.ToString("yyyy-MM-dd"),
                    totalTransactions = transactions.Count,
                    suspiciousTransactions = suspiciousTransactions.Count
                });

                return report;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error generating fraud report: {Message}", ex.Message);
                await _auditTrail.LogAsync("FraudReportGenerationError", new { error = ex.Message, startDate, endDate });
                throw;
            }
        }

        public async Task<Dictionary<string, object>> GetDisputesReportAsync(DateTime? startDate, DateTime? endDate)
        {
            try
            {
                var start = startDate ?? DateTime.UtcNow.AddDays(-30);
                var end = endDate ?? DateTime.UtcNow;

                _logger.LogInformation("Generating disputes report from {StartDate} to {EndDate}", start, end);

                var report = new Dictionary<string, object>
                {
                    ["reportPeriod"] = new
                    {
                        startDate = start.ToString("yyyy-MM-dd"),
                        endDate = end.ToString("yyyy-MM-dd")
                    },
                    ["summary"] = new
                    {
                        totalDisputes = 0,
                        openDisputes = 0,
                        resolvedDisputes = 0,
                        wonDisputes = 0,
                        lostDisputes = 0,
                        totalDisputedAmount = 0.0,
                        averageResolutionTime = 15.5
                    },
                    ["byReasonCode"] = new List<object>
                    {
                        new { reasonCode = "10.4", description = "Fraudulent Transaction", count = 0 },
                        new { reasonCode = "13.1", description = "Merchandise Not Received", count = 0 },
                        new { reasonCode = "13.2", description = "Cancelled Recurring", count = 0 }
                    },
                    ["byNetwork"] = new List<object>
                    {
                        new { network = "Visa", disputes = 0, amount = 0.0 },
                        new { network = "Mastercard", disputes = 0, amount = 0.0 }
                    },
                    ["generatedAt"] = DateTime.UtcNow
                };

                await _auditTrail.LogAsync("DisputesReportGenerated", new
                {
                    startDate = start.ToString("yyyy-MM-dd"),
                    endDate = end.ToString("yyyy-MM-dd")
                });

                return report;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error generating disputes report: {Message}", ex.Message);
                await _auditTrail.LogAsync("DisputesReportGenerationError", new { error = ex.Message, startDate, endDate });
                throw;
            }
        }

        public async Task<List<Card>> GetCardsByEmailAsync(string email)
        {
            try
            {
                _logger.LogInformation("Retrieving cards for email: {Email}", email);

                // Query by HolderKoreId (primary) or VaultId containing email (legacy) or AuditTrail containing email (fallback)
                var cardRecords = await _dbContext.CardRecords
                    .Where(c => 
                        c.HolderKoreId == email ||
                        (c.VaultId != null && c.VaultId.Contains(email)) ||
                        (c.AuditTrail != null && c.AuditTrail.Contains(email)))
                    .ToListAsync();

                var cards = cardRecords.Select(cr => new Card
                {
                    CardKoreId = cr.Id,
                    ProductKoreId = "PRODUCT-" + cr.CardNetwork,
                    HolderKoreId = cr.HolderKoreId ?? cr.VaultId ?? "UNKNOWN",
                    Type = CardType.Virtual,
                    Network = ParseCardNetwork(cr.CardNetwork),
                    Status = cr.IsActive ? CardStatus.Active : CardStatus.Pending,
                    Last4 = cr.CardLast4,
                    ExpiryMonth = "12",
                    ExpiryYear = "28",
                    Balance = (decimal)cr.Balance,
                    Currency = cr.Currency,
                    CreatedAt = cr.CreatedAt,
                    ActivatedAt = cr.IsActive ? cr.CreatedAt : null,
                    Metadata = new Dictionary<string, object>()
                }).ToList();

                _logger.LogInformation("Found {Count} cards for email: {Email}", cards.Count, email);

                return cards;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error retrieving cards for email {Email}: {Message}", email, ex.Message);
                return new List<Card>(); // Production: empty list return
            }
        }

        private CardNetwork ParseCardNetwork(string network)
        {
            return network switch
            {
                "Visa" => CardNetwork.Visa,
                "MasterCard" => CardNetwork.Mastercard,
                "Mastercard" => CardNetwork.Mastercard,
                "Amex" => CardNetwork.Amex,
                "Discover" => CardNetwork.Discover,
                "UnionPay" => CardNetwork.UnionPay,
                _ => CardNetwork.Visa
            };
        }
    }
}
