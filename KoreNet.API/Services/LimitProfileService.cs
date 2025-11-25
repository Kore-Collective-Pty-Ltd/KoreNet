using System;
using System.Collections.Generic;
using System.Threading.Tasks;
using KoreNet.API.Models;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Services
{
    public interface ILimitProfileService
    {
        Task<AccountLimitConfiguration> GetLimitConfigurationAsync(AccountLimitLevel level, string entityName, bool isKoreCollective = false, string currency = "ZAR");
        Task<CreditLineDetails> CreateCreditLineAsync(string accountId, decimal amount, string currency);
    }

    public class LimitProfileService : ILimitProfileService
    {
        private readonly ILogger<LimitProfileService> _logger;

        public LimitProfileService(ILogger<LimitProfileService> logger)
        {
            _logger = logger;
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
            _logger.LogInformation("Creating credit line for account {AccountId}: {Amount} {Currency}",
                accountId, amount, currency);

            var creditLineId = $"CL-{Guid.NewGuid():N}";
            var now = DateTime.UtcNow;

            var creditLine = new CreditLineDetails
            {
                CreditLineId = creditLineId,
                Amount = amount,
                Currency = currency,
                InterestRate = 0.0m, // Preferential rate for institutional clients
                Status = "APPROVED",
                ApprovedAt = now,
                ExpiresAt = now.AddYears(5) // 5-year credit facility
            };

            _logger.LogInformation("Credit line created: {CreditLineId} for {Amount} {Currency}",
                creditLineId, amount, currency);

            return await Task.FromResult(creditLine);
        }
    }
}
