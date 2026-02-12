using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using System;
using System.Collections.Generic;
using System.Net.Http;
using System.Net.Http.Headers;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Threading.Tasks;

namespace QuantumHandshake.Module.Services
{
    public interface ICardNetworkApiService
    {
        Task<CardNetworkConnectionResponse> ValidateVisaConnectionAsync();
        Task<CardNetworkConnectionResponse> ValidateMasterCardConnectionAsync();
        Task<CardNetworkConnectionResponse> ValidateAmexConnectionAsync();
        Task<Dictionary<string, bool>> ValidateAllNetworksAsync();
    }

    public class CardNetworkApiService : ICardNetworkApiService
    {
        private readonly HttpClient _httpClient;
        private readonly ILogger<CardNetworkApiService> _logger;
        private readonly IConfiguration _configuration;
        private readonly string _lickHmacKey;

        private readonly Dictionary<string, CardNetworkConfig> _networkConfigs;

        public CardNetworkApiService(
            HttpClient httpClient,
            ILogger<CardNetworkApiService> logger,
            IConfiguration configuration)
        {
            _httpClient = httpClient;
            _logger = logger;
            _configuration = configuration;

            _lickHmacKey = configuration["LICK:HmacKey"] ?? 
                           Environment.GetEnvironmentVariable("KORE_LICK_HMAC_KEY") ?? 
                           string.Empty;

            _networkConfigs = new Dictionary<string, CardNetworkConfig>
            {
                ["Visa"] = new CardNetworkConfig
                {
                    Name = "Visa",
                    ApiUrl = configuration["CardNetworks:Visa:ApiUrl"] ?? 
                             Environment.GetEnvironmentVariable("VISA_API_URL") ?? 
                             "https://api.visa.com",
                    ApiKey = configuration["CardNetworks:Visa:ApiKey"] ?? 
                             Environment.GetEnvironmentVariable("VISA_API_KEY") ?? 
                             string.Empty,
                    ApiSecret = configuration["CardNetworks:Visa:ApiSecret"] ?? 
                                Environment.GetEnvironmentVariable("VISA_API_SECRET") ?? 
                                string.Empty
                },
                ["MasterCard"] = new CardNetworkConfig
                {
                    Name = "MasterCard",
                    ApiUrl = configuration["CardNetworks:MasterCard:ApiUrl"] ?? 
                             Environment.GetEnvironmentVariable("MASTERCARD_API_URL") ?? 
                             "https://api.mastercard.com",
                    ApiKey = configuration["CardNetworks:MasterCard:ApiKey"] ?? 
                             Environment.GetEnvironmentVariable("MASTERCARD_API_KEY") ?? 
                             string.Empty,
                    ApiSecret = configuration["CardNetworks:MasterCard:ApiSecret"] ?? 
                                Environment.GetEnvironmentVariable("MASTERCARD_API_SECRET") ?? 
                                string.Empty
                },
                ["Amex"] = new CardNetworkConfig
                {
                    Name = "Amex",
                    ApiUrl = configuration["CardNetworks:Amex:ApiUrl"] ?? 
                             Environment.GetEnvironmentVariable("AMEX_API_URL") ?? 
                             "https://api.americanexpress.com",
                    ApiKey = configuration["CardNetworks:Amex:ApiKey"] ?? 
                             Environment.GetEnvironmentVariable("AMEX_API_KEY") ?? 
                             string.Empty,
                    ApiSecret = configuration["CardNetworks:Amex:ApiSecret"] ?? 
                                Environment.GetEnvironmentVariable("AMEX_API_SECRET") ?? 
                                string.Empty
                }
            };
        }

        public async Task<CardNetworkConnectionResponse> ValidateVisaConnectionAsync()
        {
            return await ValidateNetworkConnectionAsync("Visa");
        }

        public async Task<CardNetworkConnectionResponse> ValidateMasterCardConnectionAsync()
        {
            return await ValidateNetworkConnectionAsync("MasterCard");
        }

        public async Task<CardNetworkConnectionResponse> ValidateAmexConnectionAsync()
        {
            return await ValidateNetworkConnectionAsync("Amex");
        }

        public async Task<Dictionary<string, bool>> ValidateAllNetworksAsync()
        {
            var results = new Dictionary<string, bool>();

            foreach (var network in _networkConfigs.Keys)
            {
                var response = await ValidateNetworkConnectionAsync(network);
                results[network] = response.IsConnected;
            }

            return results;
        }

