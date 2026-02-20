using System.Net.Http.Headers;
using System.Text;
using System.Text.Json;
using global::Common.Fabric.Audit;

namespace KoreNet.API.Services
{
    public interface IRazorpayService
    {
        Task<RazorpayAuthResult> ValidateCredentialsAsync();
        Task<RazorpayOrderResult> CreateOrderAsync(RazorpayOrderRequest request);
        Task<RazorpayPaymentResult> FetchPaymentAsync(string paymentId);
        Task<RazorpayPaymentResult> CapturePaymentAsync(string paymentId, decimal amount, string currency);
        Task<RazorpayRefundResult> CreateRefundAsync(string paymentId, decimal? amount = null);
        Task<RazorpaySettlementResult> FetchSettlementsAsync(int count = 10, int skip = 0);
        Task<RazorpayPayoutResult> CreatePayoutAsync(RazorpayPayoutRequest request);
    }

    public class RazorpayService : IRazorpayService
    {
        private readonly HttpClient _httpClient;
        private readonly IConfiguration _configuration;
        private readonly IAuditTrail _auditTrail;
        private readonly ILogger<RazorpayService> _logger;
        private readonly string _keyId;
        private readonly string _keySecret;
        private readonly string _baseUrl;
        private readonly string _environment;
        private readonly bool _enabled;

        public RazorpayService(
            HttpClient httpClient,
            IConfiguration configuration,
            IAuditTrail auditTrail,
            ILogger<RazorpayService> logger)
        {
            _httpClient = httpClient;
            _configuration = configuration;
            _auditTrail = auditTrail;
            _logger = logger;

            _keyId = _configuration["Razorpay:KeyId"] ?? throw new InvalidOperationException("Razorpay Key ID not configured");
            _keySecret = _configuration["Razorpay:KeySecret"] ?? throw new InvalidOperationException("Razorpay Key Secret not configured");
            _baseUrl = _configuration["Razorpay:BaseUrl"] ?? "https://api.razorpay.com";
            _environment = _configuration["Razorpay:Environment"] ?? "live";
            _enabled = _configuration.GetValue<bool>("Razorpay:Enabled", false);

            var credentials = Convert.ToBase64String(Encoding.UTF8.GetBytes($"{_keyId}:{_keySecret}"));
            _httpClient.DefaultRequestHeaders.Authorization = new AuthenticationHeaderValue("Basic", credentials);
            _httpClient.DefaultRequestHeaders.Add("User-Agent", "korenet/1.0");
        }

        private void EnsureEnabled()
        {
            if (!_enabled)
            {
                throw new InvalidOperationException("Razorpay integration is not enabled. Set Razorpay:Enabled to true in configuration.");
            }
        }

        public async Task<RazorpayAuthResult> ValidateCredentialsAsync()
        {
            try
            {
                _logger.LogInformation("Validating Razorpay credentials for environment: {Environment}", _environment);

                var response = await _httpClient.GetAsync($"{_baseUrl}/v1/payments?count=1");
                var responseContent = await response.Content.ReadAsStringAsync();

                if (response.IsSuccessStatusCode)
                {
                    var isLive = _keyId.StartsWith("rzp_live_");
                    var isSandbox = _keyId.StartsWith("rzp_test_");

                    await _auditTrail.LogAsync("RazorpayCredentialValidation", new
                    {
                        keyIdPrefix = _keyId[..Math.Min(12, _keyId.Length)] + "...",
                        environment = _environment,
                        isLive,
                        isSandbox,
                        timestamp = DateTime.UtcNow
                    });

                    _logger.LogInformation("Razorpay credentials validated successfully (mode: {Mode})", isLive ? "LIVE" : "TEST");

                    return new RazorpayAuthResult
                    {
                        Success = true,
                        IsLive = isLive,
                        Environment = isLive ? "live" : "test"
                    };
                }

                _logger.LogError("Razorpay credential validation failed: {StatusCode} - {Content}", response.StatusCode, responseContent);
                return new RazorpayAuthResult { Success = false, Error = $"Credential validation failed: {response.StatusCode}" };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error validating Razorpay credentials");
                return new RazorpayAuthResult { Success = false, Error = ex.Message };
            }
        }

