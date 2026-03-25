using System.Text;

using System.Text.Json;

using KoreNet.API.Models;

using global::Common.Fabric.Services;



namespace KoreNet.API.Services

{

    public class FnbApiService : IFnbApiService

    {

        private readonly HttpClient _httpClient;

        private readonly IConfiguration _configuration;

        private readonly ILogger<FnbApiService> _logger;
        public FnbApiService(HttpClient httpClient, IConfiguration configuration, ILogger<FnbApiService> logger)

        {
            _httpClient = httpClient;

            _configuration = configuration;

            _logger = logger;            _httpClient.BaseAddress = new Uri(_configuration["FnbApi:BaseUrl"] ?? "https://api.fnb.co.za");

        }



        public async Task<FnbTransferResult> TransferFromVaultToAccountAsync(FnbVaultToAccountRequest request)

        {

            try

            {

                var accessToken = await GetAccessTokenAsync();

                var idempotencyKey = request.IdempotencyKey ?? Guid.NewGuid().ToString("N");

                var initiatedBy = request.InitiatedBy ?? _configuration["FnbApi:ServicePrincipal"] ?? "KORENET_API";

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

                    initiated_by = initiatedBy,

                    idempotency_key = idempotencyKey,

                    transaction_date = DateTime.UtcNow.ToString("yyyy-MM-dd")

                };



                var json = JsonSerializer.Serialize(transferPayload);

                var content = new StringContent(json, Encoding.UTF8, "application/json");



                _httpClient.DefaultRequestHeaders.Clear();

                _httpClient.DefaultRequestHeaders.Add("Authorization", $"Bearer {accessToken}");

                _httpClient.DefaultRequestHeaders.Add("X-Request-ID", idempotencyKey);

                _httpClient.DefaultRequestHeaders.Add("X-Idempotency-Key", idempotencyKey);



                var response = await _httpClient.PostAsync("/v1/transfers/internal/vault-to-account", content);



                if (response.IsSuccessStatusCode)

                {

                    var responseContent = await response.Content.ReadAsStringAsync();

                    var result = JsonSerializer.Deserialize<JsonElement>(responseContent);



                    return new FnbTransferResult

                    {

                        Success = true,

                        TransferId = result.TryGetProperty("transferId", out var prop) ? prop.GetString() ?? $"TX-{idempotencyKey}" : $"TX-{idempotencyKey}",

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



        public async Task<FnbTransferResult> TransferBetweenAccountsAsync(FnbAccountToAccountRequest request)

        {

            try

            {

                var accessToken = await GetAccessTokenAsync();

                var idempotencyKey = request.IdempotencyKey ?? Guid.NewGuid().ToString("N");

                var initiatedBy = request.InitiatedBy ?? _configuration["FnbApi:ServicePrincipal"] ?? "KORENET_API";

                var transferPayload = new

                {

                    source = new

                    {

                        type = "ACCOUNT",

                        id = request.SourceAccountId,

                        currency = request.Currency

                    },

                    destination = new

                    {

                        type = "ACCOUNT",

                        id = request.DestinationAccountId,

                        currency = request.Currency

                    },

                    amount = request.Amount.ToString("F2"),

                    reference = request.Reference,

                    initiated_by = initiatedBy,

                    idempotency_key = idempotencyKey,

                    transaction_date = DateTime.UtcNow.ToString("yyyy-MM-dd")

                };



                var json = JsonSerializer.Serialize(transferPayload);

                var content = new StringContent(json, Encoding.UTF8, "application/json");



                _httpClient.DefaultRequestHeaders.Clear();

                _httpClient.DefaultRequestHeaders.Add("Authorization", $"Bearer {accessToken}");

                _httpClient.DefaultRequestHeaders.Add("X-Request-ID", idempotencyKey);

                _httpClient.DefaultRequestHeaders.Add("X-Idempotency-Key", idempotencyKey);



                var response = await _httpClient.PostAsync("/v1/transfers/internal/account-to-account", content);



                if (response.IsSuccessStatusCode)

                {

                    var responseContent = await response.Content.ReadAsStringAsync();

                    var result = JsonSerializer.Deserialize<JsonElement>(responseContent);



                    return new FnbTransferResult

                    {

                        Success = true,

                        TransferId = result.TryGetProperty("transferId", out var prop) ? prop.GetString() ?? $"TX-{idempotencyKey}" : $"TX-{idempotencyKey}",

                        Message = "FNB account to account transfer completed successfully"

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

                _logger.LogError(ex, "Error during FNB account to account transfer");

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



            var tokenClient = new HttpClient();

            tokenClient.BaseAddress = new Uri(_configuration["FnbApi:BaseUrl"] ?? "https://api.fnb.co.za");

            var response = await tokenClient.PostAsync("/auth/oauth2/token", tokenRequest);

            response.EnsureSuccessStatusCode();



            var content = await response.Content.ReadAsStringAsync();

            var tokenResponse = JsonSerializer.Deserialize<JsonElement>(content);

            return tokenResponse.GetProperty("access_token").GetString() ?? throw new InvalidOperationException("Failed to get access token");

        }

    }

}

            var response = await _httpClient.PostAsync("/auth/oauth2/token", tokenRequest);

            response.EnsureSuccessStatusCode();



            var content = await response.Content.ReadAsStringAsync();

            var tokenResponse = JsonSerializer.Deserialize<JsonElement>(content);

            return tokenResponse.GetProperty("access_token").GetString() ?? throw new InvalidOperationException("Failed to get access token"); // Production: configuration required

        }

    }

}

