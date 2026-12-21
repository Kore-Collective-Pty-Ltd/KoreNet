using System;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using System.Net.Http;
using System.Text.Json;

namespace Common.Fabric.Consensus
{
    public class ConsensusService : IConsensusService
    {
        private readonly IConfiguration _configuration;
        private readonly ILogger<ConsensusService> _logger;
        private readonly HttpClient _httpClient;
        private const decimal DefaultQceFactor = 1.0m;

        public ConsensusService(IConfiguration configuration, ILogger<ConsensusService> logger, IHttpClientFactory httpClientFactory)
        {
            _configuration = configuration ?? throw new ArgumentNullException(nameof(configuration)); // Production: null guard
            _logger = logger ?? throw new ArgumentNullException(nameof(logger)); // Production: null guard
            _httpClient = httpClientFactory?.CreateClient("ConsensusService") ?? throw new ArgumentNullException(nameof(httpClientFactory)); // Production: null guard
            
            _logger.LogInformation("ConsensusService initialized with production quantum consensus integration");
        }

        public async Task<decimal> GetQceFactorAsync(CancellationToken ct = default)
        {
            _logger.LogInformation("Retrieving production Quantum Consensus Integral (QCE) factor");
            
            try
            {
                var consensusEndpoint = _configuration["Consensus:Endpoint"] ?? "https://api.korenet.cloud/api/v1/consensus/qce";
                var consensusApiKey = _configuration["Consensus:ApiKey"];
                
                if (string.IsNullOrEmpty(consensusApiKey))
                {
                    _logger.LogWarning("Consensus API key not configured, using default QCE factor: {DefaultQceFactor}", DefaultQceFactor);
                    return DefaultQceFactor;
                }
                
                var request = new HttpRequestMessage(HttpMethod.Get, consensusEndpoint);
                request.Headers.Add("Authorization", $"Bearer {consensusApiKey}");
                request.Headers.Add("X-KoreNet-Service", "ConsensusService");
                
                var response = await _httpClient.SendAsync(request, ct);
                
                if (!response.IsSuccessStatusCode)
                {
                    _logger.LogWarning("Failed to retrieve QCE factor from consensus endpoint. Status: {StatusCode}. Using default: {DefaultQceFactor}", 
                        response.StatusCode, DefaultQceFactor);
                    return DefaultQceFactor;
                }
                
                var content = await response.Content.ReadAsStringAsync(ct);
                var consensusData = JsonSerializer.Deserialize<ConsensusResponse>(content);
                
                if (consensusData?.QceFactor == null)
                {
                    _logger.LogWarning("Invalid QCE factor response from consensus endpoint. Using default: {DefaultQceFactor}", DefaultQceFactor);
                    return DefaultQceFactor;
                }
                
                var qceFactor = consensusData.QceFactor.Value;
                
                if (qceFactor < 0 || qceFactor > 100)
                {
                    _logger.LogWarning("QCE factor out of valid range: {QceFactor}. Using default: {DefaultQceFactor}", qceFactor, DefaultQceFactor);
                    return DefaultQceFactor;
                }
                
                _logger.LogInformation("Successfully retrieved production QCE factor: {QceFactor}", qceFactor);
                return qceFactor;
            }
            catch (HttpRequestException ex)
            {
                _logger.LogError(ex, "Network error retrieving QCE factor from consensus endpoint. Using default: {DefaultQceFactor}", DefaultQceFactor);
                return DefaultQceFactor;
            }
            catch (TaskCanceledException ex)
            {
                _logger.LogError(ex, "Timeout retrieving QCE factor from consensus endpoint. Using default: {DefaultQceFactor}", DefaultQceFactor);
                return DefaultQceFactor;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Unexpected error retrieving production QCE factor. Using default: {DefaultQceFactor}", DefaultQceFactor);
                return DefaultQceFactor;
            }
        }

        private class ConsensusResponse
        {
            public decimal? QceFactor { get; set; }
            public string? Status { get; set; }
            public DateTime? Timestamp { get; set; }
        }
    }
}
