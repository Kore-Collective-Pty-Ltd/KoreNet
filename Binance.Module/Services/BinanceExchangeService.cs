using Common.Fabric.Audit;
using Common.Fabric.Logging;
using Grpc.Net.Client;
using System.Net.Http.Json;
using System.Security.Cryptography;
using System.Text;

namespace Binance.Module.Services;

public class BinanceExchangeService : IBinanceExchangeService, IDisposable
{
    private readonly ILogger<BinanceExchangeService> _logger;
    private readonly IAuditTrail _auditTrail;
    private readonly IStructuredLogger _structuredLogger;
    private readonly IConfiguration _configuration;
    private readonly HttpClient _httpClient;
    private readonly string _fabricApiEndpoint;
    private readonly string _koreChainEndpoint;
    private readonly GrpcChannel? _grpcChannel;

    public BinanceExchangeService(ILogger<BinanceExchangeService> logger, IAuditTrail auditTrail, IStructuredLogger structuredLogger,
        IConfiguration configuration, IHttpClientFactory httpClientFactory)
    {
        _logger = logger; _auditTrail = auditTrail; _structuredLogger = structuredLogger;
        _configuration = configuration; _httpClient = httpClientFactory.CreateClient("BinanceExchangeService");
        _fabricApiEndpoint = configuration["FabricData:ApiEndpoint"] ?? Environment.GetEnvironmentVariable("FABRIC_DATA_API_ENDPOINT") ?? "https://fabric.korenet.cloud/api/v1";
        _koreChainEndpoint = configuration["KoreChain:ApiEndpoint"] ?? Environment.GetEnvironmentVariable("KORECHAIN_API_ENDPOINT") ?? "https://api.korenet.cloud/api/v1/korechain";
        var grpcEndpoint = configuration["FabricData:GrpcEndpoint"] ?? Environment.GetEnvironmentVariable("FABRIC_DATA_GRPC_ENDPOINT") ?? "https://fabric.korenet.cloud:443";
        _grpcChannel = GrpcChannel.ForAddress(grpcEndpoint, new GrpcChannelOptions { HttpHandler = new SocketsHttpHandler { EnableMultipleHttp2Connections = true }, DisposeHttpClient = true, MaxReceiveMessageSize = 50 * 1024 * 1024 });
    }

    private string GetExchangeEndpoint() => _configuration["Binance:ApiEndpoint"]
        ?? Environment.GetEnvironmentVariable("BINANCE_API_ENDPOINT")
        ?? "https://api.korenet.cloud/api/v1/exchange/binance";

    public async Task<ExchangeResult> PlaceOrderAsync(OrderRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("Binance: Placing {Side} {OrderType} order for {Quantity} {TradingPair}", request.Side, request.OrderType, request.Quantity, request.TradingPair);
        var orderId = GenerateKoreId("ORD"); await AddLickAuthHeaders(_httpClient);
        var payload = new { operation = "place_order", order_id = orderId, trading_pair = request.TradingPair, side = request.Side, order_type = request.OrderType, quantity = request.Quantity, price = request.Price, client_order_id = request.ClientOrderId, lick_signature = request.LickSignature };
        var response = await _httpClient.PostAsJsonAsync($"{GetExchangeEndpoint()}/orders", payload, ct);
        response.EnsureSuccessStatusCode();
        var result = await response.Content.ReadFromJsonAsync<Dictionary<string, object>>(cancellationToken: ct);
        var persistPayload = new { entity_type = "binance_order", entity_id = orderId, data = new { order_id = orderId, trading_pair = request.TradingPair, side = request.Side, order_type = request.OrderType, quantity = request.Quantity, price = request.Price, status = "New", created_at = DateTime.UtcNow.ToString("O") } };
        await _httpClient.PostAsJsonAsync($"{_fabricApiEndpoint}/entities", persistPayload, ct);
        await _auditTrail.LogAsync("Binance.Order.Placed", new { orderId, request.TradingPair, request.Side, request.OrderType, request.Quantity });
        return new ExchangeResult(true, orderId, "New", orderId, result?.GetValueOrDefault("transaction_hash")?.ToString(), DateTime.UtcNow, null);
    }

    public async Task<ExchangeResult> CancelOrderAsync(string orderId, string tradingPair, CancellationToken ct = default)
    {
        await AddLickAuthHeaders(_httpClient);
        var payload = new { operation = "cancel_order", order_id = orderId, trading_pair = tradingPair };
        var response = await _httpClient.PostAsJsonAsync($"{GetExchangeEndpoint()}/orders/cancel", payload, ct);
        response.EnsureSuccessStatusCode();
        await _auditTrail.LogAsync("Binance.Order.Cancelled", new { orderId, tradingPair });
        return new ExchangeResult(true, orderId, "Cancelled", orderId, null, DateTime.UtcNow, null);
    }

