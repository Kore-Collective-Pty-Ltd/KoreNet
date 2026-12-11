using System;
using System.Collections.Generic;
using System.Linq;
using System.Net.Http;
using System.Net.Http.Headers;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Azure.Identity;
using Azure.Security.KeyVault.Secrets;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace Common.Fabric.Payments.Adapters.AkoPay
{
    /// <summary>
    /// HTTP implementation of <see cref="IAkoPayPaymentsPort"/>.
    ///
    /// Credentials are never inlined: the API key is resolved from
    /// configuration ("AkoPay:ApiKey" for local/dev) or Azure Key Vault
    /// (secret AKOPAY-API-KEY), and the webhook HMAC secret from
    /// AKOPAY-WEBHOOK-SECRET. The base URL defaults to the provider endpoint
    /// and can be overridden via "AkoPay:BaseUrl".
    /// </summary>
    public sealed class AkoPayPaymentsPort : IAkoPayPaymentsPort
    {
        private const string VaultUri = "https://koreconfigsa.vault.azure.net/";
        private const string ApiKeySecretName = "AKOPAY-API-KEY";
        private const string WebhookSecretName = "AKOPAY-WEBHOOK-SECRET";
        private const string DefaultBaseUrl = "https://api.akopay.io/v1";
        private const string HttpClientName = "AkoPay";

        private readonly IHttpClientFactory _httpClientFactory;
        private readonly IConfiguration _configuration;
        private readonly SecretClient _secretClient;
        private readonly ILogger<AkoPayPaymentsPort> _logger;
        private string? _cachedApiKey;
        private string? _cachedWebhookSecret;

        public AkoPayPaymentsPort(
            IHttpClientFactory httpClientFactory,
            IConfiguration configuration,
            ILogger<AkoPayPaymentsPort> logger)
        {
            _httpClientFactory = httpClientFactory;
            _configuration = configuration;
            _logger = logger;
            _secretClient = new SecretClient(new Uri(VaultUri), global::Common.Fabric.Security.AzureCredentialFactory.Create());
        }

        private string BaseUrl =>
            (_configuration["AkoPay:BaseUrl"] ?? DefaultBaseUrl).TrimEnd('/');

        private async Task<string> GetApiKeyAsync(CancellationToken ct)
        {
            if (_cachedApiKey is not null) return _cachedApiKey;

            var configured = _configuration["AkoPay:ApiKey"];
            if (!string.IsNullOrWhiteSpace(configured))
            {
                _cachedApiKey = configured;
                return _cachedApiKey;
            }

            _logger.LogInformation("[AKOPAY] Fetching API key from Key Vault {VaultUri}/{SecretName}", VaultUri, ApiKeySecretName);
            var secret = await _secretClient.GetSecretAsync(ApiKeySecretName, cancellationToken: ct);
            _cachedApiKey = secret.Value.Value
                ?? throw new InvalidOperationException($"Key Vault secret '{ApiKeySecretName}' is null or empty.");
            return _cachedApiKey;
        }

        private async Task<string?> GetWebhookSecretAsync(CancellationToken ct)
        {
            if (_cachedWebhookSecret is not null) return _cachedWebhookSecret;

            var configured = _configuration["AkoPay:WebhookSecret"];
            if (!string.IsNullOrWhiteSpace(configured))
            {
                _cachedWebhookSecret = configured;
                return _cachedWebhookSecret;
            }

            try
            {
                var secret = await _secretClient.GetSecretAsync(WebhookSecretName, cancellationToken: ct);
                _cachedWebhookSecret = secret.Value.Value;
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "[AKOPAY] Webhook secret unavailable - inbound verification will fail closed");
                _cachedWebhookSecret = "";
            }
            return string.IsNullOrEmpty(_cachedWebhookSecret) ? null : _cachedWebhookSecret;
        }

        private async Task<HttpClient> CreateClientAsync(CancellationToken ct)
        {
            var client = _httpClientFactory.CreateClient(HttpClientName);
            var apiKey = await GetApiKeyAsync(ct);
            var authStyle = (_configuration["AkoPay:AuthStyle"] ?? "bearer").Trim().ToLowerInvariant();
            if (authStyle == "x-api-key")
            {
                client.DefaultRequestHeaders.Remove("X-API-Key");
                client.DefaultRequestHeaders.Add("X-API-Key", apiKey);
            }
            else
            {
                client.DefaultRequestHeaders.Authorization = new AuthenticationHeaderValue("Bearer", apiKey);
            }
            client.DefaultRequestHeaders.Accept.Add(new MediaTypeWithQualityHeaderValue("application/json"));
            client.DefaultRequestHeaders.UserAgent.ParseAdd("KoreNet-AkoPay-Adapter/1.0");
            return client;
        }

        private async Task<PaymentResult> SendAsync(
            HttpMethod method, string path, object? payload, CancellationToken ct)
        {
            try
            {
                var client = await CreateClientAsync(ct);
                using var request = new HttpRequestMessage(method, $"{BaseUrl}/{path.TrimStart('/')}");
                if (payload is not null)
                {
                    request.Content = new StringContent(
                        JsonSerializer.Serialize(payload), Encoding.UTF8, "application/json");
                }

                using var response = await client.SendAsync(request, ct);
                var body = await response.Content.ReadAsStringAsync(ct);
                return new PaymentResult(
                    response.IsSuccessStatusCode,
                    string.Empty,
                    $"AkoPay {(int)response.StatusCode}",
                    "AkoPay",
                    null);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[AKOPAY] Request failed: {Method} {Path}", method, path);
                return new PaymentResult(false, string.Empty, $"AkoPay request failed: {ex.Message}", "AkoPay");
            }
        }

        private static string? ExtractId(JsonElement root)
        {
            if (root.ValueKind != JsonValueKind.Object) return null;
            if (root.TryGetProperty("data", out var data) && data.ValueKind == JsonValueKind.Object)
            {
                foreach (var key in new[] { "id", "payment_id", "payout_id", "transfer_id" })
                {
                    if (data.TryGetProperty(key, out var v) && v.ValueKind == JsonValueKind.String)
                        return v.GetString();
                }
            }
            foreach (var key in new[] { "id", "payment_id", "payout_id", "transfer_id" })
            {
                if (root.TryGetProperty(key, out var v) && v.ValueKind == JsonValueKind.String)
                    return v.GetString();
            }
            return null;
        }

        private static string ExtractStatus(JsonElement root)
        {
            if (root.ValueKind != JsonValueKind.Object) return "unknown";
            if (root.TryGetProperty("data", out var data) && data.ValueKind == JsonValueKind.Object
                && data.TryGetProperty("status", out var s) && s.ValueKind == JsonValueKind.String)
                return s.GetString() ?? "unknown";
            if (root.TryGetProperty("status", out var s2) && s2.ValueKind == JsonValueKind.String)
                return s2.GetString() ?? "unknown";
            return "unknown";
        }

        public async Task<PaymentResult> ExecutePayoutAsync(AkoPayPayoutRequest request, CancellationToken ct = default)
        {
            if (request.Amount <= 0)
                return new PaymentResult(false, string.Empty, "Amount must be > 0", "AkoPay");
            if (string.IsNullOrWhiteSpace(request.Reference))
                return new PaymentResult(false, string.Empty, "Reference is required", "AkoPay");
            if (request.Destination is null || string.IsNullOrWhiteSpace(request.Destination.Account))
                return new PaymentResult(false, string.Empty, "Destination account is required", "AkoPay");

            var payload = new
            {
                reference = request.Reference,
                amount = request.Amount,
                currency = request.Currency,
                destination = new
                {
                    type = request.Destination.Type,
                    account = request.Destination.Account,
                    bank_code = request.Destination.BankCode,
                    branch = request.Destination.Branch,
                    name = request.Destination.AccountName,
                    currency = request.Destination.Currency,
                },
                description = request.Description,
                idempotency_key = request.IdempotencyKey,
                uetr = request.Uetr,
                kore_id = request.KoreId,
                metadata = request.Metadata,
            };

            return await PostPayoutAsync(payload, ct);
        }

        private async Task<PaymentResult> PostPayoutAsync(object payload, CancellationToken ct)
        {
            try
            {
                var client = await CreateClientAsync(ct);
                using var request = new HttpRequestMessage(HttpMethod.Post, $"{BaseUrl}/payouts")
                {
                    Content = new StringContent(JsonSerializer.Serialize(payload), Encoding.UTF8, "application/json"),
                };
                using var response = await client.SendAsync(request, ct);
                var body = await response.Content.ReadAsStringAsync(ct);

                string? paymentId = null;
                string status = "submitted";
                string? confirmation = null;
                try
                {
                    using var doc = JsonDocument.Parse(body);
                    paymentId = ExtractId(doc.RootElement);
                    status = ExtractStatus(doc.RootElement);
                    if (doc.RootElement.TryGetProperty("confirmation_number", out var c)
                        && c.ValueKind == JsonValueKind.String)
                        confirmation = c.GetString();
                }
                catch (JsonException)
                {
                    // Non-JSON body: still report transport success honestly.
                }

                _logger.LogInformation("[AKOPAY] Payout response: {Status} id={PaymentId}", (int)response.StatusCode, paymentId);
                return new PaymentResult(
                    response.IsSuccessStatusCode,
                    paymentId ?? string.Empty,
                    response.IsSuccessStatusCode
                        ? $"AkoPay payout {status}"
                        : $"AkoPay payout rejected ({(int)response.StatusCode})",
                    "AkoPay",
                    confirmation ?? paymentId);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[AKOPAY] Payout submission failed");
                return new PaymentResult(false, string.Empty, $"AkoPay payout failed: {ex.Message}", "AkoPay");
            }
        }

        public async Task<PaymentResult> GetPayoutStatusAsync(string paymentId, CancellationToken ct = default)
        {
            if (string.IsNullOrWhiteSpace(paymentId))
                return new PaymentResult(false, string.Empty, "Payment id is required", "AkoPay");
            return await SendAsync(HttpMethod.Get, $"payouts/{Uri.EscapeDataString(paymentId)}", null, ct);
        }

        public async Task<PaymentResult> CaptureReceiptAsync(string paymentId, CancellationToken ct = default)
        {
            if (string.IsNullOrWhiteSpace(paymentId))
                return new PaymentResult(false, string.Empty, "Payment id is required", "AkoPay");
            return await SendAsync(HttpMethod.Get, $"payouts/{Uri.EscapeDataString(paymentId)}/receipt", null, ct);
        }

        public async Task<PaymentResult> ValidateBeneficiaryAsync(
            string account, string? bankCode, string? branch, CancellationToken ct = default)
        {
            if (string.IsNullOrWhiteSpace(account))
                return new PaymentResult(false, string.Empty, "Account is required", "AkoPay");
            var payload = new { account, bank_code = bankCode, branch };
            return await SendAsync(HttpMethod.Post, "beneficiaries/validate", payload, ct);
        }

        public async Task<PaymentResult> GetBalanceAsync(string? currency = null, CancellationToken ct = default)
        {
            var path = string.IsNullOrWhiteSpace(currency)
                ? "balance"
                : $"balance?currency={Uri.EscapeDataString(currency)}";
            return await SendAsync(HttpMethod.Get, path, null, ct);
        }

        public bool VerifyWebhookSignature(string rawBody, string signature)
        {
            // Synchronous verification path for webhook ingress: uses the
            // configured secret or the cached Key Vault value. When neither is
            // available this fails closed (returns false).
            string? secret = _configuration["AkoPay:WebhookSecret"];
            if (string.IsNullOrEmpty(secret))
                secret = _cachedWebhookSecret;

            if (string.IsNullOrEmpty(secret) || string.IsNullOrEmpty(signature) || rawBody is null)
                return false;

            using var hmac = new HMACSHA256(Encoding.UTF8.GetBytes(secret));
            var hash = hmac.ComputeHash(Encoding.UTF8.GetBytes(rawBody));
            var expected = Convert.ToHexString(hash).ToLowerInvariant();

            var provided = signature.StartsWith("sha256=", StringComparison.OrdinalIgnoreCase)
                ? signature[7..]
                : signature;
            return CryptographicOperations.FixedTimeEquals(
                Encoding.UTF8.GetBytes(expected),
                Encoding.UTF8.GetBytes(provided.Trim().ToLowerInvariant()));
        }

        public AkoPayWebhookEvent NormalizeWebhookEvent(string rawBody)
        {
            try
            {
                using var doc = JsonDocument.Parse(rawBody);
                var root = doc.RootElement;
                var data = root.TryGetProperty("data", out var d) && d.ValueKind == JsonValueKind.Object
                    ? d
                    : root;

                var evt = root.TryGetProperty("event", out var e) && e.ValueKind == JsonValueKind.String
                    ? e.GetString()
                    : root.TryGetProperty("type", out var t) && t.ValueKind == JsonValueKind.String
                        ? t.GetString()
                        : data.TryGetProperty("status", out var st) && st.ValueKind == JsonValueKind.String
                            ? st.GetString()
                            : "unknown";

                var metadata = new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase);
                if (data.TryGetProperty("metadata", out var m) && m.ValueKind == JsonValueKind.Object)
                {
                    foreach (var prop in m.EnumerateObject())
                    {
                        if (prop.Value.ValueKind == JsonValueKind.String)
                            metadata[prop.Name] = prop.Value.GetString() ?? string.Empty;
                    }
                }

                decimal? amount = null;
                if (data.TryGetProperty("amount", out var a))
                {
                    if (a.ValueKind == JsonValueKind.Number && a.TryGetDecimal(out var dec)) amount = dec;
                    else if (a.ValueKind == JsonValueKind.String && decimal.TryParse(a.GetString(), out var parsed)) amount = parsed;
                }

                return new AkoPayWebhookEvent(
                    EventType: evt ?? "unknown",
                    PaymentId: ExtractId(root) ?? (data.TryGetProperty("reference", out var r) && r.ValueKind == JsonValueKind.String ? r.GetString() : null),
                    Status: ExtractStatus(root),
                    Reference: data.TryGetProperty("reference", out var rf) && rf.ValueKind == JsonValueKind.String ? rf.GetString() : null,
                    Amount: amount,
                    Currency: data.TryGetProperty("currency", out var c) && c.ValueKind == JsonValueKind.String ? c.GetString() : null,
                    Metadata: metadata.Count > 0 ? metadata : null,
                    RawBody: rawBody);
            }
            catch (JsonException)
            {
                return new AkoPayWebhookEvent("unparseable", null, null, null, null, null, null, rawBody);
            }
        }
    }
}
