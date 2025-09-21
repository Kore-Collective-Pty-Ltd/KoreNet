using System.Text;
using System.Text.Json;
using KoreNet.API.Models;
<<<<<<< HEAD
using Common.Fabric.Services;
=======
>>>>>>> origin/devin/1751987623-production-blockchain-transfers

namespace KoreNet.API.Services
{
    public class FnbApiService : IFnbApiService
    {
        private readonly HttpClient _httpClient;
        private readonly IConfiguration _configuration;
        private readonly ILogger<FnbApiService> _logger;
<<<<<<< HEAD
        private readonly IKoreIdService _koreIdService;

        public FnbApiService(HttpClient httpClient, IConfiguration configuration, ILogger<FnbApiService> logger, IKoreIdService koreIdService)
=======

        public FnbApiService(HttpClient httpClient, IConfiguration configuration, ILogger<FnbApiService> logger)
>>>>>>> origin/devin/1751987623-production-blockchain-transfers
        {
            _httpClient = httpClient;
            _configuration = configuration;
            _logger = logger;
<<<<<<< HEAD
            _koreIdService = koreIdService;
=======
>>>>>>> origin/devin/1751987623-production-blockchain-transfers
            _httpClient.BaseAddress = new Uri(_configuration["FnbApi:BaseUrl"] ?? "https://api.fnb.co.za");
        }

        public async Task<FnbTransferResult> TransferFromVaultToAccountAsync(FnbVaultToAccountRequest request)
        {
            try
            {
                var accessToken = await GetAccessTokenAsync();
<<<<<<< HEAD

=======
                
>>>>>>> origin/devin/1751987623-production-blockchain-transfers
                var transferPayload = new
                {
                    source = new
                    {
                        type = "VAULT",
                        id = request.VaultId,
                        currency = request.Currency
                    },
                    destination = new
                    {
                        type = "ACCOUNT",
                        id = request.AccountId,
                        currency = request.Currency
                    },
                    amount = request.Amount.ToString("F2"),
                    reference = request.Reference,
                    initiated_by = "ADMIN_API_01",
                    transaction_date = DateTime.Now.ToString("yyyy-MM-dd")
                };

                var json = JsonSerializer.Serialize(transferPayload);
                var content = new StringContent(json, Encoding.UTF8, "application/json");

                _httpClient.DefaultRequestHeaders.Clear();
                _httpClient.DefaultRequestHeaders.Add("Authorization", $"Bearer {accessToken}");
<<<<<<< HEAD
                _httpClient.DefaultRequestHeaders.Add("X-Request-ID", _koreIdService.GenerateTransactionKoreId());
=======
                _httpClient.DefaultRequestHeaders.Add("X-Request-ID", Guid.NewGuid().ToString());
>>>>>>> origin/devin/1751987623-production-blockchain-transfers

                var response = await _httpClient.PostAsync("/v1/transfers/internal/vault-to-account", content);

                if (response.IsSuccessStatusCode)
                {
                    var responseContent = await response.Content.ReadAsStringAsync();
                    var result = JsonSerializer.Deserialize<JsonElement>(responseContent);
<<<<<<< HEAD

                    return new FnbTransferResult
                    {
                        Success = true,
                        TransferId = result.GetProperty("transferId").GetString() ?? _koreIdService.GenerateTransactionKoreId(),
=======
                    
                    return new FnbTransferResult
                    {
                        Success = true,
                        TransferId = result.GetProperty("transferId").GetString() ?? Guid.NewGuid().ToString(),
>>>>>>> origin/devin/1751987623-production-blockchain-transfers
                        Message = "FNB vault to account transfer completed successfully"
                    };
                }
                else
                {
                    var errorContent = await response.Content.ReadAsStringAsync();
                    return new FnbTransferResult
                    {
                        Success = false,
                        Error = $"FNB API error ({response.StatusCode}): {errorContent}"
                    };
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error during FNB vault to account transfer");
                return new FnbTransferResult
                {
                    Success = false,
                    Error = ex.Message
                };
            }
        }

        private async Task<string> GetAccessTokenAsync()
        {
            var clientId = _configuration["FnbApi:ClientId"];
            var clientSecret = _configuration["FnbApi:ClientSecret"];

            var tokenRequest = new FormUrlEncodedContent(new[]
            {
                new KeyValuePair<string, string>("grant_type", "client_credentials"),
                new KeyValuePair<string, string>("client_id", clientId),
                new KeyValuePair<string, string>("client_secret", clientSecret),
                new KeyValuePair<string, string>("scope", "internal_transfer")
            });

            var response = await _httpClient.PostAsync("/auth/oauth2/token", tokenRequest);
            response.EnsureSuccessStatusCode();

            var content = await response.Content.ReadAsStringAsync();
            var tokenResponse = JsonSerializer.Deserialize<JsonElement>(content);
            return tokenResponse.GetProperty("access_token").GetString() ?? throw new Exception("Failed to get access token");
        }
    }
}