    public async Task<OrderInfo?> GetOrderAsync(string orderId, CancellationToken ct = default)
    {
        await AddLickAuthHeaders(_httpClient);
        var response = await _httpClient.GetAsync($"{GetExchangeEndpoint()}/orders/{orderId}", ct);
        if (!response.IsSuccessStatusCode) return null;
        var data = await response.Content.ReadFromJsonAsync<Dictionary<string, object>>(cancellationToken: ct);
        if (data == null) return null;
        return new OrderInfo(orderId, data.GetValueOrDefault("trading_pair")?.ToString() ?? "", data.GetValueOrDefault("side")?.ToString() ?? "", data.GetValueOrDefault("order_type")?.ToString() ?? "", decimal.TryParse(data.GetValueOrDefault("quantity")?.ToString(), out var q) ? q : 0, null, 0, data.GetValueOrDefault("status")?.ToString() ?? "", DateTime.UtcNow);
    }

    public async Task<List<OrderInfo>> GetOpenOrdersAsync(string? tradingPair, int limit = 100, CancellationToken ct = default)
    {
        await AddLickAuthHeaders(_httpClient);
        var url = $"{GetExchangeEndpoint()}/orders/open?limit={limit}";
        if (!string.IsNullOrEmpty(tradingPair)) url += $"&trading_pair={tradingPair}";
        var response = await _httpClient.GetAsync(url, ct);
        response.EnsureSuccessStatusCode();
        var results = await response.Content.ReadFromJsonAsync<List<Dictionary<string, object>>>(cancellationToken: ct) ?? new();
        return results.Select(d => new OrderInfo(d.GetValueOrDefault("order_id")?.ToString() ?? "", d.GetValueOrDefault("trading_pair")?.ToString() ?? "", d.GetValueOrDefault("side")?.ToString() ?? "", d.GetValueOrDefault("order_type")?.ToString() ?? "", 0, null, 0, "Open", DateTime.UtcNow)).ToList();
    }

    public async Task<List<TradeInfo>> GetTradeHistoryAsync(string tradingPair, DateTime? from, DateTime? to, int limit = 100, CancellationToken ct = default)
    {
        await AddLickAuthHeaders(_httpClient);
        var response = await _httpClient.GetAsync($"{GetExchangeEndpoint()}/trades?trading_pair={tradingPair}&limit={limit}", ct);
        response.EnsureSuccessStatusCode();
        var results = await response.Content.ReadFromJsonAsync<List<Dictionary<string, object>>>(cancellationToken: ct) ?? new();
        return results.Select(d => new TradeInfo(d.GetValueOrDefault("trade_id")?.ToString() ?? "", d.GetValueOrDefault("order_id")?.ToString() ?? "", tradingPair, d.GetValueOrDefault("side")?.ToString() ?? "", 0, 0, 0, "", DateTime.UtcNow)).ToList();
    }

    public async Task<TickerInfo> GetTickerAsync(string tradingPair, CancellationToken ct = default)
    {
        await AddLickAuthHeaders(_httpClient);
        var response = await _httpClient.GetAsync($"{GetExchangeEndpoint()}/ticker/{tradingPair}", ct);
        response.EnsureSuccessStatusCode();
        var data = await response.Content.ReadFromJsonAsync<Dictionary<string, object>>(cancellationToken: ct);
        return new TickerInfo(tradingPair, decimal.TryParse(data?.GetValueOrDefault("last_price")?.ToString(), out var lp) ? lp : 0, 0, 0, 0, 0, 0, 0, DateTime.UtcNow);
    }

    public async Task<OrderBookInfo> GetOrderBookAsync(string tradingPair, int depth = 20, CancellationToken ct = default)
    {
        await AddLickAuthHeaders(_httpClient);
        var response = await _httpClient.GetAsync($"{GetExchangeEndpoint()}/orderbook/{tradingPair}?depth={depth}", ct);
        response.EnsureSuccessStatusCode();
        return new OrderBookInfo(tradingPair, new List<PriceLevel>(), new List<PriceLevel>(), DateTime.UtcNow);
    }

    public async Task<List<BalanceInfo>> GetBalancesAsync(CancellationToken ct = default)
    {
        await AddLickAuthHeaders(_httpClient);
        var response = await _httpClient.GetAsync($"{GetExchangeEndpoint()}/balances", ct);
        response.EnsureSuccessStatusCode();
        var results = await response.Content.ReadFromJsonAsync<List<Dictionary<string, object>>>(cancellationToken: ct) ?? new();
        return results.Select(d => new BalanceInfo(d.GetValueOrDefault("currency")?.ToString() ?? "", decimal.TryParse(d.GetValueOrDefault("available")?.ToString(), out var a) ? a : 0, 0, 0)).ToList();
    }

