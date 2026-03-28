using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Security.Cryptography;
using System.Text;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using KoreNet.TreasuryGrant.Models;

namespace KoreNet.TreasuryGrant.Engines
{
    public interface ICostOfCapitalEngine
    {
        Task<CostOfCapitalResult> CalculateWACCAsync(
            double costOfDebt,
            double costOfEquity,
            double debtWeight,
            double equityWeight,
            double taxRate,
            CancellationToken ct = default);

        Task<CostOfCapitalResult> CalculateRiskFreeRatePlusSpreadAsync(
            double riskFreeRate,
            double creditSpread,
            CancellationToken ct = default);

        Task<CostOfCapitalResult> CalculateHurdleRateAsync(
            double riskFreeRate,
            double equityRiskPremium,
            double projectSpecificPremium,
            CancellationToken ct = default);

        Task<CostOfCapitalResult> CalculateSocialDiscountRateAsync(
            double pureTimePreference,
            double elasticityOfMarginalUtility,
            double growthRateOfConsumption,
            CancellationToken ct = default);

        Task<CostOfCapitalResult?> GetCalculationAsync(
            string calculationId,
            CancellationToken ct = default);

        Task<List<CostOfCapitalResult>> GetCalculationHistoryAsync(
            CancellationToken ct = default);
    }

    public class CostOfCapitalEngine : ICostOfCapitalEngine
    {
        private readonly ILogger<CostOfCapitalEngine> _logger;
        private readonly ConcurrentDictionary<string, CostOfCapitalResult> _calculations;

        public CostOfCapitalEngine(ILogger<CostOfCapitalEngine> logger)
        {
            _logger = logger;
            _calculations = new ConcurrentDictionary<string, CostOfCapitalResult>();

            _logger.LogInformation("CostOfCapitalEngine initialized - Version 7777.7.7");
        }

        public Task<CostOfCapitalResult> CalculateWACCAsync(
            double costOfDebt,
            double costOfEquity,
            double debtWeight,
            double equityWeight,
            double taxRate,
            CancellationToken ct = default)
        {
            ValidateWeights(debtWeight, equityWeight);
            ValidateRate(costOfDebt, nameof(costOfDebt));
            ValidateRate(costOfEquity, nameof(costOfEquity));
            ValidateRate(taxRate, nameof(taxRate));

            var wacc = (debtWeight * costOfDebt * (1 - taxRate)) + (equityWeight * costOfEquity);

            var calculationId = GenerateCalculationId("WACC");
            var result = new CostOfCapitalResult
            {
                CalculationId = calculationId,
                Method = CostOfCapitalMethod.WeightedAverageCostOfCapital,
                CostOfDebt = costOfDebt,
                CostOfEquity = costOfEquity,
                DebtWeight = debtWeight,
                EquityWeight = equityWeight,
                TaxRate = taxRate,
                CalculatedRate = Math.Round(wacc, 6),
                RateDescription = $"WACC = ({debtWeight:P1} x {costOfDebt:P2} x (1 - {taxRate:P2})) + ({equityWeight:P1} x {costOfEquity:P2}) = {wacc:P4}",
                CalculatedAt = DateTime.UtcNow,
                GenesisAnchorHash = ComputeAnchorHash(calculationId, wacc.ToString("F6")),
                InputParameters = new Dictionary<string, string>
                {
                    ["CostOfDebt"] = costOfDebt.ToString("F6"),
                    ["CostOfEquity"] = costOfEquity.ToString("F6"),
                    ["DebtWeight"] = debtWeight.ToString("F6"),
                    ["EquityWeight"] = equityWeight.ToString("F6"),
                    ["TaxRate"] = taxRate.ToString("F6")
                }
            };

            _calculations[calculationId] = result;

            _logger.LogInformation(
                "Calculated WACC {CalculationId}: {Rate:P4} (Debt: {DebtWeight:P1} @ {CostOfDebt:P2}, Equity: {EquityWeight:P1} @ {CostOfEquity:P2}, Tax: {TaxRate:P2})",
                calculationId, wacc, debtWeight, costOfDebt, equityWeight, costOfEquity, taxRate);

            return Task.FromResult(result);
        }

