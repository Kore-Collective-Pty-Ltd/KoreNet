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

            _logger = logger;
            _httpClient.BaseAddress = new Uri(FnbApiCredentialResolver.ResolveBaseUrl(_configuration));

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
                throw;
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
                throw;
            }

        }



        public async Task<FnbIso20022InitiationResult> SubmitCrossBorderPain001Async(
            FnbIso20022InitiationRequest request,
            CancellationToken ct = default)
        {
            try
            {
                var scope = _configuration["FnbApi:Iso20022Scope"] ?? "cross_border_payment iso20022";
                var accessToken = await GetAccessTokenAsync(scope);
                var idempotencyKey = request.IdempotencyKey ?? request.Uetr;
                var initiatePath = _configuration["FnbApi:Iso20022InitiatePath"]
                    ?? "/v1/payments/cross-border/iso20022/pain001";

                var payload = new
                {
                    uetr = request.Uetr,
                    kore_id = request.KoreId,
                    runbook_id = request.RunbookId,
                    transaction_id = request.TransactionId,
                    ordering_account_id = request.OrderingAccountId,
                    beneficiary_bic = request.BeneficiaryBic,
                    amount = request.Amount,
                    currency = request.Currency,
                    message_type = "pain.001.001.09",
                    iso20022_xml = request.Pain001Xml,
                    idempotency_key = idempotencyKey
                };

                var json = JsonSerializer.Serialize(payload);
                var content = new StringContent(json, Encoding.UTF8, "application/json");

                _httpClient.DefaultRequestHeaders.Clear();
                _httpClient.DefaultRequestHeaders.Add("Authorization", $"Bearer {accessToken}");
                _httpClient.DefaultRequestHeaders.Add("X-Request-ID", idempotencyKey);
                _httpClient.DefaultRequestHeaders.Add("X-Idempotency-Key", idempotencyKey);

                var response = await _httpClient.PostAsync(initiatePath, content, ct);
                var responseContent = await response.Content.ReadAsStringAsync(ct);

                if (!response.IsSuccessStatusCode)
                {
                    _logger.LogError("FNB ISO20022 initiate failed {Status}: {Body}", response.StatusCode, responseContent);
                    return new FnbIso20022InitiationResult
                    {
                        Success = false,
                        Uetr = request.Uetr,
                        Error = $"FNB ISO20022 error ({response.StatusCode}): {responseContent}"
                    };
                }

                var result = JsonSerializer.Deserialize<JsonElement>(responseContent);
                var paymentId = result.TryGetProperty("paymentId", out var pid) ? pid.GetString()
                    : result.TryGetProperty("payment_id", out var pid2) ? pid2.GetString()
                    : $"FNB-PAY-{idempotencyKey}";

                return new FnbIso20022InitiationResult
                {
                    Success = true,
                    FnbPaymentId = paymentId,
                    Uetr = request.Uetr,
                    KoreId = request.KoreId,
                    Status = result.TryGetProperty("status", out var st) ? st.GetString() : "SUBMITTED",
                    Channel = "FNB_H2H"
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "FNB cross-border pain.001 submission failed for UETR {Uetr}", request.Uetr);
                return new FnbIso20022InitiationResult
                {
                    Success = false,
                    Uetr = request.Uetr,
                    Error = ex.Message
                };
            }
        }

        public async Task<IReadOnlyList<FnbIso20022InboundAckRequest>> PollCrossBorderStatusesAsync(
            string uetr,
            string? fnbPaymentId,
            CancellationToken ct = default)
        {
            var acks = new List<FnbIso20022InboundAckRequest>();
            try
            {
                var scope = _configuration["FnbApi:Iso20022Scope"] ?? "cross_border_payment iso20022";
                var accessToken = await GetAccessTokenAsync(scope);
                var statusPathTemplate = _configuration["FnbApi:Iso20022StatusPath"]
                    ?? "/v1/payments/cross-border/iso20022/status/{uetr}";
                var statusPath = statusPathTemplate.Replace("{uetr}", Uri.EscapeDataString(uetr), StringComparison.Ordinal);

                _httpClient.DefaultRequestHeaders.Clear();
                _httpClient.DefaultRequestHeaders.Add("Authorization", $"Bearer {accessToken}");
                _httpClient.DefaultRequestHeaders.Add("X-Request-ID", uetr);

                var response = await _httpClient.GetAsync(statusPath, ct);
                if (!response.IsSuccessStatusCode)
                {
                    return acks;
                }

                var body = await response.Content.ReadAsStringAsync(ct);
                var doc = JsonSerializer.Deserialize<JsonElement>(body);

                if (doc.TryGetProperty("pain002", out var pain002) && pain002.ValueKind == JsonValueKind.Object)
                {
                    acks.Add(MapStatusPayload(pain002, uetr, "pain.002.001.10", "FNB_API_POLL"));
                }
                if (doc.TryGetProperty("pacs002", out var pacs002) && pacs002.ValueKind == JsonValueKind.Object)
                {
                    acks.Add(MapStatusPayload(pacs002, uetr, "pacs.002.001.10", "FNB_API_POLL"));
                }
                if (acks.Count == 0 && doc.TryGetProperty("groupStatus", out _))
                {
                    acks.Add(new FnbIso20022InboundAckRequest
                    {
                        Uetr = uetr,
                        MessageType = doc.TryGetProperty("messageType", out var mt) ? mt.GetString() ?? "pain.002.001.10" : "pain.002.001.10",
                        GroupStatus = doc.TryGetProperty("groupStatus", out var gs) ? gs.GetString() : null,
                        TransactionStatus = doc.TryGetProperty("transactionStatus", out var ts) ? ts.GetString() : null,
                        StatusReason = doc.TryGetProperty("statusReason", out var sr) ? sr.GetString() : null,
                        Iso20022Xml = doc.TryGetProperty("iso20022Xml", out var xml) ? xml.GetString() : null,
                        Source = "FNB_API_POLL"
                    });
                }
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "FNB status poll failed for UETR {Uetr}", uetr);
            }

            return acks;
        }

        private static FnbIso20022InboundAckRequest MapStatusPayload(
            JsonElement node,
            string uetr,
            string defaultMessageType,
            string source)
        {
            return new FnbIso20022InboundAckRequest
            {
                Uetr = uetr,
                MessageType = node.TryGetProperty("messageType", out var mt) ? mt.GetString() ?? defaultMessageType : defaultMessageType,
                GroupStatus = node.TryGetProperty("groupStatus", out var gs) ? gs.GetString() : null,
                TransactionStatus = node.TryGetProperty("transactionStatus", out var ts) ? ts.GetString() : null,
                StatusReason = node.TryGetProperty("statusReason", out var sr) ? sr.GetString() : null,
                Iso20022Xml = node.TryGetProperty("iso20022Xml", out var xml) ? xml.GetString() : null,
                Source = source
            };
        }

        private async Task<string> GetAccessTokenAsync(string scope = "internal_transfer")
        {
            FnbApiCredentialResolver.EnsureOAuthConfigured(_configuration);
            var clientId = FnbApiCredentialResolver.ResolveClientId(_configuration)!;
            var clientSecret = FnbApiCredentialResolver.ResolveClientSecret(_configuration)!;

            var tokenRequest = new FormUrlEncodedContent(new[]
            {
                new KeyValuePair<string, string>("grant_type", "client_credentials"),
                new KeyValuePair<string, string>("client_id", clientId),
                new KeyValuePair<string, string>("client_secret", clientSecret),
                new KeyValuePair<string, string>("scope", scope)
            });

            var tokenClient = new HttpClient
            {
                BaseAddress = new Uri(FnbApiCredentialResolver.ResolveBaseUrl(_configuration))
            };
            var response = await tokenClient.PostAsync("/auth/oauth2/token", tokenRequest);
            if (!response.IsSuccessStatusCode)
            {
                var errorBody = await response.Content.ReadAsStringAsync();
                _logger.LogError(
                    "FNB OAuth token request failed {Status}. SovereignStackPath={SovereignPath}",
                    response.StatusCode,
                    FnbApiCredentialResolver.RequiresSovereignStackPath(_configuration));
                throw new HttpRequestException(
                    $"FNB OAuth token error ({(int)response.StatusCode}): {errorBody}");
            }

            var content = await response.Content.ReadAsStringAsync();
            var tokenResponse = JsonSerializer.Deserialize<JsonElement>(content);
            return tokenResponse.GetProperty("access_token").GetString()
                ?? throw new InvalidOperationException("Failed to get access token");
        }

    }

}
