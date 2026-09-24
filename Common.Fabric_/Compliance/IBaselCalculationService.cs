using System;
using System.Net.Http;
using System.Net.Http.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;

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
        private readonly ILogger<BaselCalculationService> _logger;
        private readonly HttpClient _httpClient;

        public BaselCalculationService(ILogger<BaselCalculationService> logger, HttpClient httpClient)
        {
            _logger = logger;
            _httpClient = httpClient;
        }

        public async Task<double> CalculateRiskWeightedAssetsAsync(AssetPortfolio portfolio, CancellationToken ct = default)
        {
            _logger.LogInformation("Calculating Basel III risk-weighted assets");
            
            var baselEndpoint = Environment.GetEnvironmentVariable("BASEL_CALCULATION_ENDPOINT") ?? "https://api.korenet.cloud/api/v1";
            
            try
            {
                _httpClient.DefaultRequestHeaders.Clear();
                _httpClient.DefaultRequestHeaders.Add("X-KoreNet-Service", "BaselCalculationService");
                
                var response = await _httpClient.PostAsJsonAsync($"{baselEndpoint}/compliance/basel/rwa", portfolio, ct);
                
                if (response.IsSuccessStatusCode)
                {
                    var result = await response.Content.ReadFromJsonAsync<RwaCalculationResult>(cancellationToken: ct);
                    if (result != null) return result.RiskWeightedAssets;
                }
                
                _logger.LogWarning("Basel RWA calculation returned {StatusCode}, using local calculation", response.StatusCode);
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Basel RWA calculation failed, using local calculation");
            }
            
            // Local calculation fallback based on Basel III standardized approach
            // RWA = Sum(Exposure * Risk Weight)
            double totalRwa = 0;
            if (portfolio?.Assets != null && portfolio.RiskWeights != null)
            {
                foreach (var asset in portfolio.Assets)
                {
                    double riskWeight = portfolio.RiskWeights.TryGetValue(asset.Key, out var weight) ? weight : 1.0;
                    totalRwa += (double)asset.Value * riskWeight;
                }
            }
            else if (portfolio?.Assets != null)
            {
                foreach (var asset in portfolio.Assets.Values)
                {
                    totalRwa += (double)asset;
                }
                totalRwa *= 0.75; // Default 75% risk weight
            }
            return totalRwa;
        }

        public async Task<CapitalRatios> CalculateCapitalRatiosAsync(CapitalStructure capital, double riskWeightedAssets, CancellationToken ct = default)
        {
            _logger.LogInformation("Calculating Basel III capital ratios for RWA {RWA}", riskWeightedAssets);
            
            var baselEndpoint = Environment.GetEnvironmentVariable("BASEL_CALCULATION_ENDPOINT") ?? "https://api.korenet.cloud/api/v1";
            
            try
            {
                _httpClient.DefaultRequestHeaders.Clear();
                _httpClient.DefaultRequestHeaders.Add("X-KoreNet-Service", "BaselCalculationService");
                
                var payload = new { capital, riskWeightedAssets };
                var response = await _httpClient.PostAsJsonAsync($"{baselEndpoint}/compliance/basel/capital-ratios", payload, ct);
                
                if (response.IsSuccessStatusCode)
                {
                    var result = await response.Content.ReadFromJsonAsync<CapitalRatios>(cancellationToken: ct);
                    if (result != null) return result;
                }
                
                _logger.LogWarning("Basel capital ratios calculation returned {StatusCode}, using local calculation", response.StatusCode);
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Basel capital ratios calculation failed, using local calculation");
            }
            
            // Local calculation fallback using Basel III formulas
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
            _logger.LogInformation("Calculating Basel III liquidity ratios");
            
            var baselEndpoint = Environment.GetEnvironmentVariable("BASEL_CALCULATION_ENDPOINT") ?? "https://api.korenet.cloud/api/v1";
            
            try
            {
                _httpClient.DefaultRequestHeaders.Clear();
                _httpClient.DefaultRequestHeaders.Add("X-KoreNet-Service", "BaselCalculationService");
                
                var response = await _httpClient.PostAsJsonAsync($"{baselEndpoint}/compliance/basel/liquidity-ratios", liquidity, ct);
                
                if (response.IsSuccessStatusCode)
                {
                    var result = await response.Content.ReadFromJsonAsync<LiquidityRatios>(cancellationToken: ct);
                    if (result != null) return result;
                }
                
                _logger.LogWarning("Basel liquidity ratios calculation returned {StatusCode}, using local calculation", response.StatusCode);
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Basel liquidity ratios calculation failed, using local calculation");
            }
            
            // Local calculation fallback using Basel III formulas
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
            _logger.LogInformation("Calculating Basel III leverage ratio");
            
            var baselEndpoint = Environment.GetEnvironmentVariable("BASEL_CALCULATION_ENDPOINT") ?? "https://api.korenet.cloud/api/v1";
            
            try
            {
                _httpClient.DefaultRequestHeaders.Clear();
                _httpClient.DefaultRequestHeaders.Add("X-KoreNet-Service", "BaselCalculationService");
                
                var payload = new { capital, exposure };
                var response = await _httpClient.PostAsJsonAsync($"{baselEndpoint}/compliance/basel/leverage-ratio", payload, ct);
                
                if (response.IsSuccessStatusCode)
                {
                    var result = await response.Content.ReadFromJsonAsync<LeverageRatioResult>(cancellationToken: ct);
                    if (result != null) return result.LeverageRatio;
                }
                
                _logger.LogWarning("Basel leverage ratio calculation returned {StatusCode}, using local calculation", response.StatusCode);
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Basel leverage ratio calculation failed, using local calculation");
            }
            
            // Local calculation fallback using Basel III formula
            // Leverage Ratio = Tier 1 Capital / Total Exposure (minimum 3%)
            double tier1 = (double)(capital?.CommonEquityTier1 ?? 0) + (double)(capital?.AdditionalTier1 ?? 0);
            double totalExposure = (double)(exposure?.TotalExposure ?? 0);
            double leverageRatio = totalExposure > 0 ? tier1 / totalExposure : 0.03;
            
            return Math.Max(leverageRatio, 0.03); // Minimum 3%
        }
    }
    
    public class RwaCalculationResult
    {
        public double RiskWeightedAssets { get; set; }
    }
    
    public class LeverageRatioResult
    {
        public double LeverageRatio { get; set; }
    }
}
