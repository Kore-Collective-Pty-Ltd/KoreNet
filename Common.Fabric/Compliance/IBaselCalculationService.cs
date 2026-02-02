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
            
            // Local calculation fallback based on standard Basel III risk weights
            double totalAssets = 0;
            if (portfolio?.Assets != null)
            {
                foreach (var asset in portfolio.Assets.Values)
                {
                    totalAssets += (double)asset;
                }
            }
            return totalAssets * 0.75;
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
            
            // Local calculation fallback using CapitalStructure properties
            var cet1 = riskWeightedAssets > 0 ? (double)(capital?.CommonEquityTier1 ?? 0) / riskWeightedAssets : 0;
            var tier1 = riskWeightedAssets > 0 ? (double)((capital?.CommonEquityTier1 ?? 0) + (capital?.AdditionalTier1 ?? 0)) / riskWeightedAssets : 0;
            var total = riskWeightedAssets > 0 ? (double)(capital?.TotalCapital ?? 0) / riskWeightedAssets : 0;
            
            return new CapitalRatios { CommonEquityTier1Ratio = cet1, Tier1CapitalRatio = tier1, TotalCapitalRatio = total };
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
            
            // Local calculation fallback
            var lcr = liquidity?.NetCashOutflows > 0 ? (double)(liquidity?.HighQualityLiquidAssets ?? 0) / (double)liquidity.NetCashOutflows : 1.0;
            var nsfr = liquidity?.RequiredStableFunding > 0 ? (double)(liquidity?.AvailableStableFunding ?? 0) / (double)liquidity.RequiredStableFunding : 1.0;
            
            return new LiquidityRatios { LiquidityCoverageRatio = lcr, NetStableFundingRatio = nsfr };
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
            
            // Local calculation fallback using CapitalStructure properties
            var tier1Capital = (capital?.CommonEquityTier1 ?? 0) + (capital?.AdditionalTier1 ?? 0);
            return exposure?.TotalExposure > 0 ? (double)tier1Capital / (double)exposure.TotalExposure : 0;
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