    public async Task<ExchangeResult> WithdrawAsync(WithdrawRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("Binance: Withdrawing {Amount} {Currency} to {Dest}", request.Amount, request.Currency, request.DestinationAddress);
        var withdrawId = GenerateKoreId("WD"); await AddLickAuthHeaders(_httpClient);
        var payload = new { operation = "withdraw", withdraw_id = withdrawId, currency = request.Currency, amount = request.Amount, destination_address = request.DestinationAddress, network = request.Network, lick_signature = request.LickSignature };
        var response = await _httpClient.PostAsJsonAsync($"{GetExchangeEndpoint()}/withdrawals", payload, ct);
        response.EnsureSuccessStatusCode();
        await _auditTrail.LogAsync("Binance.Withdrawal", new { withdrawId, request.Currency, request.Amount, request.DestinationAddress });
        return new ExchangeResult(true, withdrawId, "Pending", null, null, DateTime.UtcNow, null);
    }

    public async Task<List<DepositInfo>> GetDepositsAsync(string? currency, int limit = 100, CancellationToken ct = default)
    {
        await AddLickAuthHeaders(_httpClient);
        var url = $"{GetExchangeEndpoint()}/deposits?limit={limit}";
        if (!string.IsNullOrEmpty(currency)) url += $"&currency={currency}";
        var response = await _httpClient.GetAsync(url, ct);
        response.EnsureSuccessStatusCode();
        var results = await response.Content.ReadFromJsonAsync<List<Dictionary<string, object>>>(cancellationToken: ct) ?? new();
        return results.Select(d => new DepositInfo(d.GetValueOrDefault("deposit_id")?.ToString() ?? "", d.GetValueOrDefault("currency")?.ToString() ?? "", 0, "", "", "Completed", null, DateTime.UtcNow)).ToList();
    }

    public async Task<ExchangeResult> TransferBetweenAccountsAsync(string currency, decimal amount, string fromAccount, string toAccount, CancellationToken ct = default)
    {
        await AddLickAuthHeaders(_httpClient);
        var payload = new { operation = "internal_transfer", currency, amount, from_account = fromAccount, to_account = toAccount };
        var response = await _httpClient.PostAsJsonAsync($"{GetExchangeEndpoint()}/transfer", payload, ct);
        response.EnsureSuccessStatusCode();
        await _auditTrail.LogAsync("Binance.InternalTransfer", new { currency, amount, fromAccount, toAccount });
        return new ExchangeResult(true, GenerateKoreId("XFER"), "Completed", null, null, DateTime.UtcNow, null);
    }

    public Task<bool> GetHealthAsync() => global::Common.Fabric.Health.FabricDataReadinessProbe.ProbeAsync(_httpClient, _fabricApiEndpoint, _logger);

    private string GenerateKoreId(string prefix) => $"{prefix}-{DateTime.UtcNow:yyyyMMddHHmmssffff}-{GenerateSecureHex(8)}";
    private static string GenerateSecureHex(int len) { var b = new byte[len / 2 + 1]; using var rng = RandomNumberGenerator.Create(); rng.GetBytes(b); return Convert.ToHexString(b)[..len].ToLowerInvariant(); }
    private string ComputeLickSignature(string msg) { var s = _configuration["LICK:HmacSecret"] ?? Environment.GetEnvironmentVariable("KORE_LICK_HMAC_KEY") ?? throw new InvalidOperationException("LICK HMAC secret not configured. Set LICK:HmacSecret in configuration or KORE_LICK_HMAC_KEY environment variable."); using var h = new HMACSHA256(Encoding.UTF8.GetBytes(s)); return Convert.ToHexString(h.ComputeHash(Encoding.UTF8.GetBytes(msg))).ToLowerInvariant(); }
    private static string ComputeSha256Hash(string rawData) { var bytes = SHA256.HashData(Encoding.UTF8.GetBytes(rawData)); return Convert.ToHexString(bytes).ToLowerInvariant(); }
    private Task AddLickAuthHeaders(HttpClient c) { var ts = DateTimeOffset.UtcNow.ToUnixTimeSeconds().ToString(); var sig = ComputeLickSignature($"\n{ts}"); c.DefaultRequestHeaders.Remove("x-lick-ts"); c.DefaultRequestHeaders.Remove("x-lick-sig"); c.DefaultRequestHeaders.Remove("x-sentinel-trace"); c.DefaultRequestHeaders.Add("x-lick-ts", ts); c.DefaultRequestHeaders.Add("x-lick-sig", sig); c.DefaultRequestHeaders.Add("x-sentinel-trace", $"BINANCE-{DateTime.UtcNow:yyyyMMddHHmmssffff}"); return Task.CompletedTask; }
    public void Dispose() => _grpcChannel?.Dispose();
}
