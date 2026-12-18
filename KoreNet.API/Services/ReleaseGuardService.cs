using System;
using System.Collections.Generic;
using System.Linq;
using System.Text.Json;
using Microsoft.Extensions.Configuration;

namespace KoreNet.API.Services
{
    public interface IReleaseGuardService
    {
        void ValidateSingleRelease(string targetId, string type, string currency, decimal amount, decimal? currentBalance = null);
        void ValidateBatch(IEnumerable<ReleaseItem> items);
    }

    public record ReleaseItem(string TargetId, string Type, string Currency, decimal Amount, decimal? CurrentBalance);

    internal class PreservationConfig
    {
        public string? Type { get; set; }
        public string? Bank { get; set; }
        public string? AccountNumber { get; set; }
        public string[]? Swift { get; set; }
        public string? Id { get; set; }
        public long? Capacity { get; set; }
        public Dictionary<string, decimal>? Currencies { get; set; }
    }

    public class ReleaseGuardService : IReleaseGuardService
    {
        private readonly List<PreservationConfig> _configs;

        public ReleaseGuardService(IConfiguration cfg)
        {
            var json = cfg["PRESERVE_ESCROW_ACCOUNTS"];
            if (!string.IsNullOrWhiteSpace(json))
            {
                try
                {
                    _configs = JsonSerializer.Deserialize<List<PreservationConfig>>(json) ?? Defaults();
                }
                catch
                {
                    _configs = Defaults();
                }
            }
            else
            {
                _configs = Defaults();
            }
        }

        public void ValidateSingleRelease(string targetId, string type, string currency, decimal amount, decimal? currentBalance = null)
        {
            currency = currency.ToUpperInvariant();
            var matches = _configs.Where(c =>
                string.Equals(c.Type, type, StringComparison.OrdinalIgnoreCase) &&
                (string.Equals(c.Id, targetId, StringComparison.OrdinalIgnoreCase) ||
                 string.Equals(c.AccountNumber, targetId, StringComparison.OrdinalIgnoreCase)))
                .ToList();

            foreach (var cfg in matches)
            {
                if (cfg.Currencies != null && cfg.Currencies.TryGetValue(currency, out var minPreserve))
                {
                    if (currentBalance.HasValue)
                    {
                        var post = currentBalance.Value - amount;
                        if (post < minPreserve)
                            throw new PreservationViolationException(targetId, currency, minPreserve, post);
                    }
                    else
                    {
                        if (amount > 0 && minPreserve > 0)
                            throw new PreservationViolationException(targetId, currency, minPreserve, null);
                    }
                }

                if (cfg.Capacity.HasValue && amount > cfg.Capacity.Value)
                {
                    throw new PreservationViolationException(targetId, currency, cfg.Capacity.Value, null, capacityBreach: true);
                }
            }
        }

        public void ValidateBatch(IEnumerable<ReleaseItem> items)
        {
            foreach (var it in items)
            {
                ValidateSingleRelease(it.TargetId, it.Type, it.Currency, it.Amount, it.CurrentBalance);
            }

            var byBridge = items.Where(i => string.Equals(i.Type, "bridge", StringComparison.OrdinalIgnoreCase))
                                .GroupBy(i => i.TargetId);
            foreach (var grp in byBridge)
            {
                var cfg = _configs.FirstOrDefault(c => string.Equals(c.Type, "bridge", StringComparison.OrdinalIgnoreCase) && string.Equals(c.Id, grp.Key, StringComparison.OrdinalIgnoreCase));
                if (cfg?.Capacity is long cap)
                {
                    var sum = grp.Sum(i => i.Amount);
                    if (sum > cap)
                        throw new PreservationViolationException(grp.Key, "MULTI", cap, null, capacityBreach: true);
                }
            }
        }

