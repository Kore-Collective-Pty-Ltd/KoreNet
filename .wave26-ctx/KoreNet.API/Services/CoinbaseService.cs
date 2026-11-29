using System;
using System.Collections.Generic;
using System.Net.Http;
using System.Net.Http.Headers;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Services
{
    public interface ICoinbaseService
    {
        Task<CoinbaseAccount[]> GetAccountsAsync(CancellationToken ct = default);
        Task<CoinbaseAccount> GetAccountAsync(string accountId, CancellationToken ct = default);
        Task<CoinbaseSpotPrice> GetSpotPriceAsync(string currencyPair, CancellationToken ct = default);
        Task<CoinbaseTransaction> SendMoneyAsync(string accountId, string toAddress, decimal amount, string currency, string description, string idem, CancellationToken ct = default);
        Task<CoinbaseTransaction> GetTransactionAsync(string accountId, string transactionId, CancellationToken ct = default);
        Task<CoinbaseOrder> PlaceAdvancedTradeOrderAsync(string productId, string side, string orderType, decimal baseSize, decimal? limitPrice, string clientOrderId, CancellationToken ct = default);
        Task<CoinbaseOrder> GetOrderAsync(string orderId, CancellationToken ct = default);
        Task<bool> CancelOrderAsync(string orderId, CancellationToken ct = default);
        Task<CoinbaseApiCredentials> CreateApiCredentialsAsync(string nickname, string[] scopes, CancellationToken ct = default);
    }

    /// <summary>
    /// Production Coinbase service — Advanced Trade API + Wallet API.
    /// Authentication: HMAC-SHA256 (API key + secret) signing each request.
    ///   Header format: CB-ACCESS-KEY, CB-ACCESS-SIGN, CB-ACCESS-TIMESTAMP, CB-VERSION.
    /// Advanced Trade API base: https://api.coinbase.com/api/v3/brokerage
    /// Wallet API base: https://api.coinbase.com/v2
    /// Docs: https://docs.cloud.coinbase.com/advanced-trade-api
    ///
    /// Config keys: Coinbase:ApiKey, Coinbase:ApiSecret, Coinbase:BaseUrl,
    ///              Coinbase:WalletBaseUrl, Coinbase:Version
    /// Env vars: COINBASE_API_KEY, COINBASE_API_SECRET, COINBASE_BASE_URL,
    ///           COINBASE_WALLET_BASE_URL, COINBASE_API_VERSION
    /// </summary>
    public sealed class CoinbaseService : ICoinbaseService
    {
        private readonly HttpClient _httpClient;
        private readonly ILogger<CoinbaseService> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly string _apiKey;
        private readonly string _apiSecret;
        private readonly string _tradeBaseUrl;
        private readonly string _walletBaseUrl;
        private readonly string _version;

        public CoinbaseService(HttpClient httpClient, ILogger<CoinbaseService> logger,
            IAuditTrail auditTrail, IConfiguration configuration)
        {
            _httpClient = httpClient;
            _logger = logger;
            _auditTrail = auditTrail;
            _apiKey = configuration["Coinbase:ApiKey"]
                ?? Environment.GetEnvironmentVariable("COINBASE_API_KEY")
                ?? throw new InvalidOperationException(
                    "Coinbase API key not configured. Set Coinbase:ApiKey or COINBASE_API_KEY.");
            _apiSecret = configuration["Coinbase:ApiSecret"]
                ?? Environment.GetEnvironmentVariable("COINBASE_API_SECRET")
                ?? throw new InvalidOperationException(
                    "Coinbase API secret not configured. Set Coinbase:ApiSecret or COINBASE_API_SECRET.");
            _tradeBaseUrl = (configuration["Coinbase:BaseUrl"]
                ?? Environment.GetEnvironmentVariable("COINBASE_BASE_URL")
                ?? "https://api.coinbase.com/api/v3/brokerage").TrimEnd('/');
            _walletBaseUrl = (configuration["Coinbase:WalletBaseUrl"]
                ?? Environment.GetEnvironmentVariable("COINBASE_WALLET_BASE_URL")
                ?? "https://api.coinbase.com/v2").TrimEnd('/');
            _version = configuration["Coinbase:Version"]
                ?? Environment.GetEnvironmentVariable("COINBASE_API_VERSION")
                ?? "2024-01-01";
        }

        // ──────────── Private: authentication ────────────

        private HttpRequestMessage BuildRequest(HttpMethod method, string fullUrl,
            string? jsonBody = null)
        {
            var timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds().ToString();
            var body = jsonBody ?? string.Empty;

            // Extract path from full URL for signature
            var uri = new Uri(fullUrl);
            var path = uri.PathAndQuery;
            var message = $"{timestamp}{method.Method.ToUpperInvariant()}{path}{body}";

            using var hmac = new HMACSHA256(Encoding.UTF8.GetBytes(_apiSecret));
            var signature = Convert.ToHexString(
                hmac.ComputeHash(Encoding.UTF8.GetBytes(message))).ToLowerInvariant();

            var req = new HttpRequestMessage(method, fullUrl);
            req.Headers.Add("CB-ACCESS-KEY", _apiKey);
            req.Headers.Add("CB-ACCESS-SIGN", signature);
            req.Headers.Add("CB-ACCESS-TIMESTAMP", timestamp);
            req.Headers.Add("CB-VERSION", _version);
            req.Headers.Accept.Add(new MediaTypeWithQualityHeaderValue("application/json"));

            if (!string.IsNullOrEmpty(body) && method != HttpMethod.Get)
                req.Content = new StringContent(body, Encoding.UTF8, "application/json");

            return req;
        }

        private async Task<JsonElement> SendAsync(HttpRequestMessage req, string operation,
            CancellationToken ct)
        {
            var resp = await _httpClient.SendAsync(req, ct);
            var body = await resp.Content.ReadAsStringAsync(ct);

            await _auditTrail.LogAsync($"Coinbase.{operation}",
                new { statusCode = (int)resp.StatusCode, url = req.RequestUri?.ToString() });

            if (!resp.IsSuccessStatusCode)
                throw new HttpRequestException(
                    $"Coinbase {operation} failed {(int)resp.StatusCode}: {body}");

            return JsonSerializer.Deserialize<JsonElement>(body);
        }

        // ──────────── Wallet API: Accounts ────────────

        /// <summary>List all Coinbase wallet accounts for the authenticated user.</summary>
        public async Task<CoinbaseAccount[]> GetAccountsAsync(CancellationToken ct = default)
        {
            _logger.LogInformation("Coinbase: fetching accounts");
            using var req = BuildRequest(HttpMethod.Get, $"{_walletBaseUrl}/accounts?limit=100");
            var json = await SendAsync(req, "GetAccounts", ct);

            var list = new List<CoinbaseAccount>();
            if (json.TryGetProperty("data", out var data) && data.ValueKind == JsonValueKind.Array)
            {
                foreach (var item in data.EnumerateArray())
                    list.Add(ParseAccount(item));
            }
            _logger.LogInformation("Coinbase: retrieved {Count} accounts", list.Count);
            return list.ToArray();
        }

        /// <summary>Get a single Coinbase wallet account by ID.</summary>
        public async Task<CoinbaseAccount> GetAccountAsync(string accountId, CancellationToken ct = default)
        {
            _logger.LogInformation("Coinbase: fetching account {AccountId}", accountId);
            using var req = BuildRequest(HttpMethod.Get,
                $"{_walletBaseUrl}/accounts/{Uri.EscapeDataString(accountId)}");
            var json = await SendAsync(req, "GetAccount", ct);
            return ParseAccount(json.TryGetProperty("data", out var d) ? d : json);
        }

        // ──────────── Market Data ────────────

        /// <summary>Get spot price for a currency pair (e.g., BTC-USD).</summary>
        public async Task<CoinbaseSpotPrice> GetSpotPriceAsync(string currencyPair,
            CancellationToken ct = default)
        {
            _logger.LogInformation("Coinbase: fetching spot price for {CurrencyPair}", currencyPair);
            using var req = BuildRequest(HttpMethod.Get,
                $"{_walletBaseUrl}/prices/{Uri.EscapeDataString(currencyPair.ToUpperInvariant())}/spot");
            var json = await SendAsync(req, "GetSpotPrice", ct);
            var data = json.TryGetProperty("data", out var d) ? d : json;

            return new CoinbaseSpotPrice
            {
                CurrencyPair = currencyPair.ToUpperInvariant(),
                Amount = data.TryGetProperty("amount", out var a) && decimal.TryParse(a.GetString(), out var av) ? av : 0m,
                BaseCurrency = data.TryGetProperty("base", out var b) ? b.GetString() ?? string.Empty : string.Empty,
                QuoteCurrency = data.TryGetProperty("currency", out var c) ? c.GetString() ?? string.Empty : string.Empty,
                RetrievedAt = DateTime.UtcNow
            };
        }

        // ──────────── Wallet API: Transactions (Send) ────────────

        /// <summary>
        /// Send crypto from a Coinbase wallet account to an on-chain address or email.
        /// idem: idempotency key (UUID) — re-sending with same key returns the existing tx.
        /// </summary>
        public async Task<CoinbaseTransaction> SendMoneyAsync(string accountId, string toAddress,
            decimal amount, string currency, string description, string idem,
            CancellationToken ct = default)
        {
            _logger.LogInformation(
                "Coinbase: sending {Amount} {Currency} from account {AccountId} to {ToAddress}",
                amount, currency, accountId, toAddress);

            var payload = JsonSerializer.Serialize(new
            {
                type = "send",
                to = toAddress,
                amount = amount.ToString("F8"),
                currency = currency.ToUpperInvariant(),
                description,
                idem,
                skip_notifications = false
            });

            using var req = BuildRequest(HttpMethod.Post,
                $"{_walletBaseUrl}/accounts/{Uri.EscapeDataString(accountId)}/transactions", payload);

            var json = await SendAsync(req, "SendMoney", ct);
            var data = json.TryGetProperty("data", out var d) ? d : json;

            await _auditTrail.LogAsync("Coinbase.SendMoney",
                new { accountId, toAddress, amount, currency, idem,
                      txId = data.TryGetProperty("id", out var id) ? id.GetString() : null });

            return ParseTransaction(data);
        }

        /// <summary>Get a wallet transaction by ID.</summary>
        public async Task<CoinbaseTransaction> GetTransactionAsync(string accountId,
            string transactionId, CancellationToken ct = default)
        {
            _logger.LogInformation("Coinbase: fetching transaction {TransactionId}", transactionId);
            using var req = BuildRequest(HttpMethod.Get,
                $"{_walletBaseUrl}/accounts/{Uri.EscapeDataString(accountId)}/transactions/{Uri.EscapeDataString(transactionId)}");
            var json = await SendAsync(req, "GetTransaction", ct);
            return ParseTransaction(json.TryGetProperty("data", out var d) ? d : json);
        }

        // ──────────── Advanced Trade API: Orders ────────────

        /// <summary>
        /// Place an order via the Coinbase Advanced Trade API (SPOT/LIMIT).
        /// productId: e.g. "BTC-USD". side: "BUY" | "SELL".
        /// orderType: "MARKET_MARKET_IOC" | "LIMIT_LIMIT_GTC".
        /// </summary>
        public async Task<CoinbaseOrder> PlaceAdvancedTradeOrderAsync(string productId, string side,
            string orderType, decimal baseSize, decimal? limitPrice, string clientOrderId,
            CancellationToken ct = default)
        {
            _logger.LogInformation(
                "Coinbase Advanced Trade: placing {Side} order on {ProductId} size={BaseSize}",
                side, productId, baseSize);

            object orderConfig = orderType.StartsWith("LIMIT", StringComparison.OrdinalIgnoreCase)
                ? (object)new
                {
                    limit_limit_gtc = new
                    {
                        base_size = baseSize.ToString("F8"),
                        limit_price = (limitPrice ?? 0m).ToString("F2"),
                        post_only = false
                    }
                }
                : new
                {
                    market_market_ioc = new { base_size = baseSize.ToString("F8") }
                };

            var payload = JsonSerializer.Serialize(new
            {
                client_order_id = clientOrderId,
                product_id = productId.ToUpperInvariant(),
                side = side.ToUpperInvariant(),
                order_configuration = orderConfig
            });

            using var req = BuildRequest(HttpMethod.Post, $"{_tradeBaseUrl}/orders", payload);
            var json = await SendAsync(req, "PlaceOrder", ct);

            await _auditTrail.LogAsync("Coinbase.PlaceAdvancedOrder",
                new { productId, side, orderType, baseSize, limitPrice, clientOrderId });

            return ParseOrder(json.TryGetProperty("success_response", out var sr) ? sr
                           : json.TryGetProperty("order", out var o) ? o : json);
        }

        /// <summary>Get an Advanced Trade order by order ID.</summary>
        public async Task<CoinbaseOrder> GetOrderAsync(string orderId, CancellationToken ct = default)
        {
            _logger.LogInformation("Coinbase Advanced Trade: fetching order {OrderId}", orderId);
            using var req = BuildRequest(HttpMethod.Get,
                $"{_tradeBaseUrl}/orders/historical/{Uri.EscapeDataString(orderId)}");
            var json = await SendAsync(req, "GetOrder", ct);
            return ParseOrder(json.TryGetProperty("order", out var o) ? o : json);
        }

        /// <summary>Cancel an open Advanced Trade order.</summary>
        public async Task<bool> CancelOrderAsync(string orderId, CancellationToken ct = default)
        {
            _logger.LogInformation("Coinbase Advanced Trade: cancelling order {OrderId}", orderId);
            var payload = JsonSerializer.Serialize(new { order_ids = new[] { orderId } });
            using var req = BuildRequest(HttpMethod.Post, $"{_tradeBaseUrl}/orders/batch_cancel", payload);
            var json = await SendAsync(req, "CancelOrder", ct);

            await _auditTrail.LogAsync("Coinbase.CancelOrder", new { orderId });

            // Response: { "results": [ { "order_id": "...", "success": true } ] }
            if (json.TryGetProperty("results", out var results) && results.ValueKind == JsonValueKind.Array)
            {
                foreach (var r in results.EnumerateArray())
                    if (r.TryGetProperty("order_id", out var oid) && oid.GetString() == orderId)
                        return r.TryGetProperty("success", out var s) && s.GetBoolean();
            }
            return false;
        }

        // ──────────── API Credentials Management ────────────

        /// <summary>
        /// Generate new API credentials (key + secret) for a Coinbase account.
        /// These credentials are returned once in plain text; the secret is never stored by KoreNet.
        /// Store them immediately in Azure Key Vault via the credential manifest references.
        /// </summary>
        public async Task<CoinbaseApiCredentials> CreateApiCredentialsAsync(string nickname,
            string[] scopes, CancellationToken ct = default)
        {
            _logger.LogInformation("Coinbase: creating API credentials for nickname={Nickname}", nickname);

            var payload = JsonSerializer.Serialize(new
            {
                nickname,
                scopes // e.g. ["wallet:accounts:read","wallet:transactions:send","advanced_trade"]
            });

            // Coinbase API key management: POST /v2/api-keys
            using var req = BuildRequest(HttpMethod.Post, $"{_walletBaseUrl}/api-keys", payload);
            var json = await SendAsync(req, "CreateApiCredentials", ct);
            var data = json.TryGetProperty("data", out var d) ? d : json;

            var newApiKey = data.TryGetProperty("id", out var kid) ? kid.GetString() ?? string.Empty : string.Empty;
            var newApiSecret = data.TryGetProperty("secret", out var sec) ? sec.GetString() ?? string.Empty : string.Empty;

            await _auditTrail.LogAsync("Coinbase.CreateApiCredentials",
                new
                {
                    nickname,
                    scopes,
                    apiKeyId = newApiKey,
                    note = "Secret returned once only — store immediately in Azure Key Vault"
                });

            _logger.LogInformation(
                "Coinbase API credentials created: apiKeyId={ApiKeyId}. Store secret in Azure Key Vault immediately.",
                newApiKey);

            return new CoinbaseApiCredentials
            {
                ApiKeyId = newApiKey,
                ApiSecret = newApiSecret, // returned once — store in Key Vault
                Nickname = nickname,
                Scopes = scopes,
                KeyVaultNote = "Store ApiSecret in Azure Key Vault: <KV:COINBASE-API-SECRET>. It will not be shown again.",
                CreatedAt = DateTime.UtcNow
            };
        }

        // ──────────── Parsers ────────────

        private static CoinbaseAccount ParseAccount(JsonElement item) => new()
        {
            Id = item.TryGetProperty("id", out var id) ? id.GetString() ?? string.Empty : string.Empty,
            Name = item.TryGetProperty("name", out var n) ? n.GetString() ?? string.Empty : string.Empty,
            Type = item.TryGetProperty("type", out var t) ? t.GetString() ?? string.Empty : string.Empty,
            Currency = item.TryGetProperty("currency", out var cur)
                ? (cur.ValueKind == JsonValueKind.Object
                    ? (cur.TryGetProperty("code", out var cc) ? cc.GetString() ?? string.Empty : string.Empty)
                    : cur.GetString() ?? string.Empty)
                : string.Empty,
            Balance = item.TryGetProperty("balance", out var bal)
                ? (bal.ValueKind == JsonValueKind.Object
                    ? (bal.TryGetProperty("amount", out var ba) ? decimal.TryParse(ba.GetString(), out var bv) ? bv : 0m : 0m)
                    : (bal.TryGetDecimal(out var bv2) ? bv2 : 0m))
                : 0m,
            Primary = item.TryGetProperty("primary", out var p) && p.GetBoolean()
        };

        private static CoinbaseTransaction ParseTransaction(JsonElement item) => new()
        {
            Id = item.TryGetProperty("id", out var id) ? id.GetString() ?? string.Empty : string.Empty,
            Type = item.TryGetProperty("type", out var t) ? t.GetString() ?? string.Empty : string.Empty,
            Status = item.TryGetProperty("status", out var st) ? st.GetString() ?? string.Empty : string.Empty,
            Amount = item.TryGetProperty("amount", out var amt)
                ? (amt.ValueKind == JsonValueKind.Object
                    ? (amt.TryGetProperty("amount", out var a) ? decimal.TryParse(a.GetString(), out var av) ? av : 0m : 0m)
                    : (amt.TryGetDecimal(out var av2) ? av2 : 0m))
                : 0m,
            Currency = item.TryGetProperty("amount", out var amtCur) && amtCur.ValueKind == JsonValueKind.Object
                ? (amtCur.TryGetProperty("currency", out var c) ? c.GetString() ?? string.Empty : string.Empty)
                : string.Empty,
            Network = item.TryGetProperty("network", out var net) && net.ValueKind == JsonValueKind.Object
                ? (net.TryGetProperty("hash", out var h) ? h.GetString() ?? string.Empty : string.Empty)
                : string.Empty,
            CreatedAt = DateTime.UtcNow
        };

        private static CoinbaseOrder ParseOrder(JsonElement item) => new()
        {
            OrderId = item.TryGetProperty("order_id", out var oid) ? oid.GetString() ?? string.Empty : string.Empty,
            ClientOrderId = item.TryGetProperty("client_order_id", out var cid) ? cid.GetString() ?? string.Empty : string.Empty,
            ProductId = item.TryGetProperty("product_id", out var pid) ? pid.GetString() ?? string.Empty : string.Empty,
            Side = item.TryGetProperty("side", out var s) ? s.GetString() ?? string.Empty : string.Empty,
            Status = item.TryGetProperty("status", out var st) ? st.GetString() ?? string.Empty : string.Empty,
            FilledSize = item.TryGetProperty("filled_size", out var fs) ? decimal.TryParse(fs.GetString(), out var fv) ? fv : 0m : 0m,
            AverageFilledPrice = item.TryGetProperty("average_filled_price", out var afp) ? decimal.TryParse(afp.GetString(), out var apv) ? apv : 0m : 0m,
            CreatedAt = DateTime.UtcNow
        };
    }

    // ──────────── Result / model types ────────────

    public sealed class CoinbaseAccount
    {
        public string Id { get; set; } = string.Empty;
        public string Name { get; set; } = string.Empty;
        public string Type { get; set; } = string.Empty;
        public string Currency { get; set; } = string.Empty;
        public decimal Balance { get; set; }
        public bool Primary { get; set; }
    }

    public sealed class CoinbaseSpotPrice
    {
        public string CurrencyPair { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string BaseCurrency { get; set; } = string.Empty;
        public string QuoteCurrency { get; set; } = string.Empty;
        public DateTime RetrievedAt { get; set; }
    }

    public sealed class CoinbaseTransaction
    {
        public string Id { get; set; } = string.Empty;
        public string Type { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string Network { get; set; } = string.Empty;
        public DateTime CreatedAt { get; set; }
    }

    public sealed class CoinbaseOrder
    {
        public string OrderId { get; set; } = string.Empty;
        public string ClientOrderId { get; set; } = string.Empty;
        public string ProductId { get; set; } = string.Empty;
        public string Side { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public decimal FilledSize { get; set; }
        public decimal AverageFilledPrice { get; set; }
        public DateTime CreatedAt { get; set; }
    }

    /// <summary>
    /// Holds newly created Coinbase API credentials.
    /// The ApiSecret is returned only once by the Coinbase API and must be
    /// stored in Azure Key Vault immediately. KoreNet does not persist it.
    /// </summary>
    public sealed class CoinbaseApiCredentials
    {
        public string ApiKeyId { get; set; } = string.Empty;
        /// <summary>Returned once — store in Azure Key Vault immediately.</summary>
        public string ApiSecret { get; set; } = string.Empty;
        public string Nickname { get; set; } = string.Empty;
        public string[] Scopes { get; set; } = Array.Empty<string>();
        public string KeyVaultNote { get; set; } = string.Empty;
        public DateTime CreatedAt { get; set; }
    }
}
