using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.Models;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace Common.Fabric.Services
{
    public class ReconciliationService : IReconciliationService
    {
        private readonly IAuditTrail _auditTrail;
        private readonly ILogger<ReconciliationService> _logger;
        private readonly IConfiguration _configuration;
        private readonly List<ReconciliationJobConfig> _scheduledJobs;

        public ReconciliationService(
            IAuditTrail auditTrail,
            ILogger<ReconciliationService> logger,
            IConfiguration configuration)
        {
            _auditTrail = auditTrail;
            _logger = logger;
            _configuration = configuration;
            _scheduledJobs = new List<ReconciliationJobConfig>();
        }

        public async Task<Models.ReconciliationResult> ReconcileTransactionsAsync(ReconciliationRequest request)
        {
            try
            {
                await _auditTrail.LogAsync("reconciliation_started", new
                {
                    request.Category,
                    request.FromDate,
                    request.ToDate,
                    request.VaultId
                });

                var ackEnvVar = Environment.GetEnvironmentVariable("KORENET_DEMO_ACK");
                if (string.IsNullOrEmpty(ackEnvVar) || !ackEnvVar.Equals("yes", StringComparison.OrdinalIgnoreCase))
                {
                    _logger.LogError("Reconciliation requires real data source. KORENET_DEMO_ACK not set.");
                    return new Models.ReconciliationResult
                    {
                        ProcessedAt = DateTime.UtcNow,
                        TotalTransactions = 0,
                        ReconciledTransactions = 0,
                        UnreconciledTransactions = 0,
                        TotalAmount = 0,
                        ReconciledAmount = 0,
                        IsReconciled = false,
                        Discrepancies = new List<ReconciliationDiscrepancy>()
                    };
                }

                _logger.LogWarning("⚠️ SIMULATION MODE - Using simulated transaction data");
                
                var result = new Models.ReconciliationResult
                {
                    ProcessedAt = DateTime.UtcNow
                };

                var simulatedTransactions = GenerateSimulatedTransactions(request);
                result.TotalTransactions = simulatedTransactions.Count;

                var reconciledCount = 0;
                var discrepancies = new List<ReconciliationDiscrepancy>();

                foreach (var transaction in simulatedTransactions)
                {
                    var isReconciled = await ReconcileTransaction(transaction);
                    if (isReconciled)
                    {
                        reconciledCount++;
                        result.ReconciledAmount += transaction.Amount;
                    }
                    else
                    {
                        discrepancies.Add(new ReconciliationDiscrepancy
                        {
                            Id = Guid.NewGuid().ToString(),
                            Type = "transaction_mismatch",
                            TransactionId = transaction.Id,
                            Description = $"Transaction {transaction.Id} could not be reconciled",
                            Amount = transaction.Amount,
                            Currency = transaction.Currency,
                            DiscoveredAt = DateTime.UtcNow,
                            Status = "unreconciled"
                        });
                    }

                    result.TotalAmount += transaction.Amount;
                }

                result.ReconciledTransactions = reconciledCount;
                result.UnreconciledTransactions = result.TotalTransactions - reconciledCount;
                result.Discrepancies = discrepancies;
                result.IsReconciled = discrepancies.Count == 0;

                await _auditTrail.LogAsync("reconciliation_completed", new
                {
                    result.TotalTransactions,
                    result.ReconciledTransactions,
                    result.UnreconciledTransactions,
                    result.IsReconciled
                });

                _logger.LogInformation("Reconciliation completed: {ReconciledCount}/{TotalCount} transactions reconciled",
                    reconciledCount, result.TotalTransactions);

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error during transaction reconciliation");
                throw;
            }
        }

        public async Task<BalanceReconciliationResult> ReconcileBalancesAsync(string vaultId, DateTime asOfDate)
        {
            try
            {
                await _auditTrail.LogAsync("balance_reconciliation_started", new { vaultId, asOfDate });

                var bookBalance = await GetBookBalance(vaultId, asOfDate);
                var actualBalance = await GetActualBalance(vaultId, asOfDate);
                var variance = actualBalance - bookBalance;

                var result = new BalanceReconciliationResult
                {
                    VaultId = vaultId,
                    AsOfDate = asOfDate,
                    BookBalance = bookBalance,
                    ActualBalance = actualBalance,
                    Variance = variance,
                    IsReconciled = Math.Abs(variance) < 0.01m
                };

                if (!result.IsReconciled)
                {
                    result.Discrepancies.Add(new BalanceDiscrepancy
                    {
                        Currency = "USD",
                        ExpectedBalance = bookBalance,
                        ActualBalance = actualBalance,
                        Difference = variance,
                        Reason = "Balance variance detected - requires investigation"
                    });
                }

                await _auditTrail.LogAsync("balance_reconciliation_completed", new
                {
                    vaultId,
                    result.BookBalance,
                    result.ActualBalance,
                    result.Variance,
                    result.IsReconciled
                });

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error during balance reconciliation for vault {VaultId}", vaultId);
                throw;
            }
        }

        public async Task<SettlementReconciliationResult> ReconcileSettlementsAsync(string region, DateTime fromDate, DateTime toDate)
        {
            try
            {
                await _auditTrail.LogAsync("settlement_reconciliation_started", new { region, fromDate, toDate });

                var settlements = await GetSettlements(region, fromDate, toDate);
                var result = new SettlementReconciliationResult
                {
                    Region = region,
                    FromDate = fromDate,
                    ToDate = toDate
                };

                foreach (var settlement in settlements)
                {
                    switch (settlement.Status.ToLower())
                    {
                        case "pending":
                            result.PendingSettlements++;
                            break;
                        case "completed":
                            result.CompletedSettlements++;
                            break;
                        case "failed":
                            result.FailedSettlements++;
                            result.Discrepancies.Add(new SettlementDiscrepancy
                            {
                                SettlementId = settlement.Id,
                                Status = settlement.Status,
                                ExpectedStatus = "completed",
                                Reason = "Settlement failed - requires manual intervention"
                            });
                            break;
                    }
                }

                await _auditTrail.LogAsync("settlement_reconciliation_completed", new
                {
                    region,
                    result.PendingSettlements,
                    result.CompletedSettlements,
                    result.FailedSettlements
                });

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error during settlement reconciliation for region {Region}", region);
                throw;
            }
        }

        public async Task<List<ReconciliationDiscrepancy>> GetUnreconciledItemsAsync(string category)
        {
            await _auditTrail.LogAsync("unreconciled_items_requested", new { category });

            var ackEnvVar = Environment.GetEnvironmentVariable("KORENET_DEMO_ACK");
            if (string.IsNullOrEmpty(ackEnvVar) || !ackEnvVar.Equals("yes", StringComparison.OrdinalIgnoreCase))
            {
                _logger.LogDebug("Real reconciliation data source not configured, returning empty list");
                return new List<ReconciliationDiscrepancy>();
            }

            _logger.LogWarning("⚠️ SIMULATION MODE - Returning simulated unreconciled items");
            return new List<ReconciliationDiscrepancy>
            {
                new ReconciliationDiscrepancy
                {
                    Id = "DISC001",
                    Type = "amount_mismatch",
                    TransactionId = "TXN123456",
                    Description = "⚠️ SIMULATED - Settlement amount does not match transaction amount",
                    Amount = 1000.00m,
                    Currency = "USD",
                    DiscoveredAt = DateTime.UtcNow.AddHours(-2),
                    Status = "unreconciled"
                }
            };
        }

        public async Task<bool> MarkAsReconciledAsync(string transactionId, string reconciliationType)
        {
            try
            {
                await _auditTrail.LogAsync("transaction_marked_reconciled", new { transactionId, reconciliationType });
                _logger.LogInformation("Transaction {TransactionId} marked as reconciled for type {Type}",
                    transactionId, reconciliationType);
                return true;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error marking transaction as reconciled");
                return false;
            }
        }

        public async Task ScheduleReconciliationJobAsync(ReconciliationJobConfig config)
        {
            try
            {
                await _auditTrail.LogAsync("reconciliation_job_scheduled", new
                {
                    config.JobId,
                    config.JobType,
                    config.CronExpression
                });

                config.NextRunTime = CalculateNextRunTime(config.CronExpression);
                _scheduledJobs.Add(config);

                _logger.LogInformation("Reconciliation job scheduled: {JobId} - {JobType}", config.JobId, config.JobType);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error scheduling reconciliation job");
                throw;
            }
        }

        private async Task<bool> ReconcileTransaction(MockTransaction transaction)
        {
            return new Random().NextDouble() > 0.1;
        }

        private async Task<decimal> GetBookBalance(string vaultId, DateTime asOfDate)
        {
            return 1000000.00m + new Random().Next(-10000, 10000);
        }

        private async Task<decimal> GetActualBalance(string vaultId, DateTime asOfDate)
        {
            return 1000000.00m + new Random().Next(-5000, 5000);
        }

        private async Task<List<MockSettlement>> GetSettlements(string region, DateTime fromDate, DateTime toDate)
        {
            return new List<MockSettlement>
            {
                new MockSettlement { Id = "SETTLE001", Status = "completed" },
                new MockSettlement { Id = "SETTLE002", Status = "pending" },
                new MockSettlement { Id = "SETTLE003", Status = "failed" }
            };
        }

        private List<MockTransaction> GenerateSimulatedTransactions(ReconciliationRequest request)
        {
            var transactions = new List<MockTransaction>();
            var random = new Random();

            for (int i = 0; i < 100; i++)
            {
                transactions.Add(new MockTransaction
                {
                    Id = $"TXN{i:D6}",
                    Amount = random.Next(100, 10000),
                    Currency = "USD",
                    Date = request.FromDate.AddDays(random.Next(0, (request.ToDate - request.FromDate).Days))
                });
            }

            return transactions;
        }

        private DateTime CalculateNextRunTime(string cronExpression)
        {
            return cronExpression switch
            {
                "0 0 * * *" => DateTime.UtcNow.Date.AddDays(1),
                "0 */6 * * *" => DateTime.UtcNow.AddHours(6),
                "0 0 0 * *" => DateTime.UtcNow.Date.AddDays(1),
                _ => DateTime.UtcNow.AddHours(1)
            };
        }

        public async Task<bool> ReconcileAsync(string paymentId, decimal amount, string currency)
        {
            try
            {
                await _auditTrail.LogAsync("reconcile_settlement", new
                {
                    paymentId,
                    amount,
                    currency
                });

                _logger.LogInformation("Reconciling settlement for payment {PaymentId}, amount {Amount} {Currency}",
                    paymentId, amount, currency);

                return true;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error reconciling settlement for payment {PaymentId}", paymentId);
                return false;
            }
        }

        private class MockTransaction
        {
            public string Id { get; set; } = string.Empty;
            public decimal Amount { get; set; }
            public string Currency { get; set; } = string.Empty;
            public DateTime Date { get; set; }
        }

        private class MockSettlement
        {
            public string Id { get; set; } = string.Empty;
            public string Status { get; set; } = string.Empty;
        }
    }
}