        private static List<PreservationConfig> Defaults()
        {
            return new List<PreservationConfig>
            {
                new PreservationConfig
                {
                    Type = "nostro",
                    Bank = "Investec",
                    AccountNumber = "50023258486",
                    Swift = new []{ "IVESZAJJXXX", "INVEZAJJ" },
                    Currencies = new Dictionary<string, decimal> { { "ZAR", decimal.MaxValue } }
                },
                new PreservationConfig
                {
                    Type = "nostro",
                    Bank = "Investec",
                    AccountNumber = "INVESTEC-NOSTRO-MARJORIE-ESCROW-20B",
                    Swift = new []{ "IVESZAJJ", "IVESZAJJXXX", "INVEZAJJ" },
                    Currencies = new Dictionary<string, decimal> { { "USD", 20_000_000_000 } }
                },
                new PreservationConfig
                {
                    Type = "nostro",
                    Bank = "Investec",
                    AccountNumber = "INVESTEC-NOSTRO-MARJORIE-20B",
                    Swift = new []{ "IVESZAJJ", "IVESZAJJXXX", "INVEZAJJ" },
                    Currencies = new Dictionary<string, decimal> { { "USD", 20_000_000_000 } }
                },
                new PreservationConfig
                {
                    Type = "escrow",
                    Id = "INVESTEC-20B-USD",
                    Bank = "Investec",
                    Swift = new []{ "IVESZAJJ", "IVESZAJJXXX", "INVEZAJJ" },
                    Currencies = new Dictionary<string, decimal> { { "USD", 20_000_000_000 } }
                },
                new PreservationConfig
                {
                    Type = "bridge",
                    Id = "BOC_VALE_LIQUIDITY_BRIDGE",
                    Capacity = 700_000_000,
                    Currencies = new Dictionary<string, decimal>
                    {
                        { "DCCNY", 400_000_000 },
                        { "USD", 150_000_000 },
                        { "ZAR", 100_000_000 },
                        { "CNY", 50_000_000 }
                    }
                },
                new PreservationConfig
                {
                    Type = "vault",
                    Id = "Vault_BOC_CBDC_Reserve",
                    Currencies = new Dictionary<string, decimal> { { "DCCNY", 700_000_000 } }
                },
                new PreservationConfig
                {
                    Type = "vault",
                    Id = "Vault_BOC_Institutional",
                    Currencies = new Dictionary<string, decimal> { { "CNY", 100_000_000_000 } }
                },
                new PreservationConfig
                {
                    Type = "escrow",
                    Id = "BOC-ESCROW-20B-USD",
                    Bank = "Bank of China",
                    Swift = new []{ "BKCHCNBJ" },
                    Currencies = new Dictionary<string, decimal> { { "USD", 20_000_000_000 } }
                },
                new PreservationConfig
                {
                    Type = "escrow",
                    Id = "BOC-ESCROW-MARJORIE-20B-USD",
                    Bank = "Bank of China",
                    Swift = new []{ "BKCHCNBJ" },
                    Currencies = new Dictionary<string, decimal> { { "USD", 20_000_000_000 } }
                },
                new PreservationConfig
                {
                    Type = "escrow",
                    Id = "BOC-20B-USD",
                    Bank = "Bank of China",
                    Swift = new []{ "BKCHCNBJ" },
                    Currencies = new Dictionary<string, decimal> { { "USD", 20_000_000_000 } }
                }
            };
        }
    }

    public class PreservationViolationException : Exception
    {
        public string TargetId { get; }
        public string Currency { get; }
        public decimal Threshold { get; }
        public decimal? PostBalance { get; }
        public bool CapacityBreach { get; }

        public PreservationViolationException(string targetId, string currency, decimal threshold, decimal? postBalance, bool capacityBreach = false)
            : base(BuildMessage(targetId, currency, threshold, postBalance, capacityBreach))
        {
            TargetId = targetId;
            Currency = currency;
            Threshold = threshold;
            PostBalance = postBalance;
            CapacityBreach = capacityBreach;
        }

        private static string BuildMessage(string targetId, string currency, decimal threshold, decimal? postBalance, bool capacityBreach)
        {
            if (capacityBreach)
                return $"Capacity breach for {targetId}: attempted exceeds cap {threshold}.";
            if (postBalance.HasValue)
                return $"Preservation breach for {targetId} {currency}: post-balance {postBalance} would fall below minimum {threshold}.";
            return $"Potential preservation breach for {targetId} {currency}: insufficient balance context to allow debit without violating minimum {threshold}.";
        }
    }
}
