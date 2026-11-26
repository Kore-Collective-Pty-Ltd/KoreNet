using System;

using System.Collections.Generic;

using System.Net.Http;

using System.Text;

using System.Text.Json;

using System.Threading.Tasks;

using Microsoft.Extensions.Configuration;

using Microsoft.Extensions.Logging;

using global::Common.Fabric.Audit;

using global::Common.Fabric.Services;

using KoreNet.API.Models;



namespace KoreNet.API.Services

{

    public class StanlibApiService : IStanlibApiService

    {

        private readonly HttpClient _httpClient;

        private readonly IConfiguration _configuration;

        private readonly IAuditTrail _auditTrail;

        private readonly ILogger<StanlibApiService> _logger;

        private readonly string _baseUrl;

        private readonly string _clientId;

        private readonly string _clientSecret;



        public StanlibApiService(

            HttpClient httpClient,

            IConfiguration configuration,

            IAuditTrail auditTrail,

            ILogger<StanlibApiService> logger)

        {

            _httpClient = httpClient;

            _configuration = configuration;

            _auditTrail = auditTrail;

            _logger = logger;

            _baseUrl = _configuration["StanlibApi:BaseUrl"] ?? "https://api.stanlib.com";

            _clientId = _configuration["StanlibApi:ClientId"] ?? throw new InvalidOperationException("Stanlib Client ID not configured"); // Production: operation guard

            _clientSecret = _configuration["StanlibApi:ClientSecret"] ?? throw new InvalidOperationException("Stanlib Client Secret not configured"); // Production: operation guard

        }



        public async Task<string> GetAccessTokenAsync()
        {

            var tokenUrl = $"{_baseUrl}/auth/oauth2/token";

            var payload = new Dictionary<string, string>

            {

                {"grant_type", "client_credentials"},

                {"client_id", _clientId},

                {"client_secret", _clientSecret},

                {"scope", "internal_transfer"}

            };



            var content = new FormUrlEncodedContent(payload);

            var response = await _httpClient.PostAsync(tokenUrl, content);



            if (!response.IsSuccessStatusCode)
            {

                var error = await response.Content.ReadAsStringAsync();

                throw new HttpRequestException($"Stanlib auth failed: {error}");

            }



            var responseContent = await response.Content.ReadAsStringAsync();

            var tokenResponse = JsonSerializer.Deserialize<JsonElement>(responseContent);

            return tokenResponse.GetProperty("access_token").GetString() ?? throw new InvalidOperationException("No access token received"); // Production: operation guard

        }



        public async Task<StanlibTransferResult> TransferFromVaultToAccountAsync(StanlibVaultToAccountRequest request)
        {

            var accessToken = await GetAccessTokenAsync();

            var transferUrl = $"{_baseUrl}/v1/transfers/internal/vault-to-account";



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

                initiated_by = "KORENET_API",

                transaction_date = DateTime.Now.ToString("yyyy-MM-dd")
            };



            var json = JsonSerializer.Serialize(transferPayload);

            var content = new StringContent(json, Encoding.UTF8, "application/json");



            _httpClient.DefaultRequestHeaders.Clear();

            _httpClient.DefaultRequestHeaders.Add("Authorization", $"Bearer {accessToken}");

            _httpClient.DefaultRequestHeaders.Add("X-Request-ID", $"{DateTime.UtcNow:yyyyMMddHHmmssffff}");



            var response = await _httpClient.PostAsync(transferUrl, content);



            if (response.IsSuccessStatusCode)
            {

                var responseContent = await response.Content.ReadAsStringAsync();

                var result = JsonSerializer.Deserialize<JsonElement>(responseContent);



                

                await _auditTrail.LogAsync("stanlib_vault_to_account_success", new

                {

                    vaultId = request.VaultId,

                    accountId = request.AccountId,

                    amount = request.Amount,

                    currency = request.Currency,

                    response = responseContent

                });



                return new StanlibTransferResult

                {

                    Success = true,

                    TransferId = result.TryGetProperty("transfer_id", out var tid) ? tid.GetString() ?? $"TX-{DateTime.UtcNow:yyyyMMddHHmmssffff}" : $"TX-{DateTime.UtcNow:yyyyMMddHHmmssffff}",

                    Message = "Transfer completed successfully"

                };

            }

            else

            {

                var error = await response.Content.ReadAsStringAsync();

                await _auditTrail.LogAsync("stanlib_vault_to_account_error", new

                {

                    vaultId = request.VaultId,

                    accountId = request.AccountId,

                    error = error,

                    statusCode = response.StatusCode

                });



                return new StanlibTransferResult

                {

                    Success = false,

                    Error = $"Stanlib transfer failed ({response.StatusCode}): {error}"

                };

            }

        }

    }

}

