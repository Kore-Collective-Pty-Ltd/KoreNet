using System.Net.Http.Headers;
using System.Text;
using System.Text.Json;
using KoreNet.API.Models;
using KoreNet.API.Models.OpenBanking;

namespace KoreNet.API.Services
{
    public class TrueLayerOpenBankingProvider : IOpenBankingProvider
    {
        private readonly HttpClient _httpClient;
        private readonly IConfiguration _configuration;
        private readonly ILogger<TrueLayerOpenBankingProvider> _logger;
        private readonly string? _clientId;
        private readonly string? _clientSecret;
        private readonly string? _redirectUri;
        private readonly string _baseUrl;

        public string ProviderName => "TrueLayer";

        public TrueLayerOpenBankingProvider(
            IHttpClientFactory httpClientFactory,
            IConfiguration configuration,
            ILogger<TrueLayerOpenBankingProvider> logger)
        {
            _httpClient = httpClientFactory.CreateClient("TrueLayer");
            _configuration = configuration;
            _logger = logger;
            
            _clientId = configuration["OpenBanking:TrueLayer:ClientId"];
            _clientSecret = configuration["OpenBanking:TrueLayer:ClientSecret"];
            _redirectUri = configuration["OpenBanking:TrueLayer:RedirectUri"] ?? "https://api.korenet.cloud/api/open-banking/consent/callback";
            _baseUrl = configuration["OpenBanking:TrueLayer:BaseUrl"] ?? "https://api.truelayer.com";
            
            _httpClient.BaseAddress = new Uri(_baseUrl);
        }

        private void EnsureConfigured()
        {
            if (string.IsNullOrEmpty(_clientId) || string.IsNullOrEmpty(_clientSecret))
            {
                throw new InvalidOperationException("TrueLayer OpenBanking provider is not configured. Please set OpenBanking:TrueLayer:ClientId and ClientSecret in configuration or Azure Key Vault.");
            }
        }

