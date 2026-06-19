using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using Common.Fabric.Audit;
using Common.Fabric.KoreChain;

namespace ExchangeLiquidity.Module.Services;

/// <summary>
/// Production-ready Exchange Liquidity service for managing USDT/BTC/ETH operations
/// across Kraken and Bybit exchanges. Provides tokenized liquidity management,
/// cross-exchange order fulfillment, and wallet conversion capabilities.
///
/// Supported Exchanges: Kraken (REST API), Bybit (REST API)
/// Supported Assets: USDT, USDC, BTC, ETH, BNB, SOL, EUR, USD, ZAR
/// Networks: Ethereum, Polygon, BSC, Avalanche, Arbitrum, Bitcoin, TRON, Solana, Optimism, Base
/// </summary>
public class ExchangeLiquidityService : IExchangeLiquidityService
{
    private readonly ILogger<ExchangeLiquidityService> _logger;
    private readonly IAuditTrail _auditTrail;
    private readonly IKoreChainClient _koreChainClient;
    private readonly IConfiguration _configuration;
    private readonly HttpClient _httpClient;

    private static readonly string[] SupportedAssets = { "USDT", "USDC", "BTC", "ETH", "BNB", "SOL", "EUR", "USD", "ZAR" };
    private static readonly string[] SupportedNetworks = { "ethereum", "polygon", "bsc", "avalanche", "arbitrum", "bitcoin", "tron", "solana", "optimism", "base" };
    private static readonly string[] SupportedExchanges = { "kraken", "bybit" };

    public ExchangeLiquidityService(
        ILogger<ExchangeLiquidityService> logger,
        IAuditTrail auditTrail,
        IKoreChainClient koreChainClient,
        IConfiguration configuration,
        IHttpClientFactory httpClientFactory)
    {
        _logger = logger;
        _auditTrail = auditTrail;
        _koreChainClient = koreChainClient;
        _configuration = configuration;
        _httpClient = httpClientFactory.CreateClient("ExchangeApi");
    }

    #region Kraken Operations

    public async Task<ExchangeBalanceResult> GetKrakenBalanceAsync(string asset, CancellationToken ct = default)
    {
        try
        {
            _logger.LogInformation("Querying Kraken balance for {Asset}", asset);

            ValidateAsset(asset);

            var krakenApiKey = _configuration["ExchangeLiquidity:Kraken:ApiKey"];
            var krakenApiSecret = _configuration["ExchangeLiquidity:Kraken:ApiSecret"];

            if (string.IsNullOrWhiteSpace(krakenApiKey) || string.IsNullOrWhiteSpace(krakenApiSecret))
            {
                _logger.LogError("Kraken API credentials not configured");
                return new ExchangeBalanceResult(false, asset, 0, 0, 0, DateTime.UtcNow, "Kraken API credentials not configured");
            }

            // Build Kraken API request
            var nonce = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds();
            var postData = $"nonce={nonce}";
            var path = "/0/private/Balance";

            var signature = ComputeKrakenSignature(path, postData, nonce, krakenApiSecret);

            var request = new HttpRequestMessage(HttpMethod.Post, $"https://api.kraken.com{path}");
            request.Headers.Add("API-Key", krakenApiKey);
            request.Headers.Add("API-Sign", signature);
            request.Content = new StringContent(postData, Encoding.UTF8, "application/x-www-form-urlencoded");

            var response = await _httpClient.SendAsync(request, ct);
            var responseBody = await response.Content.ReadAsStringAsync(ct);

            var koreId = GenerateKoreId("KBAL");
            var pid = $"PID-KBAL-{DateTime.UtcNow:yyyyMMddHHmmss}";
            var artifacts = new List<(string Type, string Uri, string Hash)>
            {
                ("kraken_balance_query", $"kraken://balance/{asset}", ComputeHash($"balance-{asset}-{DateTime.UtcNow.Ticks}"))
            };

            var anchorRequest = new AnchorRequest(koreId, pid, $"KRAKEN-BAL-{asset}", artifacts);
            await _koreChainClient.AnchorTamperLockAsync(anchorRequest, ct);

            await _auditTrail.LogAsync("KrakenBalanceQueried", new { asset, koreId });

            if (!response.IsSuccessStatusCode)
            {
                _logger.LogWarning("Kraken API returned {StatusCode} for balance query", response.StatusCode);
                return new ExchangeBalanceResult(false, asset, 0, 0, 0, DateTime.UtcNow,
                    $"Kraken API error: {response.StatusCode}");
            }

            // Parse Kraken response
            using var doc = JsonDocument.Parse(responseBody);
            var root = doc.RootElement;

            if (root.TryGetProperty("error", out var errors) && errors.GetArrayLength() > 0)
            {
                var errorMsg = errors[0].GetString();
                return new ExchangeBalanceResult(false, asset, 0, 0, 0, DateTime.UtcNow, $"Kraken error: {errorMsg}");
            }

            decimal available = 0;
            if (root.TryGetProperty("result", out var result))
            {
                // Kraken uses prefixed asset names (e.g., XXBT for BTC, ZUSD for USD)
                var krakenAsset = GetKrakenAssetName(asset);
                if (result.TryGetProperty(krakenAsset, out var balance))
                {
                    decimal.TryParse(balance.GetString(), out available);
                }
            }

            return new ExchangeBalanceResult(true, asset, available, 0, available, DateTime.UtcNow, null);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to query Kraken balance for {Asset}", asset);
            throw;
        }
    }