        public Task<CostOfCapitalResult> CalculateRiskFreeRatePlusSpreadAsync(
            double riskFreeRate,
            double creditSpread,
            CancellationToken ct = default)
        {
            ValidateRate(riskFreeRate, nameof(riskFreeRate));

            if (creditSpread < 0)
                throw new ArgumentOutOfRangeException(nameof(creditSpread), "Credit spread cannot be negative");

            var rate = riskFreeRate + creditSpread;

            var calculationId = GenerateCalculationId("RFRS");
            var result = new CostOfCapitalResult
            {
                CalculationId = calculationId,
                Method = CostOfCapitalMethod.RiskFreeRatePlusSpread,
                RiskFreeRate = riskFreeRate,
                CreditSpread = creditSpread,
                CalculatedRate = Math.Round(rate, 6),
                RateDescription = $"Risk-Free + Spread = {riskFreeRate:P4} + {creditSpread:P4} = {rate:P4}",
                CalculatedAt = DateTime.UtcNow,
                GenesisAnchorHash = ComputeAnchorHash(calculationId, rate.ToString("F6")),
                InputParameters = new Dictionary<string, string>
                {
                    ["RiskFreeRate"] = riskFreeRate.ToString("F6"),
                    ["CreditSpread"] = creditSpread.ToString("F6")
                }
            };

            _calculations[calculationId] = result;

            _logger.LogInformation(
                "Calculated Risk-Free+Spread {CalculationId}: {Rate:P4} (Rf: {RiskFree:P4}, Spread: {Spread:P4})",
                calculationId, rate, riskFreeRate, creditSpread);

            return Task.FromResult(result);
        }

        public Task<CostOfCapitalResult> CalculateHurdleRateAsync(
            double riskFreeRate,
            double equityRiskPremium,
            double projectSpecificPremium,
            CancellationToken ct = default)
        {
            ValidateRate(riskFreeRate, nameof(riskFreeRate));

            if (equityRiskPremium < 0)
                throw new ArgumentOutOfRangeException(nameof(equityRiskPremium), "Equity risk premium cannot be negative");

            if (projectSpecificPremium < 0)
                throw new ArgumentOutOfRangeException(nameof(projectSpecificPremium), "Project-specific premium cannot be negative");

            var hurdleRate = riskFreeRate + equityRiskPremium + projectSpecificPremium;

            var calculationId = GenerateCalculationId("HRDL");
            var result = new CostOfCapitalResult
            {
                CalculationId = calculationId,
                Method = CostOfCapitalMethod.HurdleRate,
                RiskFreeRate = riskFreeRate,
                EquityRiskPremium = equityRiskPremium,
                CalculatedRate = Math.Round(hurdleRate, 6),
                RateDescription = $"Hurdle Rate = {riskFreeRate:P4} + {equityRiskPremium:P4} + {projectSpecificPremium:P4} = {hurdleRate:P4}",
                CalculatedAt = DateTime.UtcNow,
                GenesisAnchorHash = ComputeAnchorHash(calculationId, hurdleRate.ToString("F6")),
                InputParameters = new Dictionary<string, string>
                {
                    ["RiskFreeRate"] = riskFreeRate.ToString("F6"),
                    ["EquityRiskPremium"] = equityRiskPremium.ToString("F6"),
                    ["ProjectSpecificPremium"] = projectSpecificPremium.ToString("F6")
                }
            };

            _calculations[calculationId] = result;

            _logger.LogInformation(
                "Calculated Hurdle Rate {CalculationId}: {Rate:P4}",
                calculationId, hurdleRate);

            return Task.FromResult(result);
        }