        public async Task<ConsentAuthorizationResult> CreateConsentAsync(BankConsent consent, string[] permissions)
        {
            EnsureConfigured();

            try
            {
                var scope = string.Join(" ", permissions.Select(p => p.ToLowerInvariant()));
                // PRODUCTION: ID generation requires real KoreID service integration
                _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
                throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
                // PRODUCTION: ID generation requires real KoreID service integration
                _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
                throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");

                consent.RedirectState = state;
                consent.RedirectNonce = nonce;
                consent.Scope = scope;

                var authUrl = $"{_baseUrl}/?response_type=code&client_id={_clientId}&scope={Uri.EscapeDataString(scope)}&redirect_uri={Uri.EscapeDataString(_redirectUri!)}&state={state}&nonce={nonce}&enable_mock=false";

                _logger.LogInformation("Created TrueLayer consent authorization URL for consent {ConsentId}", consent.ConsentId);

                return new ConsentAuthorizationResult
                {
                    Status = "pending",
                    AuthorizationUrl = authUrl,
                    ExpiresAt = DateTime.UtcNow.AddHours(1)
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error creating TrueLayer consent");
                throw;
            }
        }

        public async Task<TokenExchangeResult> ExchangeCodeForTokenAsync(string code, string state)
        {
            EnsureConfigured();

            try
            {
                var requestBody = new Dictionary<string, string>
                {
                    { "grant_type", "authorization_code" },
                    { "client_id", _clientId! },
                    { "client_secret", _clientSecret! },
                    { "redirect_uri", _redirectUri! },
                    { "code", code }
                };

                var request = new HttpRequestMessage(HttpMethod.Post, "/connect/token")
                {
                    Content = new FormUrlEncodedContent(requestBody)
                };

                var response = await _httpClient.SendAsync(request);
                var responseContent = await response.Content.ReadAsStringAsync();

                if (!response.IsSuccessStatusCode)
                {
                    _logger.LogError("TrueLayer token exchange failed: {StatusCode} - {Response}", response.StatusCode, responseContent);
                    return new TokenExchangeResult
                    {
                        Success = false,
                        Error = $"Token exchange failed: {response.StatusCode}"
                    };
                }

                var tokenResponse = JsonSerializer.Deserialize<JsonElement>(responseContent);
                var accessToken = tokenResponse.GetProperty("access_token").GetString();
                var refreshToken = tokenResponse.TryGetProperty("refresh_token", out var rt) ? rt.GetString() : null;
                var expiresIn = tokenResponse.TryGetProperty("expires_in", out var exp) ? exp.GetInt32() : 3600;

                return new TokenExchangeResult
                {
                    Success = true,
                    AccessToken = accessToken,
                    RefreshToken = refreshToken,
                    ExpiresAt = DateTime.UtcNow.AddSeconds(expiresIn)
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error exchanging code for token");
                return new TokenExchangeResult
                {
                    Success = false,
                    Error = ex.Message
                };
            }
        }

        public async Task<IEnumerable<Models.OpenBanking.LinkedBankAccount>> FetchAccountsAsync(string accessToken)
        {
            EnsureConfigured();

            try
            {
                var request = new HttpRequestMessage(HttpMethod.Get, "/data/v1/accounts");
                request.Headers.Authorization = new AuthenticationHeaderValue("Bearer", accessToken);

                var response = await _httpClient.SendAsync(request);
                var responseContent = await response.Content.ReadAsStringAsync();

                if (!response.IsSuccessStatusCode)
                {
                    _logger.LogError("TrueLayer fetch accounts failed: {StatusCode} - {Response}", response.StatusCode, responseContent);
                    return Array.Empty<Models.OpenBanking.LinkedBankAccount>();
                }

                var accountsResponse = JsonSerializer.Deserialize<JsonElement>(responseContent);
                var results = accountsResponse.GetProperty("results");

                var accounts = new List<Models.OpenBanking.LinkedBankAccount>();
                foreach (var account in results.EnumerateArray())
                {
                    accounts.Add(new Models.OpenBanking.LinkedBankAccount
                    {
                        ProviderAccountId = account.GetProperty("account_id").GetString() ?? "",
                        Provider = "TrueLayer",
                        Name = account.TryGetProperty("display_name", out var name) ? name.GetString() : null,
                        AccountNumber = account.TryGetProperty("account_number", out var accNum) ? accNum.GetProperty("number").GetString() : null,
                        SortCode = account.TryGetProperty("account_number", out var accNum2) ? accNum2.GetProperty("sort_code").GetString() : null,
                        Iban = account.TryGetProperty("account_number", out var accNum3) ? accNum3.GetProperty("iban").GetString() : null,
                        Currency = account.GetProperty("currency").GetString(),
                        AccountType = account.GetProperty("account_type").GetString(),
                        LastRefreshedAt = DateTime.UtcNow
                    });
                }

                _logger.LogInformation("Fetched {Count} accounts from TrueLayer", accounts.Count);
                return accounts;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error fetching accounts from TrueLayer");
                return Array.Empty<Models.OpenBanking.LinkedBankAccount>();
            }
        }

        public async Task<IEnumerable<Transaction>> FetchTransactionsAsync(string accessToken, string accountId, DateTime? fromDate, DateTime? toDate)
        {
            EnsureConfigured();

            try
            {
                var from = fromDate?.ToString("yyyy-MM-dd") ?? DateTime.UtcNow.AddMonths(-3).ToString("yyyy-MM-dd");
                var to = toDate?.ToString("yyyy-MM-dd") ?? DateTime.UtcNow.ToString("yyyy-MM-dd");
                
                var request = new HttpRequestMessage(HttpMethod.Get, $"/data/v1/accounts/{accountId}/transactions?from={from}&to={to}");
                request.Headers.Authorization = new AuthenticationHeaderValue("Bearer", accessToken);

                var response = await _httpClient.SendAsync(request);
                var responseContent = await response.Content.ReadAsStringAsync();

                if (!response.IsSuccessStatusCode)
                {
                    _logger.LogError("TrueLayer fetch transactions failed: {StatusCode} - {Response}", response.StatusCode, responseContent);
                    return Array.Empty<Transaction>();
                }

                var transactionsResponse = JsonSerializer.Deserialize<JsonElement>(responseContent);
                var results = transactionsResponse.GetProperty("results");

                var transactions = new List<Transaction>();
                foreach (var txn in results.EnumerateArray())
                {
                    transactions.Add(new Transaction
                    {
                        TransactionId = txn.GetProperty("transaction_id").GetString() ?? "",
                        Amount = txn.GetProperty("amount").GetDecimal(),
                        Currency = txn.GetProperty("currency").GetString() ?? "",
                        BookingDate = txn.GetProperty("timestamp").GetDateTime(),
                        Reference = txn.TryGetProperty("description", out var desc) ? desc.GetString() : null,
                        TransactionType = txn.GetProperty("transaction_type").GetString()
                    });
                }

                _logger.LogInformation("Fetched {Count} transactions from TrueLayer for account {AccountId}", transactions.Count, accountId);
                return transactions;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error fetching transactions from TrueLayer");
                return Array.Empty<Transaction>();
            }
        }

        public async Task<BalanceInformation> FetchBalanceAsync(string accessToken, string accountId)
        {
            EnsureConfigured();

            try
            {
                var request = new HttpRequestMessage(HttpMethod.Get, $"/data/v1/accounts/{accountId}/balance");
                request.Headers.Authorization = new AuthenticationHeaderValue("Bearer", accessToken);

                var response = await _httpClient.SendAsync(request);
                var responseContent = await response.Content.ReadAsStringAsync();

                if (!response.IsSuccessStatusCode)
                {
                    _logger.LogError("TrueLayer fetch balance failed: {StatusCode} - {Response}", response.StatusCode, responseContent);
                    throw new InvalidOperationException($"Failed to fetch balance: {response.StatusCode}");
                }

                var balanceResponse = JsonSerializer.Deserialize<JsonElement>(responseContent);
                var results = balanceResponse.GetProperty("results").EnumerateArray().First();

                return new BalanceInformation
                {
                    AccountId = accountId,
                    AvailableBalance = results.GetProperty("available").GetDecimal(),
                    BookedBalance = results.GetProperty("current").GetDecimal(),
                    Currency = results.GetProperty("currency").GetString() ?? "",
                    LastUpdated = DateTime.UtcNow
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error fetching balance from TrueLayer");
                throw;
            }
        }

        public async Task<TokenRefreshResult> RefreshTokenAsync(string refreshToken)
        {
            EnsureConfigured();

            try
            {
                var requestBody = new Dictionary<string, string>
                {
                    { "grant_type", "refresh_token" },
                    { "client_id", _clientId! },
                    { "client_secret", _clientSecret! },
                    { "refresh_token", refreshToken }
                };

                var request = new HttpRequestMessage(HttpMethod.Post, "/connect/token")
                {
                    Content = new FormUrlEncodedContent(requestBody)
                };

                var response = await _httpClient.SendAsync(request);
                var responseContent = await response.Content.ReadAsStringAsync();

                if (!response.IsSuccessStatusCode)
                {
                    _logger.LogError("TrueLayer token refresh failed: {StatusCode} - {Response}", response.StatusCode, responseContent);
                    return new TokenRefreshResult
                    {
                        Success = false,
                        Error = $"Token refresh failed: {response.StatusCode}"
                    };
                }

                var tokenResponse = JsonSerializer.Deserialize<JsonElement>(responseContent);
                var accessToken = tokenResponse.GetProperty("access_token").GetString();
                var newRefreshToken = tokenResponse.TryGetProperty("refresh_token", out var rt) ? rt.GetString() : refreshToken;
                var expiresIn = tokenResponse.TryGetProperty("expires_in", out var exp) ? exp.GetInt32() : 3600;

                return new TokenRefreshResult
                {
                    Success = true,
                    AccessToken = accessToken,
                    RefreshToken = newRefreshToken,
                    ExpiresAt = DateTime.UtcNow.AddSeconds(expiresIn)
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error refreshing token");
                return new TokenRefreshResult
                {
                    Success = false,
                    Error = ex.Message
                };
            }
        }

        public async Task<bool> RevokeConsentAsync(string accessToken)
        {
            EnsureConfigured();

            try
            {
                var request = new HttpRequestMessage(HttpMethod.Post, "/connect/revoke")
                {
                    Content = new FormUrlEncodedContent(new Dictionary<string, string>
                    {
                        { "token", accessToken },
                        { "client_id", _clientId! },
                        { "client_secret", _clientSecret! }
                    })
                };

                var response = await _httpClient.SendAsync(request);
                
                if (!response.IsSuccessStatusCode)
                {
                    _logger.LogWarning("TrueLayer revoke consent returned {StatusCode}", response.StatusCode);
                }

                return response.IsSuccessStatusCode;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error revoking consent");
                return false;
            }
        }
    }
}
