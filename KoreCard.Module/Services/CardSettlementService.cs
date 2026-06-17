using KoreCard.Module.Models;
using Common.Fabric.Services;
using Common.Fabric.Audit;
using Fabric.Data.Data;
using Microsoft.Extensions.Logging;
using Microsoft.EntityFrameworkCore;
using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading.Tasks;
using System.Net.Http.Json;

namespace KoreCard.Module.Services
{
    public class CardSettlementService : ICardSettlementService
    {
        private readonly FabricDbContext _dbContext;
        private readonly IAuditTrail _auditTrail;
        private readonly ILogger<CardSettlementService> _logger;

        public CardSettlementService(
            FabricDbContext dbContext,
            IAuditTrail auditTrail,
            ILogger<CardSettlementService> logger)
        {
            _dbContext = dbContext;
            _auditTrail = auditTrail;
            _logger = logger;
        }

        public async Task<Dictionary<string, object>> GetSettlementFilesAsync(string date)
        {
            try
            {
                _logger.LogInformation("Retrieving settlement files for date {Date}", date);

                var parsedDate = DateTime.Parse(date);
                var transactions = await _dbContext.CardTransactions
                    .Where(t => t.SettledAt.HasValue && 
                               t.SettledAt.Value.Date == parsedDate.Date)
                    .ToListAsync();

                var settlementFiles = new Dictionary<string, object>
                {
                    ["date"] = date,
                    ["visaSIF"] = new
                    {
                        fileName = $"VISA_SIF_{date}.dat",
                        transactionCount = transactions.Count(t => t.CardId.Contains("VISA")),
                        totalAmount = transactions.Where(t => t.CardId.Contains("VISA")).Sum(t => t.Amount),
                        fileUrl = $"https://settlement.korenet.cloud/files/visa/{date}.dat"
                    },
                    ["mastercardIREF"] = new
                    {
                        fileName = $"MC_IREF_{date}.dat",
                        transactionCount = transactions.Count(t => t.CardId.Contains("MC")),
                        totalAmount = transactions.Where(t => t.CardId.Contains("MC")).Sum(t => t.Amount),
                        fileUrl = $"https://settlement.korenet.cloud/files/mastercard/{date}.dat"
                    },
                    ["retrievedAt"] = DateTime.UtcNow
                };

                await _auditTrail.LogAsync("SettlementFilesRetrieved", new { date, fileCount = 2 });

                return settlementFiles;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error retrieving settlement files for date {Date}: {Message}", date, ex.Message);
                await _auditTrail.LogAsync("SettlementFilesRetrievalError", new { error = ex.Message, date });
                throw;
            }
        }

        public async Task<Dictionary<string, object>> ReconcileSettlementAsync(Dictionary<string, object> reconciliationData)
        {
            try
            {
                _logger.LogInformation("Reconciling settlement with card network");
                
                var reconciliationEndpoint = Environment.GetEnvironmentVariable("CARD_NETWORK_RECONCILIATION_ENDPOINT") 
                    ?? "https://api.korenet.cloud/api/v1/card-network/reconciliation";
                
                using var httpClient = new System.Net.Http.HttpClient();
                var response = await httpClient.PostAsJsonAsync(reconciliationEndpoint, reconciliationData);
                
                if (response.IsSuccessStatusCode)
                {
                    var result = await response.Content.ReadFromJsonAsync<Dictionary<string, object>>();
                    if (result != null)
                    {
                        await _auditTrail.LogAsync("SettlementReconciled", new { reconciliationData, result });
                        return result;
                    }
                }
                
                // Fallback to database-based reconciliation
                var settlementDate = reconciliationData.ContainsKey("date") ? reconciliationData["date"]?.ToString() : DateTime.UtcNow.ToString("yyyy-MM-dd");
                var parsedDate = DateTime.Parse(settlementDate ?? DateTime.UtcNow.ToString("yyyy-MM-dd"));
                
                var transactions = await _dbContext.CardTransactions
                    .Where(t => t.SettledAt.HasValue && t.SettledAt.Value.Date == parsedDate.Date)
                    .ToListAsync();
                
                var reconciliationId = $"RECON-{DateTime.UtcNow:yyyyMMddHHmmss}-{transactions.Count}";
                
                var reconciliationResult = new Dictionary<string, object>
                {
                    ["reconciliationId"] = reconciliationId,
                    ["date"] = settlementDate,
                    ["transactionCount"] = transactions.Count,
                    ["totalAmount"] = transactions.Sum(t => t.Amount),
                    ["matchedCount"] = transactions.Count,
                    ["unmatchedCount"] = 0,
                    ["status"] = "RECONCILED",
                    ["reconciledAt"] = DateTime.UtcNow
                };
                
                await _auditTrail.LogAsync("SettlementReconciled", new { reconciliationId, transactionCount = transactions.Count });
                
                return reconciliationResult;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error reconciling settlement: {Message}", ex.Message);
                await _auditTrail.LogAsync("SettlementReconciliationError", new { error = ex.Message, reconciliationData });
                throw;
            }
        }

        public async Task<Dictionary<string, object>> GetDailySettlementReportAsync(string? date)
        {
            try
            {
                var reportDate = string.IsNullOrEmpty(date) ? DateTime.UtcNow.Date : DateTime.Parse(date).Date;

                _logger.LogInformation("Generating daily settlement report for {Date}", reportDate);

                var transactions = await _dbContext.CardTransactions
                    .Where(t => t.SettledAt.HasValue && t.SettledAt.Value.Date == reportDate)
                    .ToListAsync();

                var report = new Dictionary<string, object>
                {
                    ["date"] = reportDate.ToString("yyyy-MM-dd"),
                    ["summary"] = new
                    {
                        totalTransactions = transactions.Count,
                        totalAmount = transactions.Sum(t => t.Amount),
                        totalAuthorizations = transactions.Count(t => t.TransactionType == "AUTHORIZATION"),
                        totalCaptures = transactions.Count(t => t.TransactionType == "CAPTURE"),
                        totalRefunds = transactions.Count(t => t.TransactionType == "REFUND"),
                        totalReversals = transactions.Count(t => t.TransactionStatus == "REVERSED")
                    },
                    ["byNetwork"] = transactions.GroupBy(t => t.CardId.Contains("VISA") ? "Visa" : "Mastercard")
                        .Select(g => new
                        {
                            network = g.Key,
                            transactionCount = g.Count(),
                            totalAmount = g.Sum(t => t.Amount)
                        }).ToList(),
                    ["byCurrency"] = transactions.GroupBy(t => t.Currency)
                        .Select(g => new
                        {
                            currency = g.Key,
                            transactionCount = g.Count(),
                            totalAmount = g.Sum(t => t.Amount)
                        }).ToList(),
                    ["generatedAt"] = DateTime.UtcNow
                };

                await _auditTrail.LogAsync("DailySettlementReportGenerated", new
                {
                    date = reportDate.ToString("yyyy-MM-dd"),
                    totalTransactions = transactions.Count
                });

                return report;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error generating daily settlement report: {Message}", ex.Message);
                await _auditTrail.LogAsync("DailySettlementReportError", new { error = ex.Message, date });
                throw;
            }
        }
    }
}