        public Task<CostOfCapitalResult> CalculateSocialDiscountRateAsync(
            double pureTimePreference,
            double elasticityOfMarginalUtility,
            double growthRateOfConsumption,
            CancellationToken ct = default)
        {
            if (pureTimePreference < 0 || pureTimePreference > 0.1)
                throw new ArgumentOutOfRangeException(nameof(pureTimePreference),
                    "Pure time preference should be between 0 and 0.1");

            if (elasticityOfMarginalUtility < 0 || elasticityOfMarginalUtility > 5)
                throw new ArgumentOutOfRangeException(nameof(elasticityOfMarginalUtility),
                    "Elasticity of marginal utility should be between 0 and 5");

            var sdr = pureTimePreference + (elasticityOfMarginalUtility * growthRateOfConsumption);

            var calculationId = GenerateCalculationId("SDR");
            var result = new CostOfCapitalResult
            {
                CalculationId = calculationId,
                Method = CostOfCapitalMethod.SocialDiscountRate,
                SocialDiscountRate = Math.Round(sdr, 6),
                CalculatedRate = Math.Round(sdr, 6),
                RateDescription = $"Ramsey SDR = {pureTimePreference:F4} + ({elasticityOfMarginalUtility:F2} x {growthRateOfConsumption:F4}) = {sdr:P4}",
                CalculatedAt = DateTime.UtcNow,
                GenesisAnchorHash = ComputeAnchorHash(calculationId, sdr.ToString("F6")),
                InputParameters = new Dictionary<string, string>
                {
                    ["PureTimePreference"] = pureTimePreference.ToString("F6"),
                    ["ElasticityOfMarginalUtility"] = elasticityOfMarginalUtility.ToString("F6"),
                    ["GrowthRateOfConsumption"] = growthRateOfConsumption.ToString("F6")
                }
            };

            _calculations[calculationId] = result;

            _logger.LogInformation(
                "Calculated Social Discount Rate {CalculationId}: {Rate:P4} (Ramsey equation)",
                calculationId, sdr);

            return Task.FromResult(result);
        }

        public Task<CostOfCapitalResult?> GetCalculationAsync(
            string calculationId,
            CancellationToken ct = default)
        {
            _calculations.TryGetValue(calculationId, out var result);
            return Task.FromResult(result);
        }

        public Task<List<CostOfCapitalResult>> GetCalculationHistoryAsync(
            CancellationToken ct = default)
        {
            var results = new List<CostOfCapitalResult>(_calculations.Values);
            results.Sort((a, b) => b.CalculatedAt.CompareTo(a.CalculatedAt));
            return Task.FromResult(results);
        }

        private void ValidateWeights(double debtWeight, double equityWeight)
        {
            if (debtWeight < 0 || debtWeight > 1)
                throw new ArgumentOutOfRangeException(nameof(debtWeight), "Debt weight must be between 0 and 1");

            if (equityWeight < 0 || equityWeight > 1)
                throw new ArgumentOutOfRangeException(nameof(equityWeight), "Equity weight must be between 0 and 1");

            if (Math.Abs(debtWeight + equityWeight - 1.0) > 0.001)
                throw new ArgumentException(
                    $"Debt weight ({debtWeight}) and equity weight ({equityWeight}) must sum to 1.0");
        }

        private void ValidateRate(double rate, string paramName)
        {
            if (rate < 0 || rate > 1)
                throw new ArgumentOutOfRangeException(paramName, $"{paramName} must be between 0 and 1");
        }

        private string GenerateCalculationId(string prefix)
        {
            return $"COC-{prefix}-{DateTime.UtcNow:yyyyMMddHHmmss}-{ComputeShortHash(Guid.NewGuid().ToString())}";
        }

        private string ComputeAnchorHash(string identifier, string content)
        {
            using var sha256 = SHA256.Create();
            var data = $"{identifier}|{content}|KORENET_COSTOFCAPITAL_V7";
            var hash = sha256.ComputeHash(Encoding.UTF8.GetBytes(data));
            return Convert.ToHexString(hash);
        }

        private string ComputeShortHash(string input)
        {
            using var sha256 = SHA256.Create();
            var hash = sha256.ComputeHash(Encoding.UTF8.GetBytes(input));
            return Convert.ToHexString(hash)[..8].ToUpper();
        }
    }
}
