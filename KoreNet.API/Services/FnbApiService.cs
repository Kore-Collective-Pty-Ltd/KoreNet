using System.Net.Http.Headers;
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

        public Task<FnbPaymentResult> SubmitRtcPaymentAsync(FnbRtcPaymentRequest request, CancellationToken cancellationToken = default) =>
            SubmitDomesticPaymentAsync(request, "RtcPaymentPath", "/payments/rtc", "FNB_RTC", cancellationToken);

        public Task<FnbPaymentResult> SubmitImmediatePaymentAsync(FnbRtcPaymentRequest request, CancellationToken cancellationToken = default) =>
            SubmitDomesticPaymentAsync(request, "ImmediatePaymentPath", "/payments/immediate", "FNB_IMMEDIATE", cancellationToken);

        public Task<FnbPaymentResult> SubmitEftPaymentAsync(FnbRtcPaymentRequest request, CancellationToken cancellationToken = default) =>
            SubmitDomesticPaymentAsync(request, "EftPaymentPath", "/eft/payments", "FNB_EFT", cancellationToken);

        public Task<FnbPaymentResult> GetPaymentStatusAsync(string instructionId, CancellationToken cancellationToken = default)
        {
            FnbApiCredentialResolver.EnsureOAuthConfigured(_configuration);
            var scope = ResolveDomesticOAuthScope();
            return GetPaymentStatusCoreAsync(instructionId, scope, cancellationToken);
        }

        public Task<FnbPaymentResult> GetPaymentHistoryAsync(
            string? accountNumber,
            DateTime? from,
            DateTime? to,
            CancellationToken cancellationToken = default)
        {
            FnbApiCredentialResolver.EnsureOAuthConfigured(_configuration);
            var scope = ResolveDomesticOAuthScope();
            return GetPaymentHistoryCoreAsync(accountNumber, from, to, scope, cancellationToken);
        }

        private async Task<FnbPaymentResult> GetPaymentStatusCoreAsync(
            string instructionId,
            string scope,
            CancellationToken cancellationToken)
        {
            var token = await GetAccessTokenAsync(scope, cancellationToken);
            var pathTemplate = _configuration["FnbApi:PaymentStatusPath"] ?? "/payments/status/{instructionId}";
            var path = pathTemplate.Replace("{instructionId}", Uri.EscapeDataString(instructionId), StringComparison.Ordinal);
            return await SendDomesticAsync(HttpMethod.Get, path, null, instructionId, "FNB_STATUS", token, cancellationToken);
        }

        private async Task<FnbPaymentResult> GetPaymentHistoryCoreAsync(
            string? accountNumber,
            DateTime? from,
            DateTime? to,
            string scope,
            CancellationToken cancellationToken)
        {
            var token = await GetAccessTokenAsync(scope, cancellationToken);
            var path = _configuration["FnbApi:PaymentHistoryPath"] ?? "/payments/history";
            var query = new List<string>();
            if (!string.IsNullOrWhiteSpace(accountNumber))
            {
                query.Add($"accountNumber={Uri.EscapeDataString(accountNumber)}");
            }
            if (from.HasValue)
            {
                query.Add($"from={Uri.EscapeDataString(from.Value.ToString("O"))}");
            }
            if (to.HasValue)
            {
                query.Add($"to={Uri.EscapeDataString(to.Value.ToString("O"))}");
            }
            if (query.Count > 0)
            {
                path += "?" + string.Join("&", query);
            }

            return await SendDomesticAsync(HttpMethod.Get, path, null, null, "FNB_HISTORY", token, cancellationToken);
        }

        private async Task<FnbPaymentResult> SubmitDomesticPaymentAsync(
            FnbRtcPaymentRequest request,
            string pathConfigKey,
            string defaultPath,
            string channel,
            CancellationToken cancellationToken)
        {
            FnbApiCredentialResolver.EnsureOAuthConfigured(_configuration);
            var scope = ResolveDomesticOAuthScope();
            var token = await GetAccessTokenAsync(scope, cancellationToken);
            var instructionId = request.InstructionId
                ?? request.Uetr
                ?? Guid.NewGuid().ToString("N");
            var path = _configuration[$"FnbApi:{pathConfigKey}"] ?? defaultPath;
            var payload = new
            {
                instructionId,
                debtorAccount = request.SenderAccount,
                creditorAccount = request.BeneficiaryAccount,
                creditorName = request.BeneficiaryName,
                amount = request.Amount,
                currency = request.Currency,
                reference = request.Reference,
                endToEndId = request.Uetr,
                koreId = request.KoreId,
                correlationId = request.CorrelationId
            };

            return await SendDomesticAsync(HttpMethod.Post, path, payload, instructionId, channel, token, cancellationToken);
        }

        private async Task<FnbPaymentResult> SendDomesticAsync(
            HttpMethod method,
            string path,
            object? payload,
            string? instructionId,
            string channel,
            string token,
            CancellationToken cancellationToken)
        {
            var baseUrl = FnbApiCredentialResolver.ResolveRtcBaseUrl(_configuration).TrimEnd('/');
            using var request = new HttpRequestMessage(method, new Uri($"{baseUrl}{path}"));
            request.Headers.Authorization = new AuthenticationHeaderValue("Bearer", token);
            if (payload is not null)
            {
                request.Content = new StringContent(
                    JsonSerializer.Serialize(payload),
                    Encoding.UTF8,
                    "application/json");
            }

            var response = await _httpClient.SendAsync(request, cancellationToken);
            var body = await response.Content.ReadAsStringAsync(cancellationToken);
            object? raw = null;
            try
            {
                raw = JsonSerializer.Deserialize<JsonElement>(body);
            }
            catch
            {
                raw = body;
            }

            if (!response.IsSuccessStatusCode)
            {
                _logger.LogWarning(
                    "[FNB:{Channel}] HTTP {Status} path={Path} instructionId={InstructionId}",
                    channel, (int)response.StatusCode, path, instructionId);
                return new FnbPaymentResult
                {
                    Success = false,
                    InstructionId = instructionId,
                    Status = response.StatusCode.ToString(),
                    Error = body,
                    Channel = channel,
                    HttpStatus = (int)response.StatusCode,
                    Raw = raw
                };
            }

            var status = ExtractStatus(raw);
            return new FnbPaymentResult
            {
                Success = true,
                InstructionId = instructionId ?? ExtractInstructionId(raw),
                Status = status ?? "SUBMITTED",
                Channel = channel,
                HttpStatus = (int)response.StatusCode,
                Raw = raw
            };
        }

        private string ResolveDomesticOAuthScope() =>
            _configuration["FnbApi:RtcOAuthScope"]
            ?? _configuration["FnbApi:OAuthScope"]
            ?? "payments rtc payshap";

        private static string? ExtractStatus(object? raw)
        {
            if (raw is not JsonElement node)
            {
                return null;
            }

            foreach (var key in new[] { "status", "paymentStatus", "transactionStatus", "groupStatus" })
            {
                if (node.TryGetProperty(key, out var prop) && prop.ValueKind == JsonValueKind.String)
                {
                    return prop.GetString();
                }
            }

            return null;
        }

        private static string? ExtractInstructionId(object? raw)
        {
            if (raw is not JsonElement node)
            {
                return null;
            }

            foreach (var key in new[] { "instructionId", "instruction_id", "paymentId", "id" })
            {
                if (node.TryGetProperty(key, out var prop) && prop.ValueKind == JsonValueKind.String)
                {
                    return prop.GetString();
                }
            }

            return null;
        }

        private async Task<string> GetAccessTokenAsync(string scope = "internal_transfer", CancellationToken cancellationToken = default)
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

            var tokenPath = _configuration["FnbApi:OAuthTokenPath"] ?? "/auth/oauth2/token";
            var baseUrl = FnbApiCredentialResolver.ResolveBaseUrl(_configuration).TrimEnd('/');
            using var tokenClient = new HttpClient { BaseAddress = new Uri(baseUrl) };
            var response = await tokenClient.PostAsync(tokenPath, tokenRequest, cancellationToken);
            response.EnsureSuccessStatusCode();

            var content = await response.Content.ReadAsStringAsync(cancellationToken);
            var tokenResponse = JsonSerializer.Deserialize<JsonElement>(content);
            return tokenResponse.GetProperty("access_token").GetString()
                ?? throw new InvalidOperationException("Failed to get access token");
        }
    }
}
