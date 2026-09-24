using System;
using System.Collections.Generic;
using System.Threading.Tasks;
using KoreNet.API.Models;
using Microsoft.Extensions.Logging;
using Fabric.Data.Data;
using Fabric.Data.Data.Models;
using Microsoft.EntityFrameworkCore;

namespace KoreNet.API.Services
{
    public interface ILimitProfileService
    {
        Task<AccountLimitConfiguration> GetLimitConfigurationAsync(AccountLimitLevel level, string entityName, bool isKoreCollective = false, string currency = "ZAR");
        Task<CreditLineDetails> CreateCreditLineAsync(string accountId, decimal amount, string currency);
        Task<CreditLineDetails> CreateCreditLineAsync(string accountId, string accountType, decimal amount, string currency, string? operationKoreId = null, string? bankName = null, string? bankSwiftCode = null, string? accountNumber = null);
        Task<CreditLineEntity?> GetCreditLineAsync(string creditLineId);
        Task<CreditLineEntity?> GetCreditLineByAccountIdAsync(string accountId);
        Task<bool> RecordDrawdownAsync(string creditLineId, decimal amount, string currency, string? linkedTransferId = null, string? operationKoreId = null);
        Task<bool> RecordRepaymentAsync(string creditLineId, decimal amount, string currency, string? linkedTransferId = null, string? operationKoreId = null);
        Task<decimal> GetAvailableCreditAsync(string creditLineId);
    }

    public class LimitProfileService : ILimitProfileService
    {
        internal const string PendingApprovalStatus = "PENDING_APPROVAL";
        internal const string ApprovedStatus = "APPROVED";

        private readonly ILogger<LimitProfileService> _logger;
        private readonly FabricDbContext _dbContext;

        public LimitProfileService(ILogger<LimitProfileService> logger, FabricDbContext dbContext)
        {
            _logger = logger;
            _dbContext = dbContext;
        }

        /// <summary>
        /// A credit line is drawable only once an approver has moved it to APPROVED; creation alone never suffices.
        /// </summary>
        internal static bool IsDrawable(CreditLineEntity creditLine, out string rejectionReason)
        {
            if (!string.Equals(creditLine.Status, ApprovedStatus, StringComparison.Ordinal))
            {
                rejectionReason = $"status is {creditLine.Status}, not {ApprovedStatus}";
                return false;
            }

            if (!creditLine.IsActive)
            {
                rejectionReason = "credit line is not active";
                return false;
            }

            if (!creditLine.IsSpendable)
            {
                rejectionReason = "credit line is not spendable";
                return false;
            }

            if (creditLine.ExpiresAt <= DateTime.UtcNow)
            {
                rejectionReason = "credit line has expired";
                return false;
            }

            rejectionReason = string.Empty;
            return true;
        }

