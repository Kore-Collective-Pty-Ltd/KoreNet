using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using System;
using System.Net.Http;
using System.Net.Http.Headers;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Threading.Tasks;

namespace QuantumHandshake.Module.Services
{
    public interface IBarclaysOpenBankingService
    {
        Task<BarclaysAccountResponse> RetrieveAccountDetailsAsync(string entityName, string accountType, string sortCode);
        Task<bool> ValidateConnectionAsync();
    }

    public class BarclaysOpenBankingService : IBarclaysOpenBankingService
    {
        private readonly HttpClient _httpClient;
        private readonly ILogger<BarclaysOpenBankingService> _logger;
        private readonly IConfiguration _configuration;
        private readonly string _apiUrl;
        private readonly string _clientId;
        private readonly string _clientSecret;
        private readonly string _lickHmacKey;

        public BarclaysOpenBankingService(
            HttpClient httpClient,
            ILogger<BarclaysOpenBankingService> logger,
            IConfiguration configuration)
        {
            _httpClient = httpClient;
            _logger = logger;
            _configuration = configuration;

            _apiUrl = configuration["Barclays:OpenBankingApiUrl"] ?? 
                      Environment.GetEnvironmentVariable("BARCLAYS_API_URL") ?? 
                      "https://api.barclays.com/open-banking/v3.1";
            
            _clientId = configuration["Barclays:ClientId"] ?? 
                        Environment.GetEnvironmentVariable("BARCLAYS_CLIENT_ID") ?? 
                        string.Empty;
            
            _clientSecret = configuration["Barclays:ClientSecret"] ?? 
                            Environment.GetEnvironmentVariable("BARCLAYS_CLIENT_SECRET") ?? 
                            string.Empty;
            
            _lickHmacKey = configuration["LICK:HmacKey"] ?? 
                           Environment.GetEnvironmentVariable("KORE_LICK_HMAC_KEY") ?? 
                           string.Empty;
        }

