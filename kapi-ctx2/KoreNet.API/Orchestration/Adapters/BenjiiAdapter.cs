using System;
using System.Net.Http;
using System.Text;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Configuration;
using global::Common.Fabric.Audit;
using global::Common.Fabric.ProgrammableBalanceSheet.Interfaces;
using global::Common.Fabric.ProgrammableBalanceSheet.Models;
using KoreNet.API.Models;
using KoreNet.API.Orchestration.Interfaces;
using OrchestrationResult = KoreNet.API.Orchestration.Interfaces.OrchestrationResult;

namespace KoreNet.API.Orchestration.Adapters
{
    public interface IBenjiiAdapter
    {
        Task<OrchestrationResult> ProcessAsync(BenjiiRequest request);
        Task<BenjiiCollateralResult> PledgeCollateralToBenjiiAsync(BenjiiCollateralRequest request, CancellationToken ct = default);
    }
    
    public class BenjiiAdapter : IBenjiiAdapter
    {
        private readonly ILogger<BenjiiAdapter> _logger;
        private readonly IHttpClientFactory _httpClientFactory;
        private readonly IConfiguration _configuration;
        private readonly IAuditTrail _auditTrail;
        private readonly ICollateralOptimizationService _collateralService;
        
        public BenjiiAdapter(
            ILogger<BenjiiAdapter> logger, 
            IHttpClientFactory httpClientFactory,
            IConfiguration configuration,
            IAuditTrail auditTrail,
            ICollateralOptimizationService collateralService)
        {
            _logger = logger;
            _httpClientFactory = httpClientFactory;
            _configuration = configuration;
            _auditTrail = auditTrail;
            _collateralService = collateralService;
        }
        
        public async Task<OrchestrationResult> ProcessAsync(BenjiiRequest request)
        {
            _logger.LogInformation("Processing Benjii AI request");
            
            try
            {
                var benjiiBaseUrl = _configuration["Benjii:BaseUrl"] ?? "https://benjii.korenet.cloud";
                var apiKey = _configuration["Benjii:ApiKey"] ?? Environment.GetEnvironmentVariable("BENJII_API_KEY");
                
                if (string.IsNullOrEmpty(apiKey))
                {
                    _logger.LogWarning("Benjii API key not configured");
                    return new OrchestrationResult 
                    { 
                        Success = false, 
                        Message = "Benjii API key not configured" 
                    };
                }
                
                var client = _httpClientFactory.CreateClient("Benjii");
                client.BaseAddress = new Uri(benjiiBaseUrl);
                client.DefaultRequestHeaders.Add("X-API-Key", apiKey);
                client.Timeout = TimeSpan.FromSeconds(60);
                
                var payload = new
                {
                    query = request.Query,
                    context = request.Context
                };
                
                var content = new StringContent(
                    JsonSerializer.Serialize(payload),
                    Encoding.UTF8,
                    "application/json"
                );
                
                var response = await client.PostAsync("/api/ai/process", content);
                response.EnsureSuccessStatusCode();
                
                var responseBody = await response.Content.ReadAsStringAsync();
                var result = JsonSerializer.Deserialize<JsonElement>(responseBody);
                
                await _auditTrail.LogAsync("OrchestrationBenjiiProcessed", new
                {
                    success = true,
                    queryLength = request.Query?.Length ?? 0
                });
                
                return new OrchestrationResult 
                { 
                    Success = true, 
                    Message = "Benjii AI processed successfully",
                    Result = result
                };
            }
            catch (HttpRequestException ex)
            {
                _logger.LogError(ex, "Benjii API request failed");
                return new OrchestrationResult 
                { 
                    Success = false, 
                    Message = $"Benjii API error: {ex.Message}" 
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to process Benjii request");
                throw;
            }
        }

        public async Task<BenjiiCollateralResult> PledgeCollateralToBenjiiAsync(
            BenjiiCollateralRequest request, CancellationToken ct = default)
        {
            _logger.LogInformation(
                "Pledging deed-of-assignment collateral: Asset={AssetId}, Amount={Amount}",
                request.AssetId, request.Amount);

            // 1. Register pledge locally in the Programmable Balance Sheet
            var pledged = await _collateralService.PledgeCollateralAsync(
                request.AssetId, request.CounterpartyId, request.Amount, ct);

            if (!pledged)
                return new BenjiiCollateralResult
                {
                    Success = false,
                    ErrorMessage = "Local collateral pledge failed"
                };

            // 2. Retrieve 20% liquidity release (mirrors ProgrammableBalanceSheetService: state.AvailableCollateral * 0.2m)
            var liquidityReleased = await _collateralService.GetAvailableCollateralAsync(
                CollateralType.DeedOfAssignment, ct);

            // 3. Notify Benjii+ of the collateral pledge
            var benjiiBaseUrl = _configuration["Benjii:BaseUrl"] ?? "https://benjii.korenet.cloud";
            var apiKey = _configuration["Benjii:ApiKey"] ?? Environment.GetEnvironmentVariable("BENJII_API_KEY");

            if (string.IsNullOrEmpty(apiKey))
            {
                _logger.LogWarning("Benjii API key not configured — collateral pledge recorded locally only");

                var localRef = $"LOCAL-DOA-{request.AssetId}-{DateTime.UtcNow:yyyyMMddHHmmss}";
                await _auditTrail.LogAsync("CollateralDeedOfAssignmentPledgedLocal", new
                {
                    assetId = request.AssetId,
                    counterpartyId = request.CounterpartyId,
                    amount = request.Amount,
                    liquidityReleased,
                    pledgeReference = localRef,
                    titleDeedNumber = request.TitleDeedNumber,
                    jurisdiction = request.Jurisdiction
                });

                return new BenjiiCollateralResult
                {
                    Success = true,
                    PledgeReference = localRef,
                    LiquidityReleased = liquidityReleased,
                    PledgedAt = DateTime.UtcNow
                };
            }

            var client = _httpClientFactory.CreateClient("Benjii");
            client.BaseAddress = new Uri(benjiiBaseUrl);
            client.DefaultRequestHeaders.Add("X-API-Key", apiKey);
            client.Timeout = TimeSpan.FromSeconds(60);

            var content = new StringContent(
                JsonSerializer.Serialize(request), Encoding.UTF8, "application/json");

            var response = await client.PostAsync("/api/collateral/pledge", content, ct);

            var pledgeRef = $"PLEDGE-DOA-{request.AssetId}-{DateTime.UtcNow:yyyyMMddHHmmss}";

            await _auditTrail.LogAsync("CollateralDeedOfAssignmentPledged", new
            {
                assetId = request.AssetId,
                counterpartyId = request.CounterpartyId,
                amount = request.Amount,
                liquidityReleased,
                pledgeReference = pledgeRef,
                titleDeedNumber = request.TitleDeedNumber,
                jurisdiction = request.Jurisdiction,
                benjiiStatusCode = (int)response.StatusCode
            });

            return new BenjiiCollateralResult
            {
                Success = response.IsSuccessStatusCode,
                PledgeReference = pledgeRef,
                LiquidityReleased = liquidityReleased,
                PledgedAt = DateTime.UtcNow,
                ErrorMessage = response.IsSuccessStatusCode
                    ? null
                    : await response.Content.ReadAsStringAsync(ct)
            };
        }
    }
    
    public class BenjiiRequest
    {
        public string Query { get; set; }
        public Dictionary<string, object> Context { get; set; }
    }
    
    public class BenjiiResponse
    {
        public bool Success { get; set; }
        public string Message { get; set; }
        public object Result { get; set; }
    }
}