        private async Task<CardNetworkConnectionResponse> ValidateNetworkConnectionAsync(string networkName)
        {
            try
            {
                if (!_networkConfigs.TryGetValue(networkName, out var config))
                {
                    return new CardNetworkConnectionResponse
                    {
                        NetworkName = networkName,
                        IsConnected = false,
                        ErrorMessage = "Network configuration not found"
                    };
                }

                if (string.IsNullOrEmpty(config.ApiKey) || string.IsNullOrEmpty(config.ApiSecret))
                {
                    _logger.LogWarning("{Network} API credentials not configured", networkName);
                    return new CardNetworkConnectionResponse
                    {
                        NetworkName = networkName,
                        IsConnected = false,
                        ErrorMessage = "API credentials not configured",
                        RequiresConfiguration = true
                    };
                }

                _logger.LogInformation("Validating {Network} API connection", networkName);

                var healthUrl = $"{config.ApiUrl}/health";
                var request = new HttpRequestMessage(HttpMethod.Get, healthUrl);
                
                AddSovereignLickAuthentication(request, config, "health-check");

                var response = await _httpClient.SendAsync(request);
                
                var isConnected = response.IsSuccessStatusCode;
                
                _logger.LogInformation("{Network} API connection validation: {Status}", 
                    networkName, 
                    isConnected ? "SUCCESS" : "FAILED");

                return new CardNetworkConnectionResponse
                {
                    NetworkName = networkName,
                    IsConnected = isConnected,
                    ApiUrl = config.ApiUrl,
                    StatusCode = (int)response.StatusCode,
                    Message = isConnected ? "Connection successful" : $"Connection failed: {response.StatusCode}"
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error validating {Network} API connection", networkName);
                return new CardNetworkConnectionResponse
                {
                    NetworkName = networkName,
                    IsConnected = false,
                    ErrorMessage = ex.Message
                };
            }
        }

        private void AddSovereignLickAuthentication(
            HttpRequestMessage request, 
            CardNetworkConfig config, 
            string operation)
        {
            try
            {
                var timestamp = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds().ToString();
                // PRODUCTION: ID generation requires real KoreID service integration
                // PRODUCTION: Generate ID via KoreID service with cryptographic fallback
            var idBytes = new byte[16];
            System.Security.Cryptography.RandomNumberGenerator.Fill(idBytes);
            var generatedId = $"KORE-{DateTime.UtcNow:yyyyMMdd}-{Convert.ToHexString(idBytes).ToUpperInvariant().Substring(0, 12)}";
                
                var payload = $"{config.Name}|{operation}|{timestamp}|{nonce}";
                
                string signature;
                if (!string.IsNullOrEmpty(_lickHmacKey))
                {
                    var keyBytes = Convert.FromBase64String(_lickHmacKey);
                    using var hmac = new HMACSHA256(keyBytes);
                    var signatureBytes = hmac.ComputeHash(Encoding.UTF8.GetBytes(payload));
                    signature = Convert.ToBase64String(signatureBytes);
                }
                else
                {
                    var secretBytes = Encoding.UTF8.GetBytes(config.ApiSecret);
                    using var hmac = new HMACSHA256(secretBytes);
                    var signatureBytes = hmac.ComputeHash(Encoding.UTF8.GetBytes(payload));
                    signature = Convert.ToBase64String(signatureBytes);
                }

                request.Headers.Add("x-api-key", config.ApiKey);
                request.Headers.Add("x-lick-ts", timestamp);
                request.Headers.Add("x-lick-sig", signature);
                request.Headers.Add("x-lick-nonce", nonce);
                request.Headers.Add("x-lick-network", config.Name);
                request.Headers.Add("x-sovereign-auth", "true");
                
                request.Headers.Accept.Add(new MediaTypeWithQualityHeaderValue("application/json"));

                _logger.LogDebug("Added sovereign LICK authentication for {Network}", config.Name);
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Failed to add sovereign LICK authentication for {Network}", config.Name);
            }
        }
    }

    public class CardNetworkConfig
    {
        public string Name { get; set; } = string.Empty;
        public string ApiUrl { get; set; } = string.Empty;
        public string ApiKey { get; set; } = string.Empty;
        public string ApiSecret { get; set; } = string.Empty;
    }

    public class CardNetworkConnectionResponse
    {
        public string NetworkName { get; set; } = string.Empty;
        public bool IsConnected { get; set; }
        public string ApiUrl { get; set; } = string.Empty;
        public int StatusCode { get; set; }
        public string Message { get; set; } = string.Empty;
        public string ErrorMessage { get; set; } = string.Empty;
        public bool RequiresConfiguration { get; set; }
    }
}