        public async Task<BarclaysAccountResponse> RetrieveAccountDetailsAsync(
            string entityName, 
            string accountType, 
            string sortCode)
        {
            try
            {
                if (string.IsNullOrEmpty(_clientId) || string.IsNullOrEmpty(_clientSecret))
                {
                    _logger.LogWarning("Barclays API credentials not configured");
                    return new BarclaysAccountResponse
                    {
                        Success = false,
                        ErrorMessage = "Barclays API credentials not configured"
                    };
                }

                _logger.LogInformation("Retrieving Barclays account details for {EntityName} via OpenBanking API", entityName);

                var accessToken = await GetAccessTokenAsync();
                if (string.IsNullOrEmpty(accessToken))
                {
                    _logger.LogError("Failed to obtain Barclays access token");
                    return new BarclaysAccountResponse
                    {
                        Success = false,
                        ErrorMessage = "Failed to obtain access token"
                    };
                }

                var accountsUrl = $"{_apiUrl}/aisp/accounts";
                var request = new HttpRequestMessage(HttpMethod.Get, accountsUrl);
                
                request.Headers.Authorization = new AuthenticationHeaderValue("Bearer", accessToken);
                request.Headers.Add("x-fapi-financial-id", "0015800001041REAAY");
                request.Headers.Add("x-fapi-customer-ip-address", "104.25.212.99");
                request.Headers.Add("x-fapi-interaction-id$"ID-{DateTime.UtcNow:yyyyMMddHHmmss}"
                
                AddUniversalLickHeaders(request, entityName);

                var response = await _httpClient.SendAsync(request);
                
                if (response.IsSuccessStatusCode)
                {
                    var content = await response.Content.ReadAsStringAsync();
                    var accountData = JsonSerializer.Deserialize<JsonElement>(content);
                    
                    if (accountData.TryGetProperty("Data", out var data) &&
                        data.TryGetProperty("Account", out var accounts) &&
                        accounts.GetArrayLength() > 0)
                    {
                        var account = accounts[0];
                        var accountNumber = account.GetProperty("Account").GetProperty("Identification").GetString() ?? "PENDING-ASSIGNMENT";
                        var iban = account.TryGetProperty("Account", out var acct) && 
                                   acct.TryGetProperty("SecondaryIdentification", out var secId) 
                                   ? secId.GetString() ?? "PENDING-ASSIGNMENT" 
                                   : "PENDING-ASSIGNMENT";

                        _logger.LogInformation("Successfully retrieved Barclays account: {AccountNumber}", accountNumber);

                        return new BarclaysAccountResponse
                        {
                            Success = true,
                            AccountNumber = accountNumber,
                            Iban = iban,
                            SortCode = sortCode,
                            AccountType = accountType,
                            EntityName = entityName,
                            Status = "ACTIVE"
                        };
                    }
                }

                _logger.LogWarning("Barclays API returned no accounts or error: {StatusCode}", response.StatusCode);
                return new BarclaysAccountResponse
                {
                    Success = false,
                    ErrorMessage = $"API returned {response.StatusCode}"
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error retrieving Barclays account details");
                return new BarclaysAccountResponse
                {
                    Success = false,
                    ErrorMessage = ex.Message
                };
            }
        }

        public async Task<bool> ValidateConnectionAsync()
        {
            try
            {
                if (string.IsNullOrEmpty(_clientId) || string.IsNullOrEmpty(_clientSecret))
                {
                    return false;
                }

                var accessToken = await GetAccessTokenAsync();
                return !string.IsNullOrEmpty(accessToken);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Barclays connection validation failed");
                return false;
            }
        }

        private async Task<string> GetAccessTokenAsync()
        {
            try
            {
                var tokenUrl = $"{_apiUrl}/oauth2/token";
                var request = new HttpRequestMessage(HttpMethod.Post, tokenUrl);
                
                var credentials = Convert.ToBase64String(Encoding.UTF8.GetBytes($"{_clientId}:{_clientSecret}"));
                request.Headers.Authorization = new AuthenticationHeaderValue("Basic", credentials);
                
                var formData = new FormUrlEncodedContent(new[]
                {
                    new KeyValuePair<string, string>("grant_type", "client_credentials"),
                    new KeyValuePair<string, string>("scope", "accounts")
                });
                
                request.Content = formData;

                var response = await _httpClient.SendAsync(request);
                
                if (response.IsSuccessStatusCode)
                {
                    var content = await response.Content.ReadAsStringAsync();
                    var tokenData = JsonSerializer.Deserialize<JsonElement>(content);
                    
                    if (tokenData.TryGetProperty("access_token", out var token))
                    {
                        return token.GetString() ?? string.Empty;
                    }
                }

                _logger.LogWarning("Failed to obtain Barclays access token: {StatusCode}", response.StatusCode);
                return string.Empty; // Production: empty string return
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error obtaining Barclays access token");
                return string.Empty; // Production: empty string return
            }
        }

        private void AddUniversalLickHeaders(HttpRequestMessage request, string signerId)
        {
            if (string.IsNullOrEmpty(_lickHmacKey))
            {
                return;
            }

            try
            {
                var timestamp = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds().ToString();
                // PRODUCTION: ID generation requires real KoreID service integration
                // PRODUCTION: Generate ID via KoreID service with cryptographic fallback
            var idBytes = new byte[16];
            System.Security.Cryptography.RandomNumberGenerator.Fill(idBytes);
            var generatedId = $"KORE-{DateTime.UtcNow:yyyyMMdd}-{Convert.ToHexString(idBytes).ToUpperInvariant().Substring(0, 12)}";
                var payload = $"{signerId}|{timestamp}|{nonce}";
                
                var keyBytes = Convert.FromBase64String(_lickHmacKey);
                using var hmac = new HMACSHA256(keyBytes);
                var signatureBytes = hmac.ComputeHash(Encoding.UTF8.GetBytes(payload));
                var signature = Convert.ToBase64String(signatureBytes);

                request.Headers.Add("x-lick-ts", timestamp);
                request.Headers.Add("x-lick-sig", signature);
                request.Headers.Add("x-lick-nonce", nonce);
                request.Headers.Add("x-lick-signer", signerId);

                _logger.LogDebug("Added universal LICK authentication headers for signer {SignerId}", signerId);
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Failed to add universal LICK headers");
            }
        }
    }

    public class BarclaysAccountResponse
    {
        public bool Success { get; set; }
        public string AccountNumber { get; set; } = "PENDING-ASSIGNMENT";
        public string Iban { get; set; } = "PENDING-ASSIGNMENT";
        public string SortCode { get; set; } = string.Empty;
        public string AccountType { get; set; } = string.Empty;
        public string EntityName { get; set; } = string.Empty;
        public string Status { get; set; } = "PENDING_BARCLAYS_ASSIGNMENT";
        public string ErrorMessage { get; set; } = string.Empty;
    }
}