        public async Task<RazorpayOrderResult> CreateOrderAsync(RazorpayOrderRequest request)
        {
            try
            {
                EnsureEnabled();

                _logger.LogInformation("Creating Razorpay order: {Amount} {Currency}", request.Amount, request.Currency);

                                var amountInSubunits = (long)Math.Round(request.Amount * 100);

                                var orderPayload= new Dictionary<string, object>
                {
                    { "amount", amountInSubunits },
                    { "currency", request.Currency },
                    { "receipt", request.Receipt ?? $"KORENET-{DateTime.UtcNow:yyyyMMddHHmmss}" }
                };

                if (request.Notes != null)
                {
                    orderPayload["notes"] = request.Notes;
                }

                if (request.PartialPayment)
                {
                    orderPayload["partial_payment"] = true;
                }

                var content = new StringContent(JsonSerializer.Serialize(orderPayload), Encoding.UTF8, "application/json");
                var response = await _httpClient.PostAsync($"{_baseUrl}/v1/orders", content);
                var responseContent = await response.Content.ReadAsStringAsync();

                if (!response.IsSuccessStatusCode)
                {
                    _logger.LogError("Razorpay create order failed: {StatusCode} - {Content}", response.StatusCode, responseContent);
                    return new RazorpayOrderResult { Success = false, Error = $"Create order failed: {response.StatusCode} - {responseContent}" };
                }

                var orderResponse = JsonSerializer.Deserialize<JsonElement>(responseContent);
                var orderId = orderResponse.GetProperty("id").GetString() ?? "";

                await _auditTrail.LogAsync("RazorpayOrderCreated", new
                {
                    orderId,
                    amount = request.Amount,
                    currency = request.Currency,
                    receipt = request.Receipt,
                    timestamp = DateTime.UtcNow
                });

                _logger.LogInformation("Razorpay order created: {OrderId}", orderId);

                return new RazorpayOrderResult
                {
                    Success = true,
                    OrderId = orderId,
                    Amount = request.Amount,
                    AmountDue = orderResponse.TryGetProperty("amount_due", out var due) ? due.GetInt64() / 100m : request.Amount,
                    AmountPaid = orderResponse.TryGetProperty("amount_paid", out var paid) ? paid.GetInt64() / 100m : 0,
                    Currency = request.Currency,
                    Status = orderResponse.TryGetProperty("status", out var status) ? status.GetString() ?? "" : "",
                    Receipt = request.Receipt ?? ""
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error creating Razorpay order");
                return new RazorpayOrderResult { Success = false, Error = ex.Message };
            }
        }

        public async Task<RazorpayPaymentResult> FetchPaymentAsync(string paymentId)
        {
            try
            {
                EnsureEnabled();

                _logger.LogInformation("Fetching Razorpay payment: {PaymentId}", paymentId);

                var response = await _httpClient.GetAsync($"{_baseUrl}/v1/payments/{paymentId}");
                var responseContent = await response.Content.ReadAsStringAsync();

                if (!response.IsSuccessStatusCode)
                {
                    _logger.LogError("Razorpay fetch payment failed: {StatusCode} - {Content}", response.StatusCode, responseContent);
                    return new RazorpayPaymentResult { Success = false, Error = $"Fetch payment failed: {response.StatusCode}" };
                }

                var paymentResponse = JsonSerializer.Deserialize<JsonElement>(responseContent);

                return new RazorpayPaymentResult
                {
                    Success = true,
                    PaymentId = paymentResponse.GetProperty("id").GetString() ?? "",
                    Amount = paymentResponse.TryGetProperty("amount", out var amt) ? amt.GetInt64() / 100m : 0,
                    Currency = paymentResponse.TryGetProperty("currency", out var cur) ? cur.GetString() ?? "" : "",
                    Status = paymentResponse.TryGetProperty("status", out var status) ? status.GetString() ?? "" : "",
                    OrderId = paymentResponse.TryGetProperty("order_id", out var oid) ? oid.GetString() ?? "" : "",
                    Method = paymentResponse.TryGetProperty("method", out var method) ? method.GetString() ?? "" : "",
                    Description = paymentResponse.TryGetProperty("description", out var desc) ? desc.GetString() ?? "" : ""
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error fetching Razorpay payment {PaymentId}", paymentId);
                return new RazorpayPaymentResult { Success = false, Error = ex.Message };
            }
        }

        public async Task<RazorpayPaymentResult> CapturePaymentAsync(string paymentId, decimal amount, string currency)
        {
            try
            {
                EnsureEnabled();

                _logger.LogInformation("Capturing Razorpay payment: {PaymentId} for {Amount} {Currency}", paymentId, amount, currency);

                                var amountInSubunits = (long)Math.Round(amount * 100);
                                var capturePayload= new Dictionary<string, object>
                {
                    { "amount", amountInSubunits },
                    { "currency", currency }
                };

                var content = new StringContent(JsonSerializer.Serialize(capturePayload), Encoding.UTF8, "application/json");
                var response = await _httpClient.PostAsync($"{_baseUrl}/v1/payments/{paymentId}/capture", content);
                var responseContent = await response.Content.ReadAsStringAsync();

                if (!response.IsSuccessStatusCode)
                {
                    _logger.LogError("Razorpay capture payment failed: {StatusCode} - {Content}", response.StatusCode, responseContent);
                    return new RazorpayPaymentResult { Success = false, Error = $"Capture failed: {response.StatusCode} - {responseContent}" };
                }

                var paymentResponse = JsonSerializer.Deserialize<JsonElement>(responseContent);

                await _auditTrail.LogAsync("RazorpayPaymentCaptured", new
                {
                    paymentId,
                    amount,
                    currency,
                    timestamp = DateTime.UtcNow
                });

                _logger.LogInformation("Razorpay payment captured: {PaymentId}", paymentId);

                return new RazorpayPaymentResult
                {
                    Success = true,
                    PaymentId = paymentResponse.GetProperty("id").GetString() ?? "",
                    Amount = paymentResponse.TryGetProperty("amount", out var amt) ? amt.GetInt64() / 100m : 0,
                    Currency = paymentResponse.TryGetProperty("currency", out var cur) ? cur.GetString() ?? "" : "",
                    Status = paymentResponse.TryGetProperty("status", out var status) ? status.GetString() ?? "" : ""
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error capturing Razorpay payment {PaymentId}", paymentId);
                return new RazorpayPaymentResult { Success = false, Error = ex.Message };
            }
        }

        public async Task<RazorpayRefundResult> CreateRefundAsync(string paymentId, decimal? amount = null)
        {
            try
            {
                EnsureEnabled();

                _logger.LogInformation("Creating Razorpay refund for payment: {PaymentId}", paymentId);

                var refundPayload = new Dictionary<string, object>();
                if (amount.HasValue)
                {
                    refundPayload["amount"] = (long)Math.Round(amount.Value * 100);
                }

                var content = new StringContent(JsonSerializer.Serialize(refundPayload), Encoding.UTF8, "application/json");
                var response = await _httpClient.PostAsync($"{_baseUrl}/v1/payments/{paymentId}/refund", content);
                var responseContent = await response.Content.ReadAsStringAsync();

                if (!response.IsSuccessStatusCode)
                {
                    _logger.LogError("Razorpay refund failed: {StatusCode} - {Content}", response.StatusCode, responseContent);
                    return new RazorpayRefundResult { Success = false, Error = $"Refund failed: {response.StatusCode} - {responseContent}" };
                }

                var refundResponse = JsonSerializer.Deserialize<JsonElement>(responseContent);
                var refundId = refundResponse.GetProperty("id").GetString() ?? "";

                await _auditTrail.LogAsync("RazorpayRefundCreated", new
                {
                    refundId,
                    paymentId,
                    amount = amount?.ToString("F2") ?? "full",
                    timestamp = DateTime.UtcNow
                });

                _logger.LogInformation("Razorpay refund created: {RefundId}", refundId);

                return new RazorpayRefundResult
                {
                    Success = true,
                    RefundId = refundId,
                    PaymentId = paymentId,
                    Amount = refundResponse.TryGetProperty("amount", out var amt) ? amt.GetInt64() / 100m : 0,
                    Status = refundResponse.TryGetProperty("status", out var status) ? status.GetString() ?? "" : ""
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error creating Razorpay refund for {PaymentId}", paymentId);
                return new RazorpayRefundResult { Success = false, Error = ex.Message };
            }
        }

        public async Task<RazorpaySettlementResult> FetchSettlementsAsync(int count = 10, int skip = 0)
        {
            try
            {
                EnsureEnabled();

                _logger.LogInformation("Fetching Razorpay settlements (count={Count}, skip={Skip})", count, skip);

                var response = await _httpClient.GetAsync($"{_baseUrl}/v1/settlements?count={count}&skip={skip}");
                var responseContent = await response.Content.ReadAsStringAsync();

                if (!response.IsSuccessStatusCode)
                {
                    _logger.LogError("Razorpay fetch settlements failed: {StatusCode} - {Content}", response.StatusCode, responseContent);
                    return new RazorpaySettlementResult { Success = false, Error = $"Fetch settlements failed: {response.StatusCode}" };
                }

                var settlementsResponse = JsonSerializer.Deserialize<JsonElement>(responseContent);
                var settlements = new List<RazorpaySettlement>();

                if (settlementsResponse.TryGetProperty("items", out var items))
                {
                    foreach (var item in items.EnumerateArray())
                    {
                        settlements.Add(new RazorpaySettlement
                        {
                            Id = item.TryGetProperty("id", out var id) ? id.GetString() ?? "" : "",
                            Amount = item.TryGetProperty("amount", out var amt) ? amt.GetInt64() / 100m : 0,
                            Status = item.TryGetProperty("status", out var st) ? st.GetString() ?? "" : "",
                            Fees = item.TryGetProperty("fees", out var fees) ? fees.GetInt64() / 100m : 0,
                            Tax = item.TryGetProperty("tax", out var tax) ? tax.GetInt64() / 100m : 0,
                            Utr = item.TryGetProperty("utr", out var utr) ? utr.GetString() ?? "" : ""
                        });
                    }
                }

                return new RazorpaySettlementResult
                {
                    Success = true,
                    Settlements = settlements,
                    TotalCount = settlementsResponse.TryGetProperty("count", out var cnt) ? cnt.GetInt32() : settlements.Count
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error fetching Razorpay settlements");
                return new RazorpaySettlementResult { Success = false, Error = ex.Message };
            }
        }

        public async Task<RazorpayPayoutResult> CreatePayoutAsync(RazorpayPayoutRequest request)
        {
            try
            {
                EnsureEnabled();

                _logger.LogInformation("Creating Razorpay payout: {Amount} {Currency} to {FundAccountId}",
                    request.Amount, request.Currency, request.FundAccountId);

                                var amountInSubunits = (long)Math.Round(request.Amount * 100);
                                var payoutPayload= new Dictionary<string, object>
                {
                    { "account_number", request.AccountNumber },
                    { "fund_account_id", request.FundAccountId },
                    { "amount", amountInSubunits },
                    { "currency", request.Currency },
                    { "mode", request.Mode ?? "NEFT" },
                    { "purpose", request.Purpose ?? "payout" }
                };

                                if (request.QueueIfLowBalance.HasValue)
                                {
                                    payoutPayload["queue_if_low_balance"] = request.QueueIfLowBalance.Value;
                                }

                if (!string.IsNullOrEmpty(request.ReferenceId))
                {
                    payoutPayload["reference_id"] = request.ReferenceId;
                }

                if (!string.IsNullOrEmpty(request.Narration))
                {
                    payoutPayload["narration"] = request.Narration;
                }

                var content = new StringContent(JsonSerializer.Serialize(payoutPayload), Encoding.UTF8, "application/json");
                var response = await _httpClient.PostAsync($"{_baseUrl}/v1/payouts", content);
                var responseContent = await response.Content.ReadAsStringAsync();

                if (!response.IsSuccessStatusCode)
                {
                    _logger.LogError("Razorpay payout failed: {StatusCode} - {Content}", response.StatusCode, responseContent);
                    return new RazorpayPayoutResult { Success = false, Error = $"Payout failed: {response.StatusCode} - {responseContent}" };
                }

                var payoutResponse = JsonSerializer.Deserialize<JsonElement>(responseContent);
                var payoutId = payoutResponse.GetProperty("id").GetString() ?? "";

                await _auditTrail.LogAsync("RazorpayPayoutCreated", new
                {
                    payoutId,
                    amount = request.Amount,
                    currency = request.Currency,
                    fundAccountId = request.FundAccountId,
                    mode = request.Mode,
                    timestamp = DateTime.UtcNow
                });

                _logger.LogInformation("Razorpay payout created: {PayoutId}", payoutId);

                return new RazorpayPayoutResult
                {
                    Success = true,
                    PayoutId = payoutId,
                    Amount = request.Amount,
                    Currency = request.Currency,
                    Status = payoutResponse.TryGetProperty("status", out var status) ? status.GetString() ?? "" : "",
                    Mode = request.Mode ?? "NEFT",
                    Utr = payoutResponse.TryGetProperty("utr", out var utr) ? utr.GetString() ?? "" : ""
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error creating Razorpay payout");
                return new RazorpayPayoutResult { Success = false, Error = ex.Message };
            }
        }
    }

    public class RazorpayAuthResult
    {
        public bool Success { get; set; }
        public bool IsLive { get; set; }
        public string Environment { get; set; } = string.Empty;
        public string Error { get; set; } = string.Empty;
    }

    public class RazorpayOrderRequest
    {
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "INR";
        public string? Receipt { get; set; }
        public Dictionary<string, string>? Notes { get; set; }
        public bool PartialPayment { get; set; }
    }

    public class RazorpayOrderResult
    {
        public bool Success { get; set; }
        public string OrderId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public decimal AmountDue { get; set; }
        public decimal AmountPaid { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string Receipt { get; set; } = string.Empty;
        public string Error { get; set; } = string.Empty;
    }

    public class RazorpayPaymentResult
    {
        public bool Success { get; set; }
        public string PaymentId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string OrderId { get; set; } = string.Empty;
        public string Method { get; set; } = string.Empty;
        public string Description { get; set; } = string.Empty;
        public string Error { get; set; } = string.Empty;
    }

    public class RazorpayRefundResult
    {
        public bool Success { get; set; }
        public string RefundId { get; set; } = string.Empty;
        public string PaymentId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Status { get; set; } = string.Empty;
        public string Error { get; set; } = string.Empty;
    }

    public class RazorpaySettlement
    {
        public string Id { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Status { get; set; } = string.Empty;
        public decimal Fees { get; set; }
        public decimal Tax { get; set; }
        public string Utr { get; set; } = string.Empty;
    }

    public class RazorpaySettlementResult
    {
        public bool Success { get; set; }
        public List<RazorpaySettlement> Settlements { get; set; } = new();
        public int TotalCount { get; set; }
        public string Error { get; set; } = string.Empty;
    }

    public class RazorpayPayoutRequest
    {
        public string AccountNumber { get; set; } = string.Empty;
        public string FundAccountId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "INR";
        public string? Mode { get; set; }
        public string? Purpose { get; set; }
        public bool? QueueIfLowBalance { get; set; }
        public string? ReferenceId { get; set; }
        public string? Narration { get; set; }
    }

    public class RazorpayPayoutResult
    {
        public bool Success { get; set; }
        public string PayoutId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string Mode { get; set; } = string.Empty;
        public string Utr { get; set; } = string.Empty;
        public string Error { get; set; } = string.Empty;
    }
}
