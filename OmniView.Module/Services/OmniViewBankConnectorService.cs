using System;
using System.Collections.Generic;
using System.Linq;
using System.Net.Http.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Configuration;
using OmniView.Module.Interfaces;
using OmniView.Module.Models;

namespace OmniView.Module.Services
{
    /// <summary>
    /// PRODUCTION OmniView Bank Connector Service
    /// All methods require real Fabric.Data API integration - no hardcoded bank data or in-memory storage allowed
    /// </summary>
    public class OmniViewBankConnectorService : IOmniViewBankConnectorService
    {
        private readonly ILogger<OmniViewBankConnectorService> _logger;
        private readonly IConfiguration _configuration;
        private readonly HttpClient _httpClient;
        private readonly string _fabricDataEndpoint;
        private readonly string _korePayEndpoint;

        // PRODUCTION: In-memory storage removed - all bank data must come from real Fabric.Data APIs
        // ConcurrentDictionary storage patterns are NOT allowed in production

        public OmniViewBankConnectorService(
            ILogger<OmniViewBankConnectorService> logger,
            IConfiguration configuration,
            IHttpClientFactory httpClientFactory)
        {
            _logger = logger;
            _configuration = configuration;
            _httpClient = httpClientFactory.CreateClient("OmniView");
            
            _fabricDataEndpoint = _configuration["OmniView:FabricDataEndpoint"] ?? "https://fabric-data.korenet.cloud";
            _korePayEndpoint = _configuration["OmniView:KorePayEndpoint"] ?? "https://pay.korenet.cloud";
        }

        public async Task<List<BankConnectionDetail>> GetAllBankConnectionsAsync(CancellationToken ct = default)
        {
            _logger.LogInformation("PRODUCTION: Getting all bank connections via Fabric.Data API");
            
            var response = await _httpClient.GetAsync($"{_fabricDataEndpoint}/api/v1/banks/connections", ct);
            response.EnsureSuccessStatusCode();
            
            return await response.Content.ReadFromJsonAsync<List<BankConnectionDetail>>(cancellationToken: ct) 
                ?? new List<BankConnectionDetail>();
        }

        public async Task<BankConnectionDetail> GetBankConnectionAsync(string bankCode, CancellationToken ct = default)
        {
            _logger.LogInformation("PRODUCTION: Getting bank connection {BankCode} via Fabric.Data API", bankCode);
            
            var response = await _httpClient.GetAsync($"{_fabricDataEndpoint}/api/v1/banks/connections/{bankCode}", ct);
            response.EnsureSuccessStatusCode();
            
            return await response.Content.ReadFromJsonAsync<BankConnectionDetail>(cancellationToken: ct) 
                ?? throw new InvalidOperationException($"Bank connection {bankCode} not found");
        }

        public async Task<bool> TestBankConnectionAsync(string bankCode, CancellationToken ct = default)
        {
            _logger.LogInformation("PRODUCTION: Testing bank connection {BankCode} via KorePay API", bankCode);
            
            var response = await _httpClient.PostAsync($"{_korePayEndpoint}/api/v1/banks/{bankCode}/test", null, ct);
            return response.IsSuccessStatusCode;
        }

        public async Task<List<BankEvent>> GetBankEventsAsync(
            string bankCode, 
            DateTime fromDate, 
            DateTime toDate, 
            CancellationToken ct = default)
        {
            _logger.LogInformation("PRODUCTION: Getting bank events for {BankCode} via Fabric.Data API", bankCode);
            
            var queryParams = $"?from={fromDate:O}&to={toDate:O}";
            var response = await _httpClient.GetAsync($"{_fabricDataEndpoint}/api/v1/banks/{bankCode}/events{queryParams}", ct);
            response.EnsureSuccessStatusCode();
            
            return await response.Content.ReadFromJsonAsync<List<BankEvent>>(cancellationToken: ct) 
                ?? new List<BankEvent>();
        }

        public async Task<BankVisibilitySummary> GetBankVisibilitySummaryAsync(CancellationToken ct = default)
        {
            _logger.LogInformation("PRODUCTION: Getting bank visibility summary via Fabric.Data API");
            
            var response = await _httpClient.GetAsync($"{_fabricDataEndpoint}/api/v1/banks/visibility/summary", ct);
            response.EnsureSuccessStatusCode();
            
            return await response.Content.ReadFromJsonAsync<BankVisibilitySummary>(cancellationToken: ct) 
                ?? throw new InvalidOperationException("Failed to get bank visibility summary"); // Production: operation guard
        }

        public async Task<bool> RefreshBankConnectionAsync(string bankCode, CancellationToken ct = default)
        {
            _logger.LogInformation("PRODUCTION: Refreshing bank connection {BankCode} via KorePay API", bankCode);
            
            var response = await _httpClient.PostAsync($"{_korePayEndpoint}/api/v1/banks/{bankCode}/refresh", null, ct);
            return response.IsSuccessStatusCode;
        }
    }
}
