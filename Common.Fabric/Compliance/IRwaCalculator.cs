using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;

namespace Common.Fabric.Compliance
{
    public interface IRwaCalculator
    {
        Task<decimal> GetBetaAsync(string assetType, string jurisdiction, CancellationToken ct = default);
    }

    /// <summary>
    /// Production-ready Risk-Weighted Assets (RWA) Calculator implementing Basel III/IV standards.
    /// Calculates risk weights (beta) for different asset types and jurisdictions.
    /// </summary>
    public class RwaCalculator : IRwaCalculator
    {
        private readonly ILogger<RwaCalculator>? _logger;

        // Basel III/IV standardized risk weights by asset type
        private static readonly Dictionary<string, decimal> StandardRiskWeights = new(StringComparer.OrdinalIgnoreCase)
        {
            // Sovereign exposures (0% for high-quality sovereigns)
            ["sovereign_aaa"] = 0.00m,
            ["sovereign_aa"] = 0.00m,
            ["sovereign_a"] = 0.20m,
            ["sovereign_bbb"] = 0.50m,
            ["sovereign_bb"] = 1.00m,
            ["sovereign_below_bb"] = 1.50m,
            ["sovereign_unrated"] = 1.00m,

            // Bank exposures
            ["bank_aaa"] = 0.20m,
            ["bank_aa"] = 0.20m,
            ["bank_a"] = 0.50m,
            ["bank_bbb"] = 0.50m,
            ["bank_bb"] = 1.00m,
            ["bank_below_bb"] = 1.50m,
            ["bank_unrated"] = 0.50m,

            // Corporate exposures
            ["corporate_aaa"] = 0.20m,
            ["corporate_aa"] = 0.20m,
            ["corporate_a"] = 0.50m,
            ["corporate_bbb"] = 1.00m,
            ["corporate_bb"] = 1.00m,
            ["corporate_below_bb"] = 1.50m,
            ["corporate_unrated"] = 1.00m,

            // Retail exposures
            ["retail_mortgage"] = 0.35m,
            ["retail_revolving"] = 0.75m,
            ["retail_other"] = 0.75m,

            // Real estate
            ["commercial_real_estate"] = 1.00m,
            ["residential_real_estate"] = 0.35m,

            // Equity and other
            ["equity_listed"] = 1.00m,
            ["equity_unlisted"] = 1.50m,
            ["securitization_senior"] = 0.20m,
            ["securitization_mezzanine"] = 0.50m,
            ["securitization_junior"] = 1.00m,

            // Default
            ["default"] = 1.00m
        };

        // Jurisdiction-specific adjustments (multipliers)
        private static readonly Dictionary<string, decimal> JurisdictionMultipliers = new(StringComparer.OrdinalIgnoreCase)
        {
            // G20 countries with strong regulatory frameworks
            ["US"] = 1.00m,
            ["UK"] = 1.00m,
            ["EU"] = 1.00m,
            ["DE"] = 1.00m,
            ["FR"] = 1.00m,
            ["JP"] = 1.00m,
            ["CA"] = 1.00m,
            ["AU"] = 1.00m,
            ["CH"] = 1.00m,
            ["SG"] = 1.00m,
            ["HK"] = 1.00m,

            // Emerging markets with moderate frameworks
            ["ZA"] = 1.10m,
            ["BR"] = 1.15m,
            ["MX"] = 1.15m,
            ["IN"] = 1.10m,
            ["CN"] = 1.05m,
            ["AE"] = 1.05m,

            // Higher risk jurisdictions
            ["NG"] = 1.25m,
            ["KE"] = 1.20m,
            ["ZW"] = 1.50m,

            // Default for unknown jurisdictions
            ["DEFAULT"] = 1.20m
        };

        public RwaCalculator(ILogger<RwaCalculator>? logger = null)
        {
            _logger = logger;
        }

        public Task<decimal> GetBetaAsync(string assetType, string jurisdiction, CancellationToken ct = default)
        {
            ct.ThrowIfCancellationRequested();

            // Get base risk weight for asset type
            var normalizedAssetType = assetType?.ToLowerInvariant().Replace(" ", "_").Replace("-", "_") ?? "default";
            if (!StandardRiskWeights.TryGetValue(normalizedAssetType, out var baseWeight))
            {
                baseWeight = StandardRiskWeights["default"];
                _logger?.LogWarning("Unknown asset type '{AssetType}', using default risk weight {Weight}", assetType, baseWeight);
            }

            // Get jurisdiction multiplier
            var normalizedJurisdiction = jurisdiction?.ToUpperInvariant() ?? "DEFAULT";
            if (!JurisdictionMultipliers.TryGetValue(normalizedJurisdiction, out var jurisdictionMultiplier))
            {
                jurisdictionMultiplier = JurisdictionMultipliers["DEFAULT"];
                _logger?.LogWarning("Unknown jurisdiction '{Jurisdiction}', using default multiplier {Multiplier}", jurisdiction, jurisdictionMultiplier);
            }

            // Calculate final beta (risk weight)
            var beta = baseWeight * jurisdictionMultiplier;

            // Cap at 150% as per Basel III maximum
            beta = Math.Min(beta, 1.50m);

            _logger?.LogDebug("RWA calculation: AssetType={AssetType}, Jurisdiction={Jurisdiction}, BaseWeight={BaseWeight}, Multiplier={Multiplier}, Beta={Beta}",
                assetType, jurisdiction, baseWeight, jurisdictionMultiplier, beta);

            return Task.FromResult(beta); // Production: sync result wrapped
        }
    }
}