        public async Task<AccountLimitConfiguration> GetLimitConfigurationAsync(
            AccountLimitLevel level, 
            string entityName, 
            bool isKoreCollective = false,
            string currency = "ZAR")
        {
            _logger.LogInformation("Getting limit configuration for level {Level}, entity {EntityName}, isKoreCollective: {IsKoreCollective}, currency: {Currency}",
                level, entityName, isKoreCollective, currency);

            if (isKoreCollective || entityName.Contains("Kore Collective", StringComparison.OrdinalIgnoreCase))
            {
                _logger.LogInformation("Applying ULTRA-HIGH sovereign-level limits for Kore Collective Pty Ltd in {Currency}", currency);
                
                if (currency.Equals("USD", StringComparison.OrdinalIgnoreCase))
                {
                    return await Task.FromResult(new AccountLimitConfiguration
                    {
                        Level = level,
                        DailyTransactionLimit = 100_000_000_000m, // 100B USD
                        MonthlyTransactionLimit = 2_000_000_000_000m, // 2T USD
                        PerTransactionLimit = 50_000_000_000m, // 50B USD
                        AnnualLimit = 20_000_000_000_000m, // 20T USD
                        Currency = "USD"
                    });
                }
                
                return await Task.FromResult(new AccountLimitConfiguration
                {
                    Level = level,
                    DailyTransactionLimit = 100_000_000_000m, // 100B ZAR
                    MonthlyTransactionLimit = 2_000_000_000_000m, // 2T ZAR
                    PerTransactionLimit = 50_000_000_000m, // 50B ZAR
                    AnnualLimit = 20_000_000_000_000m, // 20T ZAR
                    Currency = "ZAR"
                });
            }

            return level switch
            {
                AccountLimitLevel.Level28 => await Task.FromResult(new AccountLimitConfiguration
                {
                    Level = level,
                    DailyTransactionLimit = 500_000_000m, // 500M ZAR
                    MonthlyTransactionLimit = 10_000_000_000m, // 10B ZAR
                    PerTransactionLimit = 1_000_000_000m, // 1B ZAR
                    AnnualLimit = 100_000_000_000m, // 100B ZAR
                    Currency = "ZAR"
                }),
                AccountLimitLevel.Level27 => await Task.FromResult(new AccountLimitConfiguration
                {
                    Level = level,
                    DailyTransactionLimit = 300_000_000m, // 300M ZAR
                    MonthlyTransactionLimit = 5_000_000_000m, // 5B ZAR
                    PerTransactionLimit = 500_000_000m, // 500M ZAR
                    AnnualLimit = 50_000_000_000m, // 50B ZAR
                    Currency = "ZAR"
                }),
                AccountLimitLevel.Level26 => await Task.FromResult(new AccountLimitConfiguration
                {
                    Level = level,
                    DailyTransactionLimit = 200_000_000m, // 200M ZAR
                    MonthlyTransactionLimit = 3_000_000_000m, // 3B ZAR
                    PerTransactionLimit = 300_000_000m, // 300M ZAR
                    AnnualLimit = 30_000_000_000m, // 30B ZAR
                    Currency = "ZAR"
                }),
                AccountLimitLevel.Level25 => await Task.FromResult(new AccountLimitConfiguration
                {
                    Level = level,
                    DailyTransactionLimit = 100_000_000m, // 100M ZAR
                    MonthlyTransactionLimit = 1_000_000_000m, // 1B ZAR
                    PerTransactionLimit = 200_000_000m, // 200M ZAR
                    AnnualLimit = 10_000_000_000m, // 10B ZAR
                    Currency = "ZAR"
                }),
                _ => throw new ArgumentException($"Unsupported limit level: {level}")
            };
        }

        public async Task<CreditLineDetails> CreateCreditLineAsync(string accountId, decimal amount, string currency)
        {
            return await CreateCreditLineAsync(accountId, "CORPORATE", amount, currency);
        }

        public async Task<CreditLineDetails> CreateCreditLineAsync(
            string accountId, 
            string accountType, 
            decimal amount, 
            string currency, 
            string? operationKoreId = null,
            string? bankName = null,
            string? bankSwiftCode = null,
            string? accountNumber = null)
        {
            var creditLineId = $"CRED-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
            _logger.LogInformation("Creating credit line for account {AccountId} ({AccountType}): {Amount} {Currency}",
                accountId, accountType, amount, currency);

            var now = DateTime.UtcNow;

            var entity = new CreditLineEntity
            {
                Id = creditLineId,
                AccountId = accountId,
                AccountType = accountType,
                LimitAmount = amount,
                Currency = currency,
                UsedAmount = 0m,
                // Nothing is drawable until an approver moves the line to APPROVED.
                AvailableAmount = 0m,
                InterestRate = 0.0m,
                Status = PendingApprovalStatus,
                ExpiresAt = now.AddYears(5), // 5-year credit facility
                CreatedAt = now,
                UpdatedAt = now,
                OperationKoreId = operationKoreId,
                BankName = bankName,
                BankSwiftCode = bankSwiftCode,
                AccountNumber = accountNumber,
                IsActive = true,
                IsSpendable = false,
                IsCallable = false,
                IsMonetisable = false,
                IsTradable = false
            };

            _dbContext.CreditLines.Add(entity);
            await _dbContext.SaveChangesAsync();

            _logger.LogInformation(
                "Credit line persisted awaiting approval: {CreditLineId} for {Amount} {Currency}",
                creditLineId, amount, currency);

            return new CreditLineDetails
            {
                CreditLineId = creditLineId,
                Amount = amount,
                Currency = currency,
                InterestRate = 0.0m,
                Status = PendingApprovalStatus,
                ExpiresAt = now.AddYears(5)
            };
        }

        public async Task<CreditLineEntity?> GetCreditLineAsync(string creditLineId)
        {
            return await _dbContext.CreditLines
                .FirstOrDefaultAsync(cl => cl.Id == creditLineId);
        }