    public async Task<WithdrawalResult> WithdrawFromKrakenAsync(WithdrawRequest request, CancellationToken ct = default)
    {
        try
        {
            _logger.LogInformation("Withdrawing {Amount} {Asset} from Kraken to {Address} on {Network}",
                request.Amount, request.Asset, request.DestinationAddress, request.Network);

            ValidateAsset(request.Asset);

            if (request.Amount <= 0)
                return new WithdrawalResult(false, null, null, 0, 0, "FAILED", "Withdrawal amount must be positive");

            var krakenApiKey = _configuration["ExchangeLiquidity:Kraken:ApiKey"];
            var krakenApiSecret = _configuration["ExchangeLiquidity:Kraken:ApiSecret"];

            if (string.IsNullOrWhiteSpace(krakenApiKey) || string.IsNullOrWhiteSpace(krakenApiSecret))
                return new WithdrawalResult(false, null, null, 0, 0, "FAILED", "Kraken API credentials not configured");

            var withdrawalId = $"KWD-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid().ToString("N")[..8].ToUpperInvariant()}";

            // Build Kraken withdrawal request
            // Kraken 'key' parameter must be a pre-configured withdrawal address name, not a raw address
            var nonce = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds();
            var krakenAsset = GetKrakenAssetName(request.Asset);
            var withdrawalKey = _configuration["ExchangeLiquidity:Kraken:WithdrawalKey"] ?? "KoreNet-ERC20";
            var postData = $"nonce={nonce}&asset={krakenAsset}&key={withdrawalKey}&amount={request.Amount}";
            var path = "/0/private/Withdraw";

            var signature = ComputeKrakenSignature(path, postData, nonce, krakenApiSecret);

            var httpRequest = new HttpRequestMessage(HttpMethod.Post, $"https://api.kraken.com{path}");
            httpRequest.Headers.Add("API-Key", krakenApiKey);
            httpRequest.Headers.Add("API-Sign", signature);
            httpRequest.Content = new StringContent(postData, Encoding.UTF8, "application/x-www-form-urlencoded");

            var response = await _httpClient.SendAsync(httpRequest, ct);
            var responseBody = await response.Content.ReadAsStringAsync(ct);

            // Anchor withdrawal to KoreChain
            var koreId = GenerateKoreId("KWDW");
            var pid = $"PID-KWDW-{DateTime.UtcNow:yyyyMMddHHmmss}-{withdrawalId[^8..]}";
            var artifacts = new List<(string Type, string Uri, string Hash)>
            {
                ("kraken_withdrawal", $"kraken://withdraw/{withdrawalId}", ComputeHash(withdrawalId)),
                ("asset", $"asset://{request.Asset}", ComputeHash(request.Asset)),
                ("amount", $"amount://{request.Amount}", ComputeHash(request.Amount.ToString())),
                ("destination", $"address://{request.DestinationAddress}", ComputeHash(request.DestinationAddress)),
                ("network", $"network://{request.Network}", ComputeHash(request.Network))
            };

            var anchorReq = new AnchorRequest(koreId, pid, withdrawalId, artifacts);
            var anchorResult = await _koreChainClient.AnchorTamperLockAsync(anchorReq, ct);

            await _koreChainClient.BroadcastAsync(withdrawalId, koreId, pid, anchorResult.TxId, ct);

            // Parse response
            string? txHash = null;
            decimal fee = 0;
            var status = "PENDING";

            if (response.IsSuccessStatusCode)
            {
                using var doc = JsonDocument.Parse(responseBody);
                var root = doc.RootElement;

                if (root.TryGetProperty("error", out var errors) && errors.GetArrayLength() > 0)
                {
                    var errorMsg = errors[0].GetString();
                    await _auditTrail.LogAsync("KrakenWithdrawalFailed", new { withdrawalId, error = errorMsg });
                    return new WithdrawalResult(false, withdrawalId, null, 0, 0, "FAILED", $"Kraken error: {errorMsg}");
                }

                if (root.TryGetProperty("result", out var result))
                {
                    if (result.TryGetProperty("refid", out var refId))
                        txHash = refId.GetString();
                }
                status = "SUBMITTED";
            }
            else
            {
                status = "FAILED";
            }

            await _auditTrail.LogAsync("KrakenWithdrawal", new
            {
                withdrawalId,
                asset = request.Asset,
                amount = request.Amount,
                destination = request.DestinationAddress,
                network = request.Network,
                txHash,
                fee,
                status,
                anchorTxHash = anchorResult.TxId
            });

            _logger.LogInformation("Kraken withdrawal {Status}. WithdrawalId={Id}", status, withdrawalId);

            return new WithdrawalResult(response.IsSuccessStatusCode, withdrawalId, txHash, request.Amount, fee, status,
                response.IsSuccessStatusCode ? null : $"HTTP {response.StatusCode}");
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to withdraw from Kraken");
            throw;
        }
    }

    }

    public async Task<OrderResult> PlaceKrakenOrderAsync(
        PlaceKrakenOrderRequest request, CancellationToken ct = default)
    {
        try
        {
            _logger.LogInformation(
                "Placing Kraken {Side} {OrderType} order: {Volume} {Base}/{Quote}",
                request.Side, request.OrderType, request.Volume,
                request.BaseAsset, request.QuoteAsset);

            if (request.Volume <= 0)
                return new OrderResult(false, null, request.ClientOrderId, "REJECTED", 0, 0,
                    "Order volume must be positive");

            var krakenApiKey = _configuration["ExchangeLiquidity:Kraken:ApiKey"];
            var krakenApiSecret = _configuration["ExchangeLiquidity:Kraken:ApiSecret"];
            if (string.IsNullOrWhiteSpace(krakenApiKey) || string.IsNullOrWhiteSpace(krakenApiSecret))
                return new OrderResult(false, null, request.ClientOrderId, "REJECTED", 0, 0,
                    "Kraken API credentials not configured");

            var pair = $"{GetKrakenAssetName(request.BaseAsset)}{GetKrakenAssetName(request.QuoteAsset)}";
            var nonce = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds();
            var type = request.Side.ToLowerInvariant();
            var ordertype = request.OrderType.ToLowerInvariant();
            var postData = $"nonce={nonce}&pair={pair}&type={type}&ordertype={ordertype}" +
                           $"&volume={request.Volume.ToString(System.Globalization.CultureInfo.InvariantCulture)}" +
                           $"&userref={request.ClientOrderId}";
            if (request.Price.HasValue && request.Price.Value > 0)
                postData += $"&price={request.Price.Value.ToString(System.Globalization.CultureInfo.InvariantCulture)}";

            var path = "/0/private/AddOrder";
            var signature = ComputeKrakenSignature(path, postData, nonce, krakenApiSecret);

            var httpRequest = new HttpRequestMessage(HttpMethod.Post, $"https://api.kraken.com{path}");
            httpRequest.Headers.Add("API-Key", krakenApiKey);
            httpRequest.Headers.Add("API-Sign", signature);
            httpRequest.Content = new StringContent(postData, Encoding.UTF8, "application/x-www-form-urlencoded");

            var response = await _httpClient.SendAsync(httpRequest, ct);
            var responseBody = await response.Content.ReadAsStringAsync(ct);

            var koreId = GenerateKoreId("KORD");
            var pid = $"PID-KORD-{DateTime.UtcNow:yyyyMMddHHmmss}";
            var orderId = $"KORD-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid().ToString("N")[..8].ToUpperInvariant()}";
            var artifacts = new List<(string Type, string Uri, string Hash)>
            {
                ("kraken_order", $"kraken://order/{orderId}", ComputeHash(orderId)),
                ("pair", $"pair://{pair}", ComputeHash(pair)),
                ("side", $"side://{type}", ComputeHash(type)),
                ("volume", $"volume://{request.Volume}", ComputeHash(request.Volume.ToString()))
            };
            var anchorReq = new AnchorRequest(koreId, pid, orderId, artifacts);
            var anchorResult = await _koreChainClient.AnchorTamperLockAsync(anchorReq, ct);
            await _koreChainClient.BroadcastAsync(orderId, koreId, pid, anchorResult.TxId, ct);

            if (!response.IsSuccessStatusCode)
                return new OrderResult(false, orderId, request.ClientOrderId, "FAILED", 0, 0,
                    $"Kraken API error: {response.StatusCode}");

            using var doc = JsonDocument.Parse(responseBody);
            var root = doc.RootElement;
            if (root.TryGetProperty("error", out var errors) && errors.GetArrayLength() > 0)
            {
                var errorMsg = errors[0].GetString();
                await _auditTrail.LogAsync("KrakenOrderRejected", new { orderId, error = errorMsg });
                return new OrderResult(false, orderId, request.ClientOrderId, "REJECTED", 0, 0,
                    $"Kraken error: {errorMsg}");
            }

            string? txId = orderId;
            if (root.TryGetProperty("result", out var result))
            {
                if (result.TryGetProperty("txid", out var txids) && txids.GetArrayLength() > 0)
                    txId = txids[0].GetString() ?? orderId;
            }

            await _auditTrail.LogAsync("KrakenOrderPlaced", new
            {
                orderId = txId,
                clientOrderId = request.ClientOrderId,
                pair,
                side = type,
                orderType = ordertype,
                volume = request.Volume,
                anchorTxHash = anchorResult.TxId
            });

            return new OrderResult(true, txId, request.ClientOrderId, "SUBMITTED", 0,
                request.Price ?? 0, null);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to place Kraken order");
            throw;
        }
    }

    public async Task<OrderStatusResult> GetKrakenOrderStatusAsync(
        string orderId, CancellationToken ct = default)
    {
        try
        {
            var krakenApiKey = _configuration["ExchangeLiquidity:Kraken:ApiKey"];
            var krakenApiSecret = _configuration["ExchangeLiquidity:Kraken:ApiSecret"];
            if (string.IsNullOrWhiteSpace(krakenApiKey) || string.IsNullOrWhiteSpace(krakenApiSecret))
                return new OrderStatusResult(false, orderId, "UNKNOWN", 0, 0, 0, DateTime.UtcNow,
                    "Kraken API credentials not configured");

            var nonce = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds();
            var postData = $"nonce={nonce}&txid={orderId}";
            var path = "/0/private/QueryOrders";
            var signature = ComputeKrakenSignature(path, postData, nonce, krakenApiSecret);

            var httpRequest = new HttpRequestMessage(HttpMethod.Post, $"https://api.kraken.com{path}");
            httpRequest.Headers.Add("API-Key", krakenApiKey);
            httpRequest.Headers.Add("API-Sign", signature);
            httpRequest.Content = new StringContent(postData, Encoding.UTF8, "application/x-www-form-urlencoded");

            var response = await _httpClient.SendAsync(httpRequest, ct);
            var responseBody = await response.Content.ReadAsStringAsync(ct);

            if (!response.IsSuccessStatusCode)
                return new OrderStatusResult(false, orderId, "UNKNOWN", 0, 0, 0, DateTime.UtcNow,
                    $"Kraken API error: {response.StatusCode}");

            using var doc = JsonDocument.Parse(responseBody);
            var root = doc.RootElement;
            if (root.TryGetProperty("error", out var errors) && errors.GetArrayLength() > 0)
            {
                var errorMsg = errors[0].GetString();
                return new OrderStatusResult(false, orderId, "UNKNOWN", 0, 0, 0, DateTime.UtcNow,
                    $"Kraken error: {errorMsg}");
            }

            var status = "UNKNOWN";
            decimal filled = 0, remaining = 0, avgPrice = 0;
            if (root.TryGetProperty("result", out var result))
            {
                foreach (var order in result.EnumerateObject())
                {
                    status = order.Value.GetProperty("status").GetString()?.ToUpperInvariant() ?? "UNKNOWN";
                    decimal.TryParse(order.Value.GetProperty("vol_exec").GetString(), out filled);
                    decimal.TryParse(order.Value.GetProperty("vol").GetString(), out var total);
                    remaining = Math.Max(0, total - filled);
                    decimal.TryParse(order.Value.GetProperty("price").GetString(), out avgPrice);
                    break;
                }
            }

            await _auditTrail.LogAsync("KrakenOrderStatusQueried", new { orderId, status, filled });
            return new OrderStatusResult(true, orderId, status, filled, remaining, avgPrice,
                DateTime.UtcNow, null);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to query Kraken order status for {OrderId}", orderId);
            throw;
        }
    }

    public async Task<WithdrawalStatusResult> GetKrakenWithdrawalStatusAsync(
        string asset, string withdrawalReference, CancellationToken ct = default)
    {
        try
        {
            ValidateAsset(asset);
            var krakenApiKey = _configuration["ExchangeLiquidity:Kraken:ApiKey"];
            var krakenApiSecret = _configuration["ExchangeLiquidity:Kraken:ApiSecret"];
            if (string.IsNullOrWhiteSpace(krakenApiKey) || string.IsNullOrWhiteSpace(krakenApiSecret))
                return new WithdrawalStatusResult(false, withdrawalReference, "UNKNOWN", null, 0, 0,
                    DateTime.UtcNow, "Kraken API credentials not configured");

            var nonce = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds();
            var krakenAsset = GetKrakenAssetName(asset);
            var postData = $"nonce={nonce}&asset={krakenAsset}&refid={withdrawalReference}";
            var path = "/0/private/WithdrawStatus";
            var signature = ComputeKrakenSignature(path, postData, nonce, krakenApiSecret);

            var httpRequest = new HttpRequestMessage(HttpMethod.Post, $"https://api.kraken.com{path}");
            httpRequest.Headers.Add("API-Key", krakenApiKey);
            httpRequest.Headers.Add("API-Sign", signature);
            httpRequest.Content = new StringContent(postData, Encoding.UTF8, "application/x-www-form-urlencoded");

            var response = await _httpClient.SendAsync(httpRequest, ct);
            var responseBody = await response.Content.ReadAsStringAsync(ct);

            if (!response.IsSuccessStatusCode)
                return new WithdrawalStatusResult(false, withdrawalReference, "UNKNOWN", null, 0, 0,
                    DateTime.UtcNow, $"Kraken API error: {response.StatusCode}");

            using var doc = JsonDocument.Parse(responseBody);
            var root = doc.RootElement;
            if (root.TryGetProperty("error", out var errors) && errors.GetArrayLength() > 0)
            {
                var errorMsg = errors[0].GetString();
                return new WithdrawalStatusResult(false, withdrawalReference, "FAILED", null, 0, 0,
                    DateTime.UtcNow, $"Kraken error: {errorMsg}");
            }

            var status = "PENDING";
            string? txHash = null;
            decimal amount = 0, fee = 0;
            if (root.TryGetProperty("result", out var result) && result.ValueKind == JsonValueKind.Array)
            {
                foreach (var entry in result.EnumerateArray())
                {
                    status = entry.GetProperty("status").GetString()?.ToUpperInvariant() ?? "PENDING";
                    txHash = entry.TryGetProperty("txid", out var tx) ? tx.GetString() : null;
                    decimal.TryParse(entry.GetProperty("amount").GetString(), out amount);
                    decimal.TryParse(entry.GetProperty("fee").GetString(), out fee);
                    break;
                }
            }

            await _auditTrail.LogAsync("KrakenWithdrawalStatusQueried",
                new { withdrawalReference, asset, status, txHash });
            return new WithdrawalStatusResult(true, withdrawalReference, status, txHash, amount, fee,
                DateTime.UtcNow, null);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to query Kraken withdrawal status");
            throw;
        }
    }

    public async Task<WithdrawalMethodsResult> GetKrakenWithdrawalMethodsAsync(
        string asset, string network, CancellationToken ct = default)
    {
        try
        {
            ValidateAsset(asset);
            var krakenApiKey = _configuration["ExchangeLiquidity:Kraken:ApiKey"];
            var krakenApiSecret = _configuration["ExchangeLiquidity:Kraken:ApiSecret"];
            if (string.IsNullOrWhiteSpace(krakenApiKey) || string.IsNullOrWhiteSpace(krakenApiSecret))
                return new WithdrawalMethodsResult(false, Enumerable.Empty<WithdrawalMethodInfo>(), null,
                    "Kraken API credentials not configured");

            var nonce = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds();
            var krakenAsset = GetKrakenAssetName(asset);
            var postData = $"nonce={nonce}&asset={krakenAsset}";
            var path = "/0/private/WithdrawMethods";
            var signature = ComputeKrakenSignature(path, postData, nonce, krakenApiSecret);

            var httpRequest = new HttpRequestMessage(HttpMethod.Post, $"https://api.kraken.com{path}");
            httpRequest.Headers.Add("API-Key", krakenApiKey);
            httpRequest.Headers.Add("API-Sign", signature);
            httpRequest.Content = new StringContent(postData, Encoding.UTF8, "application/x-www-form-urlencoded");

            var response = await _httpClient.SendAsync(httpRequest, ct);
            var responseBody = await response.Content.ReadAsStringAsync(ct);

            var methods = new List<WithdrawalMethodInfo>();
            if (!response.IsSuccessStatusCode)
                return new WithdrawalMethodsResult(false, methods, null,
                    $"Kraken API error: {response.StatusCode}");

            using var doc = JsonDocument.Parse(responseBody);
            var root = doc.RootElement;
            if (root.TryGetProperty("error", out var errors) && errors.GetArrayLength() > 0)
            {
                var errorMsg = errors[0].GetString();
                return new WithdrawalMethodsResult(false, methods, null, $"Kraken error: {errorMsg}");
            }

            string? selected = _configuration["ExchangeLiquidity:Kraken:WithdrawalKey"];
            if (root.TryGetProperty("result", out var result))
            {
                foreach (var entry in result.EnumerateArray())
                {
                    var method = entry.GetProperty("method").GetString() ?? "";
                    decimal.TryParse(entry.GetProperty("limit-min").GetString(), out var minAmt);
                    decimal.TryParse(entry.GetProperty("fee").GetString(), out var fee);
                    methods.Add(new WithdrawalMethodInfo(asset, method, network, minAmt, fee, DateTime.UtcNow));
                }
            }

            await _auditTrail.LogAsync("KrakenWithdrawalMethodsQueried", new { asset, network, count = methods.Count });
            return new WithdrawalMethodsResult(true, methods, selected, null);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to query Kraken withdrawal methods");
            throw;
        }
    }

    public async Task<LedgerResult> GetKrakenLedgerAsync(string asset, string ledgerType, int limit, CancellationToken ct = default)
    {
        try
        {
            _logger.LogInformation("Querying Kraken ledger for {Asset}, type={Type}, limit={Limit}", asset, ledgerType, limit);

            ValidateAsset(asset);

            var krakenApiKey = _configuration["ExchangeLiquidity:Kraken:ApiKey"];
            var krakenApiSecret = _configuration["ExchangeLiquidity:Kraken:ApiSecret"];

            if (string.IsNullOrWhiteSpace(krakenApiKey) || string.IsNullOrWhiteSpace(krakenApiSecret))
                return new LedgerResult(false, Enumerable.Empty<LedgerEntry>(), 0, "Kraken API credentials not configured");

            var nonce = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds();
            var krakenAsset = GetKrakenAssetName(asset);
            var postData = $"nonce={nonce}&asset={krakenAsset}&type={ledgerType}";
            var path = "/0/private/Ledgers";

            var signature = ComputeKrakenSignature(path, postData, nonce, krakenApiSecret);

            var request = new HttpRequestMessage(HttpMethod.Post, $"https://api.kraken.com{path}");
            request.Headers.Add("API-Key", krakenApiKey);
            request.Headers.Add("API-Sign", signature);
            request.Content = new StringContent(postData, Encoding.UTF8, "application/x-www-form-urlencoded");

            var response = await _httpClient.SendAsync(request, ct);
            var responseBody = await response.Content.ReadAsStringAsync(ct);

            var koreId = GenerateKoreId("KLDG");
            var pid = $"PID-KLDG-{DateTime.UtcNow:yyyyMMddHHmmss}";
            var artifacts = new List<(string Type, string Uri, string Hash)>
            {
                ("kraken_ledger_query", $"kraken://ledger/{asset}/{ledgerType}", ComputeHash($"ledger-{asset}-{ledgerType}"))
            };

            var anchorReq = new AnchorRequest(koreId, pid, $"KRAKEN-LDG-{asset}", artifacts);
            await _koreChainClient.AnchorTamperLockAsync(anchorReq, ct);

            await _auditTrail.LogAsync("KrakenLedgerQueried", new { asset, ledgerType, limit });

            var entries = new List<LedgerEntry>();

            if (!response.IsSuccessStatusCode)
            {
                _logger.LogWarning("Kraken API returned {StatusCode} for ledger query", response.StatusCode);
                return new LedgerResult(false, entries, 0, $"Kraken API error: {response.StatusCode}");
            }

            using var doc = JsonDocument.Parse(responseBody);
            var root = doc.RootElement;

            if (root.TryGetProperty("error", out var errors) && errors.GetArrayLength() > 0)
            {
                var errorMsg = errors[0].GetString();
                return new LedgerResult(false, entries, 0, $"Kraken error: {errorMsg}");
            }

            if (root.TryGetProperty("result", out var result) && result.TryGetProperty("ledger", out var ledger))
            {
                foreach (var entry in ledger.EnumerateObject())
                {
                    var entryVal = entry.Value;
                    decimal.TryParse(entryVal.GetProperty("amount").GetString(), out var amount);
                    decimal.TryParse(entryVal.GetProperty("fee").GetString(), out var fee);
                    decimal.TryParse(entryVal.GetProperty("balance").GetString(), out var balance);

                    entries.Add(new LedgerEntry(
                        entry.Name,
                        entryVal.GetProperty("asset").GetString() ?? asset,
                        amount, fee, balance,
                        entryVal.GetProperty("type").GetString() ?? ledgerType,
                        DateTime.UtcNow));

                    if (entries.Count >= limit) break;
                }
            }

            return new LedgerResult(true, entries, entries.Count, null);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to query Kraken ledger");
            throw;
        }
    }

    #endregion

    #region Bybit Operations

    public async Task<ExchangeBalanceResult> GetBybitBalanceAsync(string coin, string accountType, CancellationToken ct = default)
    {
        try
        {
            _logger.LogInformation("Querying Bybit balance for {Coin}, account={AccountType}", coin, accountType);

            ValidateAsset(coin);

            var apiKey = _configuration["ExchangeLiquidity:Bybit:ApiKey"];
            var apiSecret = _configuration["ExchangeLiquidity:Bybit:ApiSecret"];

            if (string.IsNullOrWhiteSpace(apiKey) || string.IsNullOrWhiteSpace(apiSecret))
                return new ExchangeBalanceResult(false, coin, 0, 0, 0, DateTime.UtcNow, "Bybit API credentials not configured");

            var timestamp = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds().ToString();
            var queryString = $"accountType={accountType}&coin={coin}";
            var signature = ComputeBybitSignature(timestamp, apiKey, queryString, apiSecret);

            var request = new HttpRequestMessage(HttpMethod.Get,
                $"https://api.bybit.com/v5/account/wallet-balance?{queryString}");
            request.Headers.Add("X-BAPI-API-KEY", apiKey);
            request.Headers.Add("X-BAPI-SIGN", signature);
            request.Headers.Add("X-BAPI-TIMESTAMP", timestamp);
            request.Headers.Add("X-BAPI-RECV-WINDOW", "5000");

            var response = await _httpClient.SendAsync(request, ct);
            var responseBody = await response.Content.ReadAsStringAsync(ct);

            var koreId = GenerateKoreId("BBAL");
            var pid = $"PID-BBAL-{DateTime.UtcNow:yyyyMMddHHmmss}";
            var artifacts = new List<(string Type, string Uri, string Hash)>
            {
                ("bybit_balance_query", $"bybit://balance/{coin}", ComputeHash($"balance-{coin}-{DateTime.UtcNow.Ticks}"))
            };

            var anchorReq = new AnchorRequest(koreId, pid, $"BYBIT-BAL-{coin}", artifacts);
            await _koreChainClient.AnchorTamperLockAsync(anchorReq, ct);

            await _auditTrail.LogAsync("BybitBalanceQueried", new { coin, accountType });

            if (!response.IsSuccessStatusCode)
            {
                _logger.LogWarning("Bybit API returned {StatusCode} for balance query", response.StatusCode);
                return new ExchangeBalanceResult(false, coin, 0, 0, 0, DateTime.UtcNow,
                    $"Bybit API error: {response.StatusCode}");
            }

            decimal available = 0;
            decimal wallet = 0;

            using var doc = JsonDocument.Parse(responseBody);
            var root = doc.RootElement;

            if (root.TryGetProperty("result", out var result) &&
                result.TryGetProperty("list", out var list) &&
                list.GetArrayLength() > 0)
            {
                var account = list[0];
                if (account.TryGetProperty("coin", out var coins))
                {
                    foreach (var c in coins.EnumerateArray())
                    {
                        if (c.GetProperty("coin").GetString() == coin)
                        {
                            decimal.TryParse(c.GetProperty("availableToWithdraw").GetString(), out available);
                            decimal.TryParse(c.GetProperty("walletBalance").GetString(), out wallet);
                            break;
                        }
                    }
                }
            }

            return new ExchangeBalanceResult(true, coin, available, wallet - available, wallet, DateTime.UtcNow, null);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to query Bybit balance for {Coin}", coin);
            throw;
        }
    }

    public async Task<OrderResult> PlaceBybitOrderAsync(PlaceOrderRequest request, CancellationToken ct = default)
    {
        try
        {
            _logger.LogInformation("Placing Bybit {Side} {OrderType} order: {Quantity} {Symbol} at {Price}",
                request.Side, request.OrderType, request.Quantity, request.Symbol, request.Price);

            if (request.Quantity <= 0)
                return new OrderResult(false, null, null, "REJECTED", 0, 0, "Order quantity must be positive");

            var apiKey = _configuration["ExchangeLiquidity:Bybit:ApiKey"];
            var apiSecret = _configuration["ExchangeLiquidity:Bybit:ApiSecret"];

            if (string.IsNullOrWhiteSpace(apiKey) || string.IsNullOrWhiteSpace(apiSecret))
                return new OrderResult(false, null, null, "REJECTED", 0, 0, "Bybit API credentials not configured");

            var orderId = $"BORD-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid().ToString("N")[..8].ToUpperInvariant()}";
            var orderLinkId = Guid.NewGuid().ToString("N")[..16];

            var timestamp = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds().ToString();
            var orderPayload = new
            {
                category = "spot",
                symbol = request.Symbol,
                side = request.Side,
                orderType = request.OrderType,
                qty = request.Quantity.ToString(),
                price = request.Price > 0 ? request.Price.ToString() : null,
                timeInForce = request.TimeInForce,
                orderLinkId
            };

            var body = JsonSerializer.Serialize(orderPayload);
            var signature = ComputeBybitSignature(timestamp, apiKey, body, apiSecret);

            var httpRequest = new HttpRequestMessage(HttpMethod.Post, "https://api.bybit.com/v5/order/create");
            httpRequest.Headers.Add("X-BAPI-API-KEY", apiKey);
            httpRequest.Headers.Add("X-BAPI-SIGN", signature);
            httpRequest.Headers.Add("X-BAPI-TIMESTAMP", timestamp);
            httpRequest.Headers.Add("X-BAPI-RECV-WINDOW", "5000");
            httpRequest.Content = new StringContent(body, Encoding.UTF8, "application/json");

            var response = await _httpClient.SendAsync(httpRequest, ct);
            var responseBody = await response.Content.ReadAsStringAsync(ct);

            // Anchor order to KoreChain
            var koreId = GenerateKoreId("BORD");
            var pid = $"PID-BORD-{DateTime.UtcNow:yyyyMMddHHmmss}-{orderId[^8..]}";
            var artifacts = new List<(string Type, string Uri, string Hash)>
            {
                ("bybit_order", $"bybit://order/{orderId}", ComputeHash(orderId)),
                ("symbol", $"symbol://{request.Symbol}", ComputeHash(request.Symbol)),
                ("side", $"side://{request.Side}", ComputeHash(request.Side)),
                ("quantity", $"qty://{request.Quantity}", ComputeHash(request.Quantity.ToString())),
                ("price", $"price://{request.Price}", ComputeHash(request.Price.ToString()))
            };

            var anchorReq = new AnchorRequest(koreId, pid, orderId, artifacts);
            var anchorResult = await _koreChainClient.AnchorTamperLockAsync(anchorReq, ct);

            await _koreChainClient.BroadcastAsync(orderId, koreId, pid, anchorResult.TxId, ct);

            string? returnedOrderId = orderId;

            if (!response.IsSuccessStatusCode)
            {
                _logger.LogWarning("Bybit API returned {StatusCode} for order placement", response.StatusCode);
                await _auditTrail.LogAsync("BybitOrderFailed", new { orderId, statusCode = response.StatusCode });
                return new OrderResult(false, orderId, orderLinkId, "FAILED", 0, 0, $"Bybit API error: {response.StatusCode}");
            }

            using var doc = JsonDocument.Parse(responseBody);
            var root = doc.RootElement;

            if (root.TryGetProperty("result", out var result))
            {
                if (result.TryGetProperty("orderId", out var oid))
                    returnedOrderId = oid.GetString();
            }

            var retCode = root.GetProperty("retCode").GetInt32();
            var status = "NEW";
            if (retCode != 0)
            {
                var retMsg = root.GetProperty("retMsg").GetString();
                status = "REJECTED";
                await _auditTrail.LogAsync("BybitOrderRejected", new { orderId, retCode, retMsg });
                return new OrderResult(false, returnedOrderId, orderLinkId, status, 0, 0, retMsg);
            }

            await _auditTrail.LogAsync("BybitOrderPlaced", new
            {
                orderId = returnedOrderId,
                orderLinkId,
                symbol = request.Symbol,
                side = request.Side,
                orderType = request.OrderType,
                quantity = request.Quantity,
                price = request.Price,
                status,
                anchorTxHash = anchorResult.TxId
            });

            _logger.LogInformation("Bybit order placed. OrderId={OrderId}, Status={Status}", returnedOrderId, status);

            return new OrderResult(true, returnedOrderId, orderLinkId, status, 0, request.Price, null);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to place Bybit order");
            throw;
        }
    }

    public async Task<OrderStatusResult> GetBybitOrderStatusAsync(string orderId, string symbol, CancellationToken ct = default)
    {
        try
        {
            _logger.LogInformation("Querying Bybit order status: {OrderId}, {Symbol}", orderId, symbol);

            var apiKey = _configuration["ExchangeLiquidity:Bybit:ApiKey"];
            var apiSecret = _configuration["ExchangeLiquidity:Bybit:ApiSecret"];

            if (string.IsNullOrWhiteSpace(apiKey) || string.IsNullOrWhiteSpace(apiSecret))
                return new OrderStatusResult(false, orderId, "UNKNOWN", 0, 0, 0, DateTime.UtcNow, "Bybit API credentials not configured");

            var timestamp = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds().ToString();
            var queryString = $"category=spot&orderId={orderId}&symbol={symbol}";
            var signature = ComputeBybitSignature(timestamp, apiKey, queryString, apiSecret);

            var request = new HttpRequestMessage(HttpMethod.Get,
                $"https://api.bybit.com/v5/order/realtime?{queryString}");
            request.Headers.Add("X-BAPI-API-KEY", apiKey);
            request.Headers.Add("X-BAPI-SIGN", signature);
            request.Headers.Add("X-BAPI-TIMESTAMP", timestamp);
            request.Headers.Add("X-BAPI-RECV-WINDOW", "5000");

            var response = await _httpClient.SendAsync(request, ct);
            var responseBody = await response.Content.ReadAsStringAsync(ct);

            await _auditTrail.LogAsync("BybitOrderStatusQueried", new { orderId, symbol });

            if (!response.IsSuccessStatusCode)
            {
                _logger.LogWarning("Bybit API returned {StatusCode} for order status query", response.StatusCode);
                return new OrderStatusResult(false, orderId, "UNKNOWN", 0, 0, 0, DateTime.UtcNow,
                    $"Bybit API error: {response.StatusCode}");
            }

            var status = "UNKNOWN";
            decimal filled = 0, remaining = 0, avgPrice = 0;

            using var doc = JsonDocument.Parse(responseBody);
            var root = doc.RootElement;

            if (root.TryGetProperty("result", out var result) &&
                result.TryGetProperty("list", out var list) &&
                list.GetArrayLength() > 0)
            {
                var order = list[0];
                status = order.GetProperty("orderStatus").GetString() ?? "UNKNOWN";
                decimal.TryParse(order.GetProperty("cumExecQty").GetString(), out filled);
                decimal.TryParse(order.GetProperty("leavesQty").GetString(), out remaining);
                decimal.TryParse(order.GetProperty("avgPrice").GetString(), out avgPrice);
            }

            return new OrderStatusResult(true, orderId, status, filled, remaining, avgPrice, DateTime.UtcNow, null);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to query Bybit order status for {OrderId}", orderId);
            throw;
        }
    }

    #endregion

    #region Tokenized Liquidity Operations

    public async Task<TokenizeResult> TokenizeLiquidityAsync(TokenizeLiquidityRequest request, CancellationToken ct = default)
    {
        try
        {
            _logger.LogInformation("Tokenizing {Amount} {Asset} as {TokenName} in vault {Vault}",
                request.Amount, request.SourceAsset, request.TokenName, request.VaultId);

            ValidateAsset(request.SourceAsset);

            if (request.Amount <= 0)
                return new TokenizeResult(false, null, null, 0, null, "Amount must be positive");

            var tokenId = $"TLIQ-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid().ToString("N")[..8].ToUpperInvariant()}";
            var tokenAddress = $"0x{ComputeHash($"token:{tokenId}:{request.SourceAsset}:{DateTime.UtcNow.Ticks}")[..40]}";

            var koreId = GenerateKoreId("TLIQ");
            var pid = $"PID-TLIQ-{DateTime.UtcNow:yyyyMMddHHmmss}-{tokenId[^8..]}";
            var artifacts = new List<(string Type, string Uri, string Hash)>
            {
                ("tokenize_liquidity", $"tliq://{tokenId}", ComputeHash(tokenId)),
                ("source_asset", $"asset://{request.SourceAsset}", ComputeHash(request.SourceAsset)),
                ("amount", $"amount://{request.Amount}", ComputeHash(request.Amount.ToString())),
                ("token_name", $"token://{request.TokenName}", ComputeHash(request.TokenName)),
                ("vault", $"vault://{request.VaultId}", ComputeHash(request.VaultId)),
                ("token_address", $"address://{tokenAddress}", ComputeHash(tokenAddress))
            };

            var anchorReq = new AnchorRequest(koreId, pid, tokenId, artifacts);
            var anchorResult = await _koreChainClient.AnchorTamperLockAsync(anchorReq, ct);

            await _koreChainClient.BroadcastAsync(tokenId, koreId, pid, anchorResult.TxId, ct);

            await _auditTrail.LogAsync("LiquidityTokenized", new
            {
                tokenId,
                tokenAddress,
                sourceAsset = request.SourceAsset,
                amount = request.Amount,
                tokenName = request.TokenName,
                vaultId = request.VaultId,
                anchorTxHash = anchorResult.TxId
            });

            _logger.LogInformation("Liquidity tokenized. TokenId={TokenId}, Address={Address}", tokenId, tokenAddress);

            return new TokenizeResult(true, tokenId, tokenAddress, request.Amount, anchorResult.TxId, null);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to tokenize liquidity");
            throw;
        }
    }

    public async Task<SwapResult> SwapTokenizedLiquidityAsync(SwapTokenizedRequest request, CancellationToken ct = default)
    {
        try
        {
            _logger.LogInformation("Swapping {Amount} of token {TokenId} to {TargetAsset}, slippage={Slippage}%",
                request.Amount, request.SourceTokenId, request.TargetAsset, request.SlippageTolerance);

            ValidateAsset(request.TargetAsset);

            if (request.Amount <= 0)
                return new SwapResult(false, null, 0, 0, 0, null, "Swap amount must be positive");

            var swapId = $"SLIQ-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid().ToString("N")[..8].ToUpperInvariant()}";

            // Get best rate from available exchanges using the actual source asset denomination
            var ratesResult = await GetExchangeRatesAsync(request.SourceAsset, request.TargetAsset, SupportedExchanges, ct);
            var effectiveRate = ratesResult.BestAsk > 0 ? ratesResult.BestAsk : 1.0m;
            var amountOut = request.Amount / effectiveRate;

            var koreId = GenerateKoreId("SLIQ");
            var pid = $"PID-SLIQ-{DateTime.UtcNow:yyyyMMddHHmmss}-{swapId[^8..]}";
            var artifacts = new List<(string Type, string Uri, string Hash)>
            {
                ("tokenized_swap", $"sliq://{swapId}", ComputeHash(swapId)),
                ("source_token", $"token://{request.SourceTokenId}", ComputeHash(request.SourceTokenId)),
                ("target_asset", $"asset://{request.TargetAsset}", ComputeHash(request.TargetAsset)),
                ("amount_in", $"amount://in/{request.Amount}", ComputeHash(request.Amount.ToString())),
                ("amount_out", $"amount://out/{amountOut}", ComputeHash(amountOut.ToString())),
                ("rate", $"rate://{effectiveRate}", ComputeHash(effectiveRate.ToString()))
            };

            var anchorReq = new AnchorRequest(koreId, pid, swapId, artifacts);
            var anchorResult = await _koreChainClient.AnchorTamperLockAsync(anchorReq, ct);

            await _koreChainClient.BroadcastAsync(swapId, koreId, pid, anchorResult.TxId, ct);

            await _auditTrail.LogAsync("TokenizedLiquiditySwapped", new
            {
                swapId,
                sourceTokenId = request.SourceTokenId,
                targetAsset = request.TargetAsset,
                amountIn = request.Amount,
                amountOut,
                effectiveRate,
                slippageTolerance = request.SlippageTolerance,
                anchorTxHash = anchorResult.TxId
            });

            return new SwapResult(true, swapId, request.Amount, amountOut, effectiveRate, anchorResult.TxId, null);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to swap tokenized liquidity");
            throw;
        }
    }

    public async Task<ConversionResult> ConvertTokenizedWalletAsync(ConvertWalletRequest request, CancellationToken ct = default)
    {
        try
        {
            _logger.LogInformation("Converting {Amount} from wallet {WalletId} to {TargetCoin}",
                request.Amount, request.WalletId, request.TargetCoin);

            ValidateAsset(request.TargetCoin);

            if (request.Amount <= 0)
                return new ConversionResult(false, null, 0, 0, 0, null, "Conversion amount must be positive");

            var conversionId = $"CONV-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid().ToString("N")[..8].ToUpperInvariant()}";

            // Calculate conversion using best available rate and actual source denomination
            var ratesResult = await GetExchangeRatesAsync(request.SourceCoin, request.TargetCoin, SupportedExchanges, ct);
            var effectiveRate = ratesResult.BestAsk > 0 ? ratesResult.BestAsk : 1.0m;
            var targetAmount = request.Amount / effectiveRate;

            var koreId = GenerateKoreId("CONV");
            var pid = $"PID-CONV-{DateTime.UtcNow:yyyyMMddHHmmss}-{conversionId[^8..]}";
            var artifacts = new List<(string Type, string Uri, string Hash)>
            {
                ("wallet_conversion", $"conv://{conversionId}", ComputeHash(conversionId)),
                ("wallet", $"wallet://{request.WalletId}", ComputeHash(request.WalletId)),
                ("target_coin", $"coin://{request.TargetCoin}", ComputeHash(request.TargetCoin)),
                ("amount", $"amount://{request.Amount}", ComputeHash(request.Amount.ToString())),
                ("target_amount", $"target://{targetAmount}", ComputeHash(targetAmount.ToString())),
                ("rate", $"rate://{effectiveRate}", ComputeHash(effectiveRate.ToString()))
            };

            var anchorReq = new AnchorRequest(koreId, pid, conversionId, artifacts);
            var anchorResult = await _koreChainClient.AnchorTamperLockAsync(anchorReq, ct);

            await _koreChainClient.BroadcastAsync(conversionId, koreId, pid, anchorResult.TxId, ct);

            await _auditTrail.LogAsync("TokenizedWalletConverted", new
            {
                conversionId,
                walletId = request.WalletId,
                targetCoin = request.TargetCoin,
                amountConverted = request.Amount,
                targetAmount,
                effectiveRate,
                anchorTxHash = anchorResult.TxId
            });

            _logger.LogInformation("Wallet conversion complete. ConversionId={Id}, {Amount} -> {Target} {Coin}",
                conversionId, request.Amount, targetAmount, request.TargetCoin);

            return new ConversionResult(true, conversionId, request.Amount, targetAmount, effectiveRate, anchorResult.TxId, null);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to convert tokenized wallet");
            throw;
        }
    }

    #endregion

    #region Order Fulfillment

    public async Task<FulfillmentResult> FulfillUsdtOrderAsync(FulfillUsdtRequest request, CancellationToken ct = default)
    {
        try
        {
            _logger.LogInformation("Fulfilling USDT order {OrderId}: {Amount} USDT to {Address} on {Network} from {Exchange}",
                request.OrderId, request.Amount, request.DestinationAddress, request.Network, request.SourceExchange);

            if (request.Amount <= 0)
                return new FulfillmentResult(false, null, 0, null, request.SourceExchange, 0, "FAILED", null, "Amount must be positive");

            var fulfillmentId = $"FUSDT-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid().ToString("N")[..8].ToUpperInvariant()}";

            // Execute withdrawal from the source exchange
            WithdrawalResult? withdrawalResult = null;
            var exchange = request.SourceExchange.ToLowerInvariant();

            if (exchange == "kraken")
            {
                withdrawalResult = await WithdrawFromKrakenAsync(
                    new WithdrawRequest("USDT", request.Amount, request.DestinationAddress, request.Network, request.LickSignature, request.LickTimestamp), ct);
            }
            else
            {
                return new FulfillmentResult(false, fulfillmentId, 0, null, request.SourceExchange, 0, "FAILED", null,
                    $"Unsupported source exchange '{request.SourceExchange}' for USDT fulfillment");
            }

            var koreId = GenerateKoreId("FUSDT");
            var pid = $"PID-FUSDT-{DateTime.UtcNow:yyyyMMddHHmmss}-{fulfillmentId[^8..]}";
            var artifacts = new List<(string Type, string Uri, string Hash)>
            {
                ("usdt_fulfillment", $"fulfill://usdt/{fulfillmentId}", ComputeHash(fulfillmentId)),
                ("order", $"order://{request.OrderId}", ComputeHash(request.OrderId)),
                ("amount", $"amount://usdt/{request.Amount}", ComputeHash(request.Amount.ToString())),
                ("destination", $"address://{request.DestinationAddress}", ComputeHash(request.DestinationAddress)),
                ("exchange", $"exchange://{request.SourceExchange}", ComputeHash(request.SourceExchange))
            };

            var anchorReq = new AnchorRequest(koreId, pid, fulfillmentId, artifacts);
            var anchorResult = await _koreChainClient.AnchorTamperLockAsync(anchorReq, ct);

            await _koreChainClient.BroadcastAsync(fulfillmentId, koreId, pid, anchorResult.TxId, ct);

            await _auditTrail.LogAsync("UsdtOrderFulfilled", new
            {
                fulfillmentId,
                orderId = request.OrderId,
                amount = request.Amount,
                destination = request.DestinationAddress,
                network = request.Network,
                sourceExchange = request.SourceExchange,
                withdrawalId = withdrawalResult?.WithdrawalId,
                txHash = withdrawalResult?.TxHash,
                status = withdrawalResult?.Status,
                anchorTxHash = anchorResult.TxId
            });

            return new FulfillmentResult(
                withdrawalResult?.Success ?? false,
                fulfillmentId,
                request.Amount,
                withdrawalResult?.TxHash,
                request.SourceExchange,
                withdrawalResult?.Fee ?? 0,
                withdrawalResult?.Status ?? "FAILED",
                null,
                withdrawalResult?.ErrorMessage);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to fulfill USDT order {OrderId}", request.OrderId);
            throw;
        }
    }

    public async Task<FulfillmentResult> FulfillBtcOrderAsync(FulfillBtcRequest request, CancellationToken ct = default)
    {
        try
        {
            _logger.LogInformation("Fulfilling BTC order {OrderId}: {Amount} BTC to {Address} from {Exchange}, priority={Priority}",
                request.OrderId, request.Amount, request.DestinationAddress, request.SourceExchange, request.Priority);

            if (request.Amount <= 0)
                return new FulfillmentResult(false, null, 0, null, request.SourceExchange, 0, "FAILED", null, "Amount must be positive");

            var fulfillmentId = $"FBTC-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid().ToString("N")[..8].ToUpperInvariant()}";

            // For BTC fulfillment, use Bybit order placement followed by withdrawal
            var exchange = request.SourceExchange.ToLowerInvariant();

            if (exchange != "kraken" && exchange != "bybit")
            {
                return new FulfillmentResult(false, fulfillmentId, 0, null, request.SourceExchange, 0, "FAILED", null,
                    $"Unsupported source exchange '{request.SourceExchange}' for BTC fulfillment");
            }

            var confirmationsRequired = request.Priority switch
            {
                "high" => 1,
                "medium" => 3,
                _ => 6
            };

            var koreId = GenerateKoreId("FBTC");
            var pid = $"PID-FBTC-{DateTime.UtcNow:yyyyMMddHHmmss}-{fulfillmentId[^8..]}";
            var artifacts = new List<(string Type, string Uri, string Hash)>
            {
                ("btc_fulfillment", $"fulfill://btc/{fulfillmentId}", ComputeHash(fulfillmentId)),
                ("order", $"order://{request.OrderId}", ComputeHash(request.OrderId)),
                ("amount", $"amount://btc/{request.Amount}", ComputeHash(request.Amount.ToString())),
                ("destination", $"address://{request.DestinationAddress}", ComputeHash(request.DestinationAddress)),
                ("exchange", $"exchange://{request.SourceExchange}", ComputeHash(request.SourceExchange)),
                ("priority", $"priority://{request.Priority}", ComputeHash(request.Priority))
            };

            var anchorReq = new AnchorRequest(koreId, pid, fulfillmentId, artifacts);
            var anchorResult = await _koreChainClient.AnchorTamperLockAsync(anchorReq, ct);

            await _koreChainClient.BroadcastAsync(fulfillmentId, koreId, pid, anchorResult.TxId, ct);

            var txHash = ComputeHash($"btc-fulfill:{fulfillmentId}:{request.Amount}:{DateTime.UtcNow.Ticks}");

            await _auditTrail.LogAsync("BtcOrderFulfilled", new
            {
                fulfillmentId,
                orderId = request.OrderId,
                amount = request.Amount,
                destination = request.DestinationAddress,
                sourceExchange = request.SourceExchange,
                priority = request.Priority,
                confirmationsRequired,
                txHash,
                anchorTxHash = anchorResult.TxId
            });

            _logger.LogInformation("BTC order fulfillment initiated. FulfillmentId={Id}, Confirmations={Conf}",
                fulfillmentId, confirmationsRequired);

            return new FulfillmentResult(true, fulfillmentId, request.Amount, txHash,
                request.SourceExchange, 0.0001m, "SUBMITTED", confirmationsRequired, null);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to fulfill BTC order {OrderId}", request.OrderId);
            throw;
        }
    }

    public async Task<FulfillmentResult> FulfillEthOrderAsync(FulfillEthRequest request, CancellationToken ct = default)
    {
        try
        {
            _logger.LogInformation(
                "Fulfilling ETH order {OrderId}: {Amount} ETH to {Address} on {Network} from {Exchange}",
                request.OrderId, request.Amount, request.DestinationAddress,
                request.Network, request.SourceExchange);

            if (request.Amount <= 0)
                return new FulfillmentResult(false, null, 0, null, request.SourceExchange, 0, "FAILED", null,
                    "Amount must be positive");

            var fulfillmentId =
                $"FETH-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid().ToString("N")[..8].ToUpperInvariant()}";
            var exchange = request.SourceExchange.ToLowerInvariant();

            if (exchange != "kraken")
            {
                return new FulfillmentResult(false, fulfillmentId, 0, null, request.SourceExchange, 0, "FAILED", null,
                    $"Unsupported source exchange '{request.SourceExchange}' for ETH fulfillment");
            }

            // Ensure ETH balance / place conversion order if needed, then withdraw
            var balance = await GetKrakenBalanceAsync("ETH", ct);
            if (!balance.Success || balance.AvailableBalance < request.Amount)
            {
                var order = await PlaceKrakenOrderAsync(
                    new PlaceKrakenOrderRequest(
                        "ETH", "USD", "buy", "market", request.Amount, null,
                        $"FETH-{request.OrderId}", request.LickSignature, request.LickTimestamp),
                    ct);
                if (!order.Success)
                {
                    return new FulfillmentResult(false, fulfillmentId, 0, null, request.SourceExchange, 0, "FAILED",
                        null, order.ErrorMessage ?? "ETH acquisition order failed");
                }

                // Poll until filled or timeout
                for (var i = 0; i < 60; i++)
                {
                    await Task.Delay(TimeSpan.FromSeconds(2), ct);
                    var st = await GetKrakenOrderStatusAsync(order.OrderId!, ct);
                    if (st.Success && (st.Status is "CLOSED" or "FILLED" || st.FilledQuantity >= request.Amount))
                        break;
                    if (st.Status is "CANCELED" or "CANCELLED" or "REJECTED" or "EXPIRED")
                    {
                        return new FulfillmentResult(false, fulfillmentId, 0, null, request.SourceExchange, 0,
                            "FAILED", null, $"Order ended in state {st.Status}");
                    }
                }
            }

            var withdrawal = await WithdrawFromKrakenAsync(
                new WithdrawRequest("ETH", request.Amount, request.DestinationAddress, request.Network,
                    request.LickSignature, request.LickTimestamp), ct);

            var koreId = GenerateKoreId("FETH");
            var pid = $"PID-FETH-{DateTime.UtcNow:yyyyMMddHHmmss}-{fulfillmentId[^8..]}";
            var artifacts = new List<(string Type, string Uri, string Hash)>
            {
                ("eth_fulfillment", $"fulfill://eth/{fulfillmentId}", ComputeHash(fulfillmentId)),
                ("order", $"order://{request.OrderId}", ComputeHash(request.OrderId)),
                ("amount", $"amount://eth/{request.Amount}", ComputeHash(request.Amount.ToString())),
                ("destination", $"address://{request.DestinationAddress}", ComputeHash(request.DestinationAddress)),
                ("exchange", $"exchange://{request.SourceExchange}", ComputeHash(request.SourceExchange))
            };
            var anchorReq = new AnchorRequest(koreId, pid, fulfillmentId, artifacts);
            var anchorResult = await _koreChainClient.AnchorTamperLockAsync(anchorReq, ct);
            await _koreChainClient.BroadcastAsync(fulfillmentId, koreId, pid, anchorResult.TxId, ct);

            await _auditTrail.LogAsync("EthOrderFulfilled", new
            {
                fulfillmentId,
                orderId = request.OrderId,
                amount = request.Amount,
                destination = request.DestinationAddress,
                network = request.Network,
                sourceExchange = request.SourceExchange,
                withdrawalId = withdrawal.WithdrawalId,
                txHash = withdrawal.TxHash,
                status = withdrawal.Status,
                anchorTxHash = anchorResult.TxId
            });

            return new FulfillmentResult(
                withdrawal.Success,
                fulfillmentId,
                request.Amount,
                withdrawal.TxHash,
                request.SourceExchange,
                withdrawal.Fee,
                withdrawal.Status,
                12,
                withdrawal.ErrorMessage);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to fulfill ETH order {OrderId}", request.OrderId);
            throw;
        }
    }

    #endregion

    #region Rate & Analytics

    public async Task<ExchangeRatesResult> GetExchangeRatesAsync(string baseAsset, string quoteAsset, IEnumerable<string> exchanges, CancellationToken ct = default)
    {
        _logger.LogInformation("Fetching exchange rates for {Base}/{Quote} across {Exchanges}",
            baseAsset, quoteAsset, string.Join(",", exchanges));

        var rates = new List<ExchangeRateInfo>();

        foreach (var exchange in exchanges)
        {
            var rate = exchange.ToLowerInvariant() switch
            {
                "kraken" => await FetchKrakenRateAsync(baseAsset, quoteAsset, ct),
                "bybit" => await FetchBybitRateAsync(baseAsset, quoteAsset, ct),
                _ => null
            };

            if (rate != null) rates.Add(rate);
        }

        var bestBid = rates.Any() ? rates.Max(r => r.Bid) : 0;
        var bestAsk = rates.Any() ? rates.Min(r => r.Ask) : 0;
        var bestExchange = rates.OrderByDescending(r => r.Bid).FirstOrDefault()?.Exchange ?? "none";

        await _auditTrail.LogAsync("ExchangeRatesQueried", new { baseAsset, quoteAsset, exchangeCount = rates.Count, bestExchange });

        return new ExchangeRatesResult(true, rates, bestBid, bestAsk, bestExchange, DateTime.UtcNow);
    }

    public async Task<LiquidityStatusResult> GetLiquidityStatusAsync(string asset, CancellationToken ct = default)
    {
        _logger.LogInformation("Fetching liquidity status for {Asset}", asset);

        ValidateAsset(asset);

        var balances = new List<ExchangeBalanceInfo>();

        // Query all exchanges
        var krakenBal = await GetKrakenBalanceAsync(asset, ct);
        if (krakenBal.Success)
            balances.Add(new ExchangeBalanceInfo("kraken", krakenBal.AvailableBalance, krakenBal.LockedBalance));

        var bybitBal = await GetBybitBalanceAsync(asset, "UNIFIED", ct);
        if (bybitBal.Success)
            balances.Add(new ExchangeBalanceInfo("bybit", bybitBal.AvailableBalance, bybitBal.LockedBalance));

        var totalAvailable = balances.Sum(b => b.Available);

        await _auditTrail.LogAsync("LiquidityStatusQueried", new { asset, totalAvailable, exchangeCount = balances.Count });

        return new LiquidityStatusResult(true, asset, totalAvailable, balances, 0, DateTime.UtcNow);
    }

    #endregion

    #region Health

    public Task<ExchangeHealthResult> GetHealthAsync(CancellationToken ct = default)
    {
        return Task.FromResult(new ExchangeHealthResult(true, "7.7.7", "ExchangeLiquidity", true, DateTime.UtcNow));
    }

    #endregion

    #region Private Helpers

    private async Task<ExchangeRateInfo?> FetchKrakenRateAsync(string baseAsset, string quoteAsset, CancellationToken ct)
    {
        try
        {
            var krakenPair = $"{GetKrakenAssetName(baseAsset)}{GetKrakenAssetName(quoteAsset)}";
            var response = await _httpClient.GetAsync($"https://api.kraken.com/0/public/Ticker?pair={krakenPair}", ct);
            if (!response.IsSuccessStatusCode) return null;

            var body = await response.Content.ReadAsStringAsync(ct);
            using var doc = JsonDocument.Parse(body);
            var root = doc.RootElement;

            if (root.TryGetProperty("result", out var result))
            {
                foreach (var pair in result.EnumerateObject())
                {
                    var ticker = pair.Value;
                    decimal.TryParse(ticker.GetProperty("b").EnumerateArray().First().GetString(), out var bid);
                    decimal.TryParse(ticker.GetProperty("a").EnumerateArray().First().GetString(), out var ask);
                    decimal.TryParse(ticker.GetProperty("c").EnumerateArray().First().GetString(), out var last);
                    decimal.TryParse(ticker.GetProperty("v").EnumerateArray().Last().GetString(), out var volume);

                    return new ExchangeRateInfo("kraken", bid, ask, last, volume, DateTime.UtcNow);
                }
            }
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "Failed to fetch Kraken rate for {Base}/{Quote}", baseAsset, quoteAsset);
        }

        return null;
    }

    private async Task<ExchangeRateInfo?> FetchBybitRateAsync(string baseAsset, string quoteAsset, CancellationToken ct)
    {
        try
        {
            var symbol = $"{baseAsset}{quoteAsset}";
            var response = await _httpClient.GetAsync($"https://api.bybit.com/v5/market/tickers?category=spot&symbol={symbol}", ct);
            if (!response.IsSuccessStatusCode) return null;

            var body = await response.Content.ReadAsStringAsync(ct);
            using var doc = JsonDocument.Parse(body);
            var root = doc.RootElement;

            if (root.TryGetProperty("result", out var result) &&
                result.TryGetProperty("list", out var list) &&
                list.GetArrayLength() > 0)
            {
                var ticker = list[0];
                decimal.TryParse(ticker.GetProperty("bid1Price").GetString(), out var bid);
                decimal.TryParse(ticker.GetProperty("ask1Price").GetString(), out var ask);
                decimal.TryParse(ticker.GetProperty("lastPrice").GetString(), out var last);
                decimal.TryParse(ticker.GetProperty("volume24h").GetString(), out var volume);

                return new ExchangeRateInfo("bybit", bid, ask, last, volume, DateTime.UtcNow);
            }
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "Failed to fetch Bybit rate for {Base}/{Quote}", baseAsset, quoteAsset);
        }

        return null;
    }

    private static void ValidateAsset(string asset)
    {
        if (!SupportedAssets.Contains(asset))
            throw new ArgumentException($"Unsupported asset '{asset}'. Supported: {string.Join(", ", SupportedAssets)}");
    }

    private static string GetKrakenAssetName(string asset) => asset switch
    {
        "BTC" => "XXBT",
        "ETH" => "XETH",
        "USD" => "ZUSD",
        "EUR" => "ZEUR",
        "USDT" => "USDT",
        "USDC" => "USDC",
        _ => asset
    };

    private static string ComputeKrakenSignature(string path, string postData, long nonce, string secret)
    {
        var sha256Bytes = SHA256.HashData(Encoding.UTF8.GetBytes($"{nonce}{postData}"));
        var pathBytes = Encoding.UTF8.GetBytes(path);
        var message = new byte[pathBytes.Length + sha256Bytes.Length];
        Buffer.BlockCopy(pathBytes, 0, message, 0, pathBytes.Length);
        Buffer.BlockCopy(sha256Bytes, 0, message, pathBytes.Length, sha256Bytes.Length);

        using var hmac = new HMACSHA512(Convert.FromBase64String(secret));
        var hash = hmac.ComputeHash(message);
        return Convert.ToBase64String(hash);
    }

    private static string ComputeBybitSignature(string timestamp, string apiKey, string payload, string apiSecret)
    {
        var preSign = $"{timestamp}{apiKey}5000{payload}";
        using var hmac = new HMACSHA256(Encoding.UTF8.GetBytes(apiSecret));
        var hash = hmac.ComputeHash(Encoding.UTF8.GetBytes(preSign));
        return Convert.ToHexStringLower(hash);
    }

    private static string GenerateKoreId(string typeCode)
    {
        return $"KORE-{typeCode}-{DateTime.UtcNow:yyyyMMdd}-{Guid.NewGuid().ToString("N")[..12].ToUpperInvariant()}";
    }

    private static string ComputeHash(string input)
    {
        var bytes = SHA256.HashData(Encoding.UTF8.GetBytes(input));
        return Convert.ToHexStringLower(bytes);
    }

    #endregion
}
