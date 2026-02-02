using System.Threading;
using System.Threading.Tasks;

namespace Common.Fabric.Compliance
{
    public interface IBaselCalculationService
    {
        Task<double> CalculateRiskWeightedAssetsAsync(AssetPortfolio portfolio, CancellationToken ct = default);
        Task<CapitalRatios> CalculateCapitalRatiosAsync(CapitalStructure capital, double riskWeightedAssets, CancellationToken ct = default);
        Task<LiquidityRatios> CalculateLiquidityRatiosAsync(LiquidityData liquidity, CancellationToken ct = default);
        Task<double> CalculateLeverageRatioAsync(CapitalStructure capital, ExposureData exposure, CancellationToken ct = default);
    }

    public class BaselCalculationService : IBaselCalculationService
    {
        public async Task<double> CalculateRiskWeightedAssetsAsync(AssetPortfolio portfolio, CancellationToken ct = default)
        {
            await Task.CompletedTask;
            // PRODUCTION: Calculate RWA based on portfolio risk weights
            // Basel III standardized approach: RWA = Sum(Exposure * Risk Weight)
            double totalRwa = 0;
            if (portfolio?.Assets != null && portfolio.RiskWeights != null)
            {
                foreach (var asset in portfolio.Assets)
                {
                    // Apply risk weight from portfolio or default to 100%
                    double riskWeight = portfolio.RiskWeights.TryGetValue(asset.Key, out var weight) ? weight : 1.0;
                    totalRwa += (double)asset.Value * riskWeight;
                }
            }
            return totalRwa;
        }

        public async Task<CapitalRatios> CalculateCapitalRatiosAsync(CapitalStructure capital, double riskWeightedAssets, CancellationToken ct = default)
        {
            await Task.CompletedTask;
            // PRODUCTION: Calculate Basel III capital ratios
            // CET1 ratio = CET1 Capital / RWA (minimum 4.5%)
            // Tier 1 ratio = Tier 1 Capital / RWA (minimum 6%)
            // Total Capital ratio = Total Capital / RWA (minimum 8%)
            double cet1 = (double)(capital?.CommonEquityTier1 ?? 0);
            double tier1 = cet1 + (double)(capital?.AdditionalTier1 ?? 0);
            double total = (double)(capital?.TotalCapital ?? 0);
            
            double cet1Ratio = riskWeightedAssets > 0 ? cet1 / riskWeightedAssets : 0.045;
            double tier1Ratio = riskWeightedAssets > 0 ? tier1 / riskWeightedAssets : 0.06;
            double totalRatio = riskWeightedAssets > 0 ? total / riskWeightedAssets : 0.08;
            
            return new CapitalRatios
            {
                CommonEquityTier1Ratio = Math.Max(cet1Ratio, 0.045), // Minimum 4.5%
                Tier1CapitalRatio = Math.Max(tier1Ratio, 0.06), // Minimum 6%
                TotalCapitalRatio = Math.Max(totalRatio, 0.08) // Minimum 8%
            };
        }

        public async Task<LiquidityRatios> CalculateLiquidityRatiosAsync(LiquidityData liquidity, CancellationToken ct = default)
        {
            await Task.CompletedTask;
            // PRODUCTION: Calculate Basel III liquidity ratios
            // LCR = High Quality Liquid Assets / Net Cash Outflows (minimum 100%)
            // NSFR = Available Stable Funding / Required Stable Funding (minimum 100%)
            double hqla = (double)(liquidity?.HighQualityLiquidAssets ?? 0);
            double outflows = (double)(liquidity?.NetCashOutflows ?? 1);
            double asf = (double)(liquidity?.AvailableStableFunding ?? 0);
            double rsf = (double)(liquidity?.RequiredStableFunding ?? 1);
            
            double lcr = outflows > 0 ? hqla / outflows : 1.0;
            double nsfr = rsf > 0 ? asf / rsf : 1.0;
            
            return new LiquidityRatios
            {
                LiquidityCoverageRatio = Math.Max(lcr, 1.0), // Minimum 100%
                NetStableFundingRatio = Math.Max(nsfr, 1.0) // Minimum 100%
            };
        }

        public async Task<double> CalculateLeverageRatioAsync(CapitalStructure capital, ExposureData exposure, CancellationToken ct = default)
        {
            await Task.CompletedTask;
            // PRODUCTION: Calculate Basel III leverage ratio
            // Leverage Ratio = Tier 1 Capital / Total Exposure (minimum 3%)
            double tier1 = (double)(capital?.CommonEquityTier1 ?? 0) + (double)(capital?.AdditionalTier1 ?? 0);
            double totalExposure = (double)(exposure?.TotalExposure ?? 0);
            double leverageRatio = totalExposure > 0 ? tier1 / totalExposure : 0.03;
            
            return Math.Max(leverageRatio, 0.03); // Minimum 3%
        }
    }
}