        public async Task<CreditLineEntity?> GetCreditLineByAccountIdAsync(string accountId)
        {
            return await _dbContext.CreditLines
                .Where(cl => cl.AccountId == accountId && cl.IsActive)
                .OrderByDescending(cl => cl.CreatedAt)
                .FirstOrDefaultAsync();
        }

        public async Task<bool> RecordDrawdownAsync(
            string creditLineId, 
            decimal amount, 
            string currency, 
            string? linkedTransferId = null,
            string? operationKoreId = null)
        {
            var creditLine = await GetCreditLineAsync(creditLineId);
            if (creditLine == null)
            {
                _logger.LogWarning("Credit line {CreditLineId} not found for drawdown", creditLineId);
                return false;
            }

            if (!IsDrawable(creditLine, out var rejectionReason))
            {
                _logger.LogWarning(
                    "Drawdown rejected for credit line {CreditLineId}: {Reason}",
                    creditLineId, rejectionReason);
                return false;
            }

            if (amount <= 0m)
            {
                _logger.LogWarning(
                    "Drawdown rejected for credit line {CreditLineId}: non-positive amount",
                    creditLineId);
                return false;
            }

            if (!string.Equals(creditLine.Currency, currency, StringComparison.OrdinalIgnoreCase))
            {
                _logger.LogWarning(
                    "Drawdown rejected for credit line {CreditLineId}: currency mismatch",
                    creditLineId);
                return false;
            }

            if (creditLine.AvailableAmount < amount)
            {
                _logger.LogWarning("Insufficient credit available. Requested: {Amount}, Available: {Available}",
                    amount, creditLine.AvailableAmount);
                return false;
            }

            // Record transaction
            var transaction = new CreditLineTransactionEntity
            {
                CreditLineId = creditLineId,
                TransactionType = "DRAW",
                Amount = amount,
                Currency = currency,
                LinkedTransferId = linkedTransferId,
                Status = "POSTED",
                CreatedAt = DateTime.UtcNow,
                PostedAt = DateTime.UtcNow,
                OperationKoreId = operationKoreId,
                Description = $"Credit line drawdown: {amount} {currency}"
            };

            _dbContext.CreditLineTransactions.Add(transaction);

            // Update credit line
            creditLine.UsedAmount += amount;
            creditLine.AvailableAmount = creditLine.LimitAmount - creditLine.UsedAmount;
            creditLine.UpdatedAt = DateTime.UtcNow;

            await _dbContext.SaveChangesAsync();

            _logger.LogInformation("Recorded drawdown of {Amount} {Currency} on credit line {CreditLineId}. Available: {Available}",
                amount, currency, creditLineId, creditLine.AvailableAmount);

            return true;
        }

        public async Task<bool> RecordRepaymentAsync(
            string creditLineId, 
            decimal amount, 
            string currency, 
            string? linkedTransferId = null,
            string? operationKoreId = null)
        {
            var creditLine = await GetCreditLineAsync(creditLineId);
            if (creditLine == null)
            {
                _logger.LogWarning("Credit line {CreditLineId} not found for repayment", creditLineId);
                return false;
            }

            // Record transaction
            var transaction = new CreditLineTransactionEntity
            {
                CreditLineId = creditLineId,
                TransactionType = "REPAYMENT",
                Amount = amount,
                Currency = currency,
                LinkedTransferId = linkedTransferId,
                Status = "POSTED",
                CreatedAt = DateTime.UtcNow,
                PostedAt = DateTime.UtcNow,
                OperationKoreId = operationKoreId,
                Description = $"Credit line repayment: {amount} {currency}"
            };

            _dbContext.CreditLineTransactions.Add(transaction);

            // Update credit line
            creditLine.UsedAmount = Math.Max(0, creditLine.UsedAmount - amount);
            creditLine.AvailableAmount = creditLine.LimitAmount - creditLine.UsedAmount;
            creditLine.UpdatedAt = DateTime.UtcNow;

            await _dbContext.SaveChangesAsync();

            _logger.LogInformation("Recorded repayment of {Amount} {Currency} on credit line {CreditLineId}. Available: {Available}",
                amount, currency, creditLineId, creditLine.AvailableAmount);

            return true;
        }

        public async Task<decimal> GetAvailableCreditAsync(string creditLineId)
        {
            var creditLine = await GetCreditLineAsync(creditLineId);
            return creditLine?.AvailableAmount ?? 0m;
        }
    }
}
