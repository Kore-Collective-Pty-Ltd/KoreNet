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

                    var transferId = result.TryGetProperty("transferId", out var prop)
                        ? prop.GetString()
                        : null;
                    if (string.IsNullOrWhiteSpace(transferId))
                    {
                        _logger.LogError(
                            "FNB vault-to-account transfer returned 2xx without transferId; outcome UNKNOWN for idempotency key {IdempotencyKey}",
                            idempotencyKey);
                        return new FnbTransferResult
                        {
                            Success = false,
                            Error = "FNB response missing transferId; transfer outcome is UNKNOWN"
                        };
                    }



                    return new FnbTransferResult

                    {

                        Success = true,

                        TransferId = transferId,

                        Message = "FNB vault to account transfer submitted"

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

                    var transferId = result.TryGetProperty("transferId", out var prop)
                        ? prop.GetString()
                        : null;
                    if (string.IsNullOrWhiteSpace(transferId))
                    {
                        _logger.LogError(
                            "FNB account-to-account transfer returned 2xx without transferId; outcome UNKNOWN for idempotency key {IdempotencyKey}",
                            idempotencyKey);
                        return new FnbTransferResult
                        {
                            Success = false,
                            Error = "FNB response missing transferId; transfer outcome is UNKNOWN"
                        };
                    }



                    return new FnbTransferResult

                    {

                        Success = true,

                        TransferId = transferId,

                        Message = "FNB account to account transfer submitted"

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
                        Transmitted = true,
                        Uetr = request.Uetr,
                        Error = $"FNB ISO20022 error ({response.StatusCode}): {responseContent}"
                    };
                }

                var result = JsonSerializer.Deserialize<JsonElement>(responseContent);
                var paymentId = result.TryGetProperty("paymentId", out var pid) ? pid.GetString()
                    : result.TryGetProperty("payment_id", out var pid2) ? pid2.GetString()
                    : result.TryGetProperty("instructionId", out var iid) ? iid.GetString()
                    : result.TryGetProperty("instruction_id", out var iid2) ? iid2.GetString()
                    : null;

                if (string.IsNullOrWhiteSpace(paymentId))
                {
                    _logger.LogError(
                        "FNB ISO20022 initiate returned 2xx without a bank payment id for UETR {Uetr}",
                        request.Uetr);
                    return new FnbIso20022InitiationResult
                    {
                        Success = false,
                        Transmitted = true,
                        Uetr = request.Uetr,
                        KoreId = request.KoreId,
                        Error = "FNB response missing paymentId; submission outcome is UNKNOWN"
                    };
                }

                // 2xx means FNB accepted the transmission, not that it accepted the payment:
                // the rail answers 200 with an instruction id and can still reject on pain.002.
                return new FnbIso20022InitiationResult
                {
                    Success = true,
                    Transmitted = true,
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
                    // The throw may have come from the POST or from reading the reply, so whether
                    // FNB saw the instruction is genuinely unknown.
                    Transmitted = null,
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

        public Task<FnbPaymentResult> SubmitRtcPaymentAsync(FnbRtcPaymentRequest request, CancellationToken cancellationToken = default)
            => SubmitDomesticPaymentAsync("rtc", "/v1/payments/rtc", request, cancellationToken);

        public Task<FnbPaymentResult> SubmitImmediatePaymentAsync(FnbRtcPaymentRequest request, CancellationToken cancellationToken = default)
            => SubmitDomesticPaymentAsync("immediate", "/v1/payments/immediate", request, cancellationToken);

        public Task<FnbPaymentResult> SubmitEftPaymentAsync(FnbRtcPaymentRequest request, CancellationToken cancellationToken = default)
            => SubmitDomesticPaymentAsync("eft", "/v1/eft/payments", request, cancellationToken);

        public Task<FnbPaymentResult> GetPaymentStatusAsync(string instructionId, CancellationToken cancellationToken = default)
            => QueryDomesticPaymentAsync(
                "status",
                $"/v1/payments/status/{Uri.EscapeDataString(instructionId)}",
                instructionId,
                cancellationToken,
                null,
                null,
                null);

        public Task<FnbPaymentResult> GetPaymentHistoryAsync(
            string? accountNumber,
            DateTime? from,
            DateTime? to,
            CancellationToken cancellationToken = default)
        {
            var query = new List<string>();
            if (!string.IsNullOrWhiteSpace(accountNumber))
            {
                query.Add($"accountNumber={Uri.EscapeDataString(accountNumber)}");
            }
            if (from is not null)
            {
                query.Add($"from={Uri.EscapeDataString(from.Value.ToString("O"))}");
            }
            if (to is not null)
            {
                query.Add($"to={Uri.EscapeDataString(to.Value.ToString("O"))}");
            }

            var path = "/v1/payments/history";
            if (query.Count > 0)
            {
                path += "?" + string.Join("&", query);
            }

            return QueryDomesticPaymentAsync("history", path, accountNumber, cancellationToken, accountNumber, from, to);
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

        private async Task<FnbPaymentResult> SubmitDomesticPaymentAsync(
            string channel,
            string path,
            FnbRtcPaymentRequest request,
            CancellationToken ct = default)
        {
            try
            {
                var accessToken = await GetAccessTokenAsync();
                var instructionId = request.InstructionId ?? request.CorrelationId ?? request.Uetr ?? Guid.NewGuid().ToString("N");
                var initiatedBy = request.KoreId ?? _configuration["FnbApi:ServicePrincipal"] ?? "KORENET_API";

                var payload = new
                {
                    instruction_id = instructionId,
                    sender_account = request.SenderAccount,
                    beneficiary_account = request.BeneficiaryAccount,
                    beneficiary_name = request.BeneficiaryName,
                    amount = request.Amount,
                    currency = request.Currency,
                    reference = request.Reference,
                    uetr = request.Uetr,
                    kore_id = request.KoreId,
                    correlation_id = request.CorrelationId ?? instructionId,
                    initiated_by = initiatedBy,
                    channel = channel
                };

                var response = await SendJsonAsync(HttpMethod.Post, path, payload, accessToken, instructionId, ct);
                return await BuildPaymentResultAsync(response, channel, instructionId, ct);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "FNB {Channel} submission failed for instruction {InstructionId}", channel, request.InstructionId ?? request.CorrelationId ?? request.Uetr);
                return new FnbPaymentResult
                {
                    Success = false,
                    InstructionId = request.InstructionId ?? request.CorrelationId ?? request.Uetr,
                    Status = "FAILED",
                    Error = ex.Message,
                    Channel = channel.ToUpperInvariant(),
                    HttpStatus = StatusCodes.Status502BadGateway
                };
            }
        }

        private async Task<FnbPaymentResult> QueryDomesticPaymentAsync(
            string channel,
            string path,
            string? instructionId,
            CancellationToken ct,
            string? accountNumber,
            DateTime? from,
            DateTime? to)
        {
            try
            {
                var accessToken = await GetAccessTokenAsync();
                var response = await SendJsonAsync(HttpMethod.Get, path, null, accessToken, instructionId ?? accountNumber ?? channel, ct);
                return await BuildPaymentResultAsync(response, channel, instructionId ?? accountNumber, ct);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "FNB {Channel} query failed for instruction {InstructionId}", channel, instructionId ?? accountNumber);
                return new FnbPaymentResult
                {
                    Success = false,
                    InstructionId = instructionId ?? accountNumber,
                    Status = "FAILED",
                    Error = ex.Message,
                    Channel = channel.ToUpperInvariant(),
                    HttpStatus = StatusCodes.Status502BadGateway
                };
            }
        }

        private async Task<HttpResponseMessage> SendJsonAsync(
            HttpMethod method,
            string path,
            object? payload,
            string accessToken,
            string requestId,
            CancellationToken ct)
        {
            using var request = new HttpRequestMessage(method, path);
            request.Headers.Authorization = new System.Net.Http.Headers.AuthenticationHeaderValue("Bearer", accessToken);
            request.Headers.TryAddWithoutValidation("X-Request-ID", requestId);
            request.Headers.TryAddWithoutValidation("X-Idempotency-Key", requestId);
            AddTopologyIdentity(request);

            if (payload is not null)
            {
                var json = JsonSerializer.Serialize(payload);
                request.Content = new StringContent(json, Encoding.UTF8, "application/json");
            }

            return await _httpClient.SendAsync(request, ct);
        }

        private static async Task<FnbPaymentResult> BuildPaymentResultAsync(
            HttpResponseMessage response,
            string channel,
            string? instructionId,
            CancellationToken ct)
        {
            var body = await response.Content.ReadAsStringAsync(ct);
            JsonElement? rawJson = null;
            if (!string.IsNullOrWhiteSpace(body))
            {
                try
                {
                    rawJson = JsonSerializer.Deserialize<JsonElement>(body);
                }
                catch
                {
                    rawJson = null;
                }
            }

            var success = response.IsSuccessStatusCode;
            var status = success ? TryReadString(rawJson, "status", "paymentStatus", "state", "result") ?? "SUBMITTED" : "FAILED";
            var resolvedInstructionId = instructionId
                ?? TryReadString(rawJson, "instructionId", "instruction_id", "paymentId", "payment_id", "id");

            return new FnbPaymentResult
            {
                Success = success,
                InstructionId = resolvedInstructionId,
                Status = status,
                Error = success ? null : $"FNB API error ({response.StatusCode}): {body}",
                Channel = TryReadString(rawJson, "channel") ?? channel.ToUpperInvariant(),
                HttpStatus = (int)response.StatusCode,
                Raw = rawJson is { } value ? value : body
            };
        }

        private static string? TryReadString(JsonElement? element, params string[] names)
        {
            if (element is not JsonElement json || json.ValueKind != JsonValueKind.Object)
            {
                return null;
            }

            foreach (var name in names)
            {
                if (json.TryGetProperty(name, out var prop) && prop.ValueKind == JsonValueKind.String)
                {
                    var value = prop.GetString();
                    if (!string.IsNullOrWhiteSpace(value))
                    {
                        return value;
                    }
                }
            }

            return null;
        }

        private async Task<string> GetAccessTokenAsync(string scope = "internal_transfer")
        {
            FnbApiCredentialResolver.EnsureOAuthConfigured(_configuration);
            FnbApiCredentialResolver.EnsureTransportSecurityConfigured(_configuration);
            var clientId = FnbApiCredentialResolver.ResolveClientId(_configuration)!;
            var clientSecret = FnbApiCredentialResolver.ResolveClientSecret(_configuration)!;

            var tokenRequest = new FormUrlEncodedContent(new[]
            {
                new KeyValuePair<string, string>("grant_type", "client_credentials"),
                new KeyValuePair<string, string>("client_id", clientId),
                new KeyValuePair<string, string>("client_secret", clientSecret),
                new KeyValuePair<string, string>("scope", scope)
            });

            // This client is constructed directly rather than injected, so the transport
            // certificate must be attached here too or the token call fails the handshake.
            var tokenHandler = new HttpClientHandler();
            var tokenCertificate = FnbApiCredentialResolver.ResolveTransportCertificate(_configuration);
            if (tokenCertificate is not null)
            {
                tokenHandler.ClientCertificates.Add(tokenCertificate);
            }

            using var tokenClient = new HttpClient(tokenHandler, disposeHandler: true)
            {
                BaseAddress = new Uri(FnbApiCredentialResolver.ResolveBaseUrl(_configuration))
            };
            using var request = new HttpRequestMessage(HttpMethod.Post, "/auth/oauth2/token")
            {
                Content = tokenRequest
            };
            AddTopologyIdentity(request);
            var response = await tokenClient.SendAsync(request);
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

        private void AddTopologyIdentity(HttpRequestMessage request)
        {
            var apNumber = FnbApiCredentialResolver.ResolveApNumber(_configuration);
            if (string.IsNullOrWhiteSpace(apNumber))
            {
                return;
            }

            request.Headers.TryAddWithoutValidation("X-KoreNet-AP-Number", apNumber);
            request.Headers.TryAddWithoutValidation("X-KoreNet-ASN", apNumber);

            var trustReference = FnbApiCredentialResolver.ResolveTrustedTopologyReference(_configuration);
            if (!string.IsNullOrWhiteSpace(trustReference))
            {
                request.Headers.TryAddWithoutValidation("X-KoreNet-Topology-Trust-Ref", trustReference);
            }
        }

    }

}
