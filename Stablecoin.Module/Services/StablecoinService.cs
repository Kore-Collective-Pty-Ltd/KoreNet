using Common.Fabric.Audit;
using Common.Fabric.Logging;
using Microsoft.Extensions.Logging;
using System.Security.Cryptography;

namespace Stablecoin.Module.Services;

public class StablecoinModuleService : IStablecoinService
{
    private readonly ILogger<StablecoinModuleService> _logger;
    private readonly IAuditTrail _auditTrail;
    private readonly IStructuredLogger _structuredLogger;
    private readonly IHttpClientFactory _httpClientFactory;

    public StablecoinModuleService(
        ILogger<StablecoinModuleService> logger,
        IAuditTrail auditTrail,
        IStructuredLogger structuredLogger,
        IHttpClientFactory httpClientFactory)
    {
        _logger = logger;
        _auditTrail = auditTrail;
        _structuredLogger = structuredLogger;
        _httpClientFactory = httpClientFactory;
    }

    public async Task<HealthCheckResult> GetHealthAsync()
    {
        var endpoint = Environment.GetEnvironmentVariable("STABLECOIN_API_ENDPOINT");
        if (string.IsNullOrWhiteSpace(endpoint))
        {
            _logger.LogError("Stablecoin health check failing closed: STABLECOIN_API_ENDPOINT not configured");
            return new HealthCheckResult(false, "unconfigured", DateTime.UtcNow, Array.Empty<string>(), 0);
        }

        var client = _httpClientFactory.CreateClient("StablecoinBlockchain");
        var httpResponse = await client.GetAsync($"{endpoint}/api/v1/health");
        if (!httpResponse.IsSuccessStatusCode)
        {
            _logger.LogError("Stablecoin health check failed HTTP {Status}", httpResponse.StatusCode);
            return new HealthCheckResult(false, "unknown", DateTime.UtcNow, Array.Empty<string>(), 0);
        }

        var responseJson = await httpResponse.Content.ReadAsStringAsync();
        using var doc = System.Text.Json.JsonDocument.Parse(responseJson);
        var root = doc.RootElement;
        var healthy = root.TryGetProperty("healthy", out var hEl) ? hEl.GetBoolean()
            : root.TryGetProperty("isHealthy", out var ihEl) && ihEl.GetBoolean();
        var version = root.TryGetProperty("version", out var vEl) ? vEl.GetString() ?? "unknown" : "unknown";
        var activeWallets = root.TryGetProperty("activeWallets", out var awEl) && awEl.TryGetInt32(out var aw) ? aw : 0;
        return new HealthCheckResult(healthy, version, DateTime.UtcNow, new[] { "USDC", "USDT", "DAI", "KUSD" }, activeWallets);
    }

    // ----------------- Real backing-store reads -----------------
    // All stablecoin metadata/history/reserve reads go through the configured
    // STABLECOIN_API_ENDPOINT (same backing store as balances/transfers).
    // When the endpoint is not configured the service fails closed — no
    // hardcoded token lists, supplies, reserves or histories are returned.

    private string RequireStablecoinEndpoint()
        => Environment.GetEnvironmentVariable("STABLECOIN_API_ENDPOINT")
            ?? throw new InvalidOperationException("PRODUCTION ENFORCEMENT: STABLECOIN_API_ENDPOINT must be configured for real stablecoin data queries.");

    private async Task<System.Text.Json.JsonElement> GetApiJsonAsync(string path)
    {
        var endpoint = RequireStablecoinEndpoint();
        var client = _httpClientFactory.CreateClient("StablecoinBlockchain");
        var response = await client.GetAsync($"{endpoint}{path}");
        if (!response.IsSuccessStatusCode)
        {
            var body = await response.Content.ReadAsStringAsync();
            throw new InvalidOperationException($"Stablecoin API GET {path} failed HTTP {(int)response.StatusCode}: {body}");
        }
        var json = await response.Content.ReadAsStringAsync();
        using var doc = System.Text.Json.JsonDocument.Parse(json);
        return doc.RootElement.Clone();
    }

    private static string? GetString(System.Text.Json.JsonElement el, string name)
        => el.ValueKind == System.Text.Json.JsonValueKind.Object && el.TryGetProperty(name, out var p) && p.ValueKind == System.Text.Json.JsonValueKind.String
            ? p.GetString() : null;

    private static decimal GetDecimal(System.Text.Json.JsonElement el, string name, decimal fallback = 0m)
        => el.ValueKind == System.Text.Json.JsonValueKind.Object && el.TryGetProperty(name, out var p)
            && (p.ValueKind == System.Text.Json.JsonValueKind.Number ? p.TryGetDecimal(out var d) : p.ValueKind == System.Text.Json.JsonValueKind.String && decimal.TryParse(p.GetString(), out d))
            ? d : fallback;

    private static bool GetBool(System.Text.Json.JsonElement el, string name, bool fallback = false)
        => el.ValueKind == System.Text.Json.JsonValueKind.Object && el.TryGetProperty(name, out var p) && p.ValueKind == System.Text.Json.JsonValueKind.True
            ? true : el.ValueKind == System.Text.Json.JsonValueKind.Object && el.TryGetProperty(name, out var p2) && p2.ValueKind == System.Text.Json.JsonValueKind.False
            ? false : fallback;

    private static DateTime GetDateTime(System.Text.Json.JsonElement el, string name)
        => el.ValueKind == System.Text.Json.JsonValueKind.Object && el.TryGetProperty(name, out var p) && p.TryGetDateTime(out var dt) ? dt : DateTime.UtcNow;

    private static IEnumerable<string> GetStringArray(System.Text.Json.JsonElement el, string name)
    {
        if (el.ValueKind == System.Text.Json.JsonValueKind.Object && el.TryGetProperty(name, out var p) && p.ValueKind == System.Text.Json.JsonValueKind.Array)
        {
            foreach (var item in p.EnumerateArray())
            {
                if (item.ValueKind == System.Text.Json.JsonValueKind.String && item.GetString() is { } s) yield return s;
            }
        }
    }

    private static StablecoinInfo ParseStablecoinInfo(System.Text.Json.JsonElement el)
        => new(
            GetString(el, "symbol") ?? "",
            GetString(el, "name") ?? "",
            GetString(el, "issuer") ?? "",
            GetString(el, "backingType") ?? "",
            GetStringArray(el, "supportedChains").ToArray(),
            GetDecimal(el, "totalSupply"),
            GetDecimal(el, "marketCap"),
            GetString(el, "contractAddress") ?? "",
            GetBool(el, "isRegulated"));

    // Stablecoin Information
    public async Task<StablecoinInfo> GetStablecoinInfoAsync(string symbol)
    {
        var root = await GetApiJsonAsync($"/api/v1/stablecoins/{Uri.EscapeDataString(symbol)}");
        await _auditTrail.LogAsync("Stablecoin.GetInfo", new { symbol });
        return ParseStablecoinInfo(root);
    }

    public async Task<IEnumerable<StablecoinInfo>> ListSupportedStablecoinsAsync()
    {
        var root = await GetApiJsonAsync("/api/v1/stablecoins");
        var list = new List<StablecoinInfo>();
        if (root.ValueKind == System.Text.Json.JsonValueKind.Array)
        {
            foreach (var el in root.EnumerateArray()) list.Add(ParseStablecoinInfo(el));
        }
        else if (root.ValueKind == System.Text.Json.JsonValueKind.Object
                 && root.TryGetProperty("stablecoins", out var arr) && arr.ValueKind == System.Text.Json.JsonValueKind.Array)
        {
            foreach (var el in arr.EnumerateArray()) list.Add(ParseStablecoinInfo(el));
        }
        await _auditTrail.LogAsync("Stablecoin.ListSupported", new { count = list.Count });
        return list;
    }

    // Balance Operations
    public async Task<StablecoinBalance> GetBalanceAsync(string walletId, string symbol)
    {
        var endpoint = Environment.GetEnvironmentVariable("STABLECOIN_API_ENDPOINT")
            ?? throw new InvalidOperationException("PRODUCTION ENFORCEMENT: STABLECOIN_API_ENDPOINT must be configured for real stablecoin balance queries.");

        var client = _httpClientFactory.CreateClient("StablecoinBlockchain");
        var httpResponse = await client.GetAsync($"{endpoint}/api/v1/wallets/{walletId}/balances/{symbol}");
        httpResponse.EnsureSuccessStatusCode();
        var responseJson = await httpResponse.Content.ReadAsStringAsync();
        using var doc = System.Text.Json.JsonDocument.Parse(responseJson);
        var root = doc.RootElement;
        await _auditTrail.LogAsync("Stablecoin.GetBalance", new { walletId, symbol });
        return new StablecoinBalance(
            symbol,
            walletId,
            root.TryGetProperty("available", out var av) ? av.GetDecimal() : 0m,
            root.TryGetProperty("locked", out var lk) ? lk.GetDecimal() : 0m,
            root.TryGetProperty("staked", out var stk) ? stk.GetDecimal() : 0m,
            root.TryGetProperty("total", out var tot) ? tot.GetDecimal() : 0m,
            root.TryGetProperty("chain", out var ch) ? ch.GetString() ?? "" : "");
    }

    public async Task<IEnumerable<StablecoinBalance>> GetAllBalancesAsync(string walletId)
    {
        var endpoint = Environment.GetEnvironmentVariable("STABLECOIN_API_ENDPOINT")
            ?? throw new InvalidOperationException("PRODUCTION ENFORCEMENT: STABLECOIN_API_ENDPOINT must be configured for real stablecoin balance queries.");

        var client = _httpClientFactory.CreateClient("StablecoinBlockchain");
        var httpResponse = await client.GetAsync($"{endpoint}/api/v1/wallets/{walletId}/balances");
        httpResponse.EnsureSuccessStatusCode();
        var responseJson = await httpResponse.Content.ReadAsStringAsync();
        using var doc = System.Text.Json.JsonDocument.Parse(responseJson);
        var balances = new List<StablecoinBalance>();
        if (doc.RootElement.ValueKind == System.Text.Json.JsonValueKind.Array)
        {
            foreach (var el in doc.RootElement.EnumerateArray())
            {
                balances.Add(new StablecoinBalance(
                    el.TryGetProperty("symbol", out var sy) ? sy.GetString() ?? "" : "",
                    walletId,
                    el.TryGetProperty("available", out var av) ? av.GetDecimal() : 0m,
                    el.TryGetProperty("locked", out var lk) ? lk.GetDecimal() : 0m,
                    el.TryGetProperty("staked", out var stk) ? stk.GetDecimal() : 0m,
                    el.TryGetProperty("total", out var tot) ? tot.GetDecimal() : 0m,
                    el.TryGetProperty("chain", out var ch) ? ch.GetString() ?? "" : ""));
            }
        }
        await _auditTrail.LogAsync("Stablecoin.GetAllBalances", new { walletId });
        return balances;
    }

    // Transfer Operations
    public async Task<TransferResult> TransferAsync(TransferRequest request)
    {
        _logger.LogInformation("PRODUCTION: Executing stablecoin transfer {Symbol} amount {Amount}", request.Symbol, request.Amount);
        
        var blockchainEndpoint = Environment.GetEnvironmentVariable("STABLECOIN_API_ENDPOINT")
            ?? throw new InvalidOperationException("PRODUCTION ENFORCEMENT: STABLECOIN_API_ENDPOINT must be configured for real blockchain transfers.");
        
        var client = _httpClientFactory.CreateClient("StablecoinBlockchain");
        var transferPayload = new
        {
            symbol = request.Symbol,
            amount = request.Amount,
            fromWallet = request.FromWalletId,
            toAddress = request.ToAddress,
            timestamp = DateTime.UtcNow
        };
        
        var httpResponse = await client.PostAsJsonAsync($"{blockchainEndpoint}/api/v1/transfers", transferPayload);
        httpResponse.EnsureSuccessStatusCode();
        var responseJson = await httpResponse.Content.ReadAsStringAsync();
        using var doc = System.Text.Json.JsonDocument.Parse(responseJson);
        var txId = doc.RootElement.GetProperty("txId").GetString() ?? throw new InvalidOperationException("Blockchain API did not return txId");
        var txHash = doc.RootElement.GetProperty("txHash").GetString() ?? throw new InvalidOperationException("Blockchain API did not return txHash");
        var fee = doc.RootElement.TryGetProperty("fee", out var feeEl) ? feeEl.GetDecimal() : 0.001m;
        var status = doc.RootElement.TryGetProperty("status", out var statusEl) ? statusEl.GetString() ?? "pending" : "pending";
        
        await _auditTrail.LogAsync("Stablecoin.Transfer", new 
        { 
            txId,
            txHash,
            request.Symbol, 
            request.Amount,
            request.FromWalletId,
            request.ToAddress,
            blockchainEndpoint,
            timestamp = DateTime.UtcNow
        });
        
        return new TransferResult(
            Success: true, 
            TxId: txId, 
            TxHash: txHash, 
            Fee: fee, 
            Status: status, 
            Timestamp: DateTime.UtcNow, 
            ErrorMessage: null);
    }

    public async Task<TransferResult> TransferBatchAsync(BatchTransferRequest request)
    {
        _logger.LogInformation("PRODUCTION: Executing batch stablecoin transfer to {Count} destinations", request.Destinations.Count());
        
        var blockchainEndpoint = Environment.GetEnvironmentVariable("STABLECOIN_API_ENDPOINT")
            ?? throw new InvalidOperationException("PRODUCTION ENFORCEMENT: STABLECOIN_API_ENDPOINT must be configured for real blockchain transfers.");
        
        var client = _httpClientFactory.CreateClient("StablecoinBlockchain");
        var batchPayload = new
        {
            destinations = request.Destinations,
            timestamp = DateTime.UtcNow
        };
        
        var httpResponse = await client.PostAsJsonAsync($"{blockchainEndpoint}/api/v1/transfers/batch", batchPayload);
        httpResponse.EnsureSuccessStatusCode();
        var responseJson = await httpResponse.Content.ReadAsStringAsync();
        using var doc = System.Text.Json.JsonDocument.Parse(responseJson);
        var txId = doc.RootElement.GetProperty("txId").GetString() ?? throw new InvalidOperationException("Blockchain API did not return txId");
        var txHash = doc.RootElement.GetProperty("txHash").GetString() ?? throw new InvalidOperationException("Blockchain API did not return txHash");
        var fee = doc.RootElement.TryGetProperty("fee", out var feeEl) ? feeEl.GetDecimal() : 0.002m;
        
        var totalAmount = request.Destinations.Sum(d => d.Amount);
        await _auditTrail.LogAsync("Stablecoin.BatchTransfer", new 
        { 
            txId,
            txHash,
            destinationCount = request.Destinations.Count(),
            totalAmount,
            timestamp = DateTime.UtcNow
        });
        
        return new TransferResult(
            Success: true, 
            TxId: txId, 
            TxHash: txHash, 
            Fee: fee, 
            Status: "confirmed", 
            Timestamp: DateTime.UtcNow, 
            ErrorMessage: null);
    }

    public async Task<TransactionInfo> GetTransactionAsync(string txId)
    {
        _logger.LogInformation("PRODUCTION: Getting transaction {TxId}", txId);
        
        var blockchainEndpoint = Environment.GetEnvironmentVariable("STABLECOIN_API_ENDPOINT")
            ?? throw new InvalidOperationException("PRODUCTION ENFORCEMENT: STABLECOIN_API_ENDPOINT must be configured.");
        
        var client = _httpClientFactory.CreateClient("StablecoinBlockchain");
        var httpResponse = await client.GetAsync($"{blockchainEndpoint}/api/v1/transactions/{txId}");
        httpResponse.EnsureSuccessStatusCode();
        var responseJson = await httpResponse.Content.ReadAsStringAsync();
        using var doc = System.Text.Json.JsonDocument.Parse(responseJson);
        var root = doc.RootElement;
        
        await _auditTrail.LogAsync("Stablecoin.GetTransaction", new { txId, timestamp = DateTime.UtcNow });
        
        return new TransactionInfo(
            txId,
            root.GetProperty("txHash").GetString() ?? "",
            root.GetProperty("fromAddress").GetString() ?? "",
            root.GetProperty("toAddress").GetString() ?? "",
            root.GetProperty("symbol").GetString() ?? "",
            root.TryGetProperty("amount", out var amt) ? amt.GetDecimal() : 0m,
            root.TryGetProperty("fee", out var fe) ? fe.GetDecimal() : 0m,
            root.TryGetProperty("chain", out var ch) ? ch.GetString() ?? "" : "",
            root.TryGetProperty("status", out var st) ? st.GetString() ?? "" : "",
            root.TryGetProperty("confirmations", out var conf) ? conf.GetInt32() : 0,
            DateTime.UtcNow);
    }

    public async Task<IEnumerable<TransactionInfo>> GetTransactionHistoryAsync(string walletId, TransactionQueryRequest query)
    {
        var endpoint = Environment.GetEnvironmentVariable("STABLECOIN_API_ENDPOINT")
            ?? throw new InvalidOperationException("PRODUCTION ENFORCEMENT: STABLECOIN_API_ENDPOINT must be configured for real transaction history.");

        var client = _httpClientFactory.CreateClient("StablecoinBlockchain");
        var httpResponse = await client.GetAsync($"{endpoint}/api/v1/wallets/{walletId}/transactions");
        httpResponse.EnsureSuccessStatusCode();
        var responseJson = await httpResponse.Content.ReadAsStringAsync();
        using var doc = System.Text.Json.JsonDocument.Parse(responseJson);
        var history = new List<TransactionInfo>();
        if (doc.RootElement.ValueKind == System.Text.Json.JsonValueKind.Array)
        {
            foreach (var el in doc.RootElement.EnumerateArray())
            {
                history.Add(new TransactionInfo(
                    el.TryGetProperty("txId", out var ti) ? ti.GetString() ?? "" : "",
                    el.TryGetProperty("txHash", out var th) ? th.GetString() ?? "" : "",
                    el.TryGetProperty("fromAddress", out var fa) ? fa.GetString() ?? "" : "",
                    el.TryGetProperty("toAddress", out var ta) ? ta.GetString() ?? "" : "",
                    el.TryGetProperty("symbol", out var sy) ? sy.GetString() ?? "" : "",
                    el.TryGetProperty("amount", out var am) ? am.GetDecimal() : 0m,
                    el.TryGetProperty("fee", out var fe) ? fe.GetDecimal() : 0m,
                    el.TryGetProperty("chain", out var ch) ? ch.GetString() ?? "" : "",
                    el.TryGetProperty("status", out var st) ? st.GetString() ?? "" : "",
                    el.TryGetProperty("confirmations", out var cf) && cf.TryGetInt32(out var cfi) ? cfi : 0,
                    el.TryGetProperty("timestamp", out var ts) && ts.TryGetDateTime(out var tsd) ? tsd : DateTime.UtcNow));
            }
        }
        await _auditTrail.LogAsync("Stablecoin.GetHistory", new { walletId });
        return history;
    }

    // Mint/Burn Operations
    public async Task<MintResult> MintAsync(MintRequest request)
    {
        var endpoint = Environment.GetEnvironmentVariable("STABLECOIN_API_ENDPOINT");
        if (string.IsNullOrWhiteSpace(endpoint))
        {
            _logger.LogError("Stablecoin mint blocked: STABLECOIN_API_ENDPOINT not configured");
            return new MintResult(false, null, request.Amount, "PRODUCTION ENFORCEMENT: STABLECOIN_API_ENDPOINT must be configured for real mint operations.");
        }

        var client = _httpClientFactory.CreateClient("StablecoinBlockchain");
        var httpResponse = await client.PostAsJsonAsync($"{endpoint}/api/v1/mint", new { symbol = request.Symbol, amount = request.Amount, timestamp = DateTime.UtcNow });
        if (!httpResponse.IsSuccessStatusCode)
        {
            var err = await httpResponse.Content.ReadAsStringAsync();
            _logger.LogError("Stablecoin mint failed HTTP {Status}: {Body}", httpResponse.StatusCode, err);
            return new MintResult(false, null, request.Amount, $"Mint API error {(int)httpResponse.StatusCode}: {err}");
        }
        var responseJson = await httpResponse.Content.ReadAsStringAsync();
        using var doc = System.Text.Json.JsonDocument.Parse(responseJson);
        var root = doc.RootElement;
        var txId = root.TryGetProperty("txId", out var ti) ? ti.GetString()
            : root.TryGetProperty("txHash", out var th) ? th.GetString() : null;
        if (string.IsNullOrWhiteSpace(txId))
        {
            _logger.LogError("Stablecoin mint response missing on-chain txId/txHash");
            return new MintResult(false, null, request.Amount, "Mint API response missing on-chain txId/txHash.");
        }
        await _structuredLogger.LogInformationAsync("Stablecoin.Mint", new { request.Symbol, request.Amount });
        await _auditTrail.LogAsync("Stablecoin.Mint", new { txId, request.Symbol, request.Amount });
        return new MintResult(true, txId, request.Amount, null);
    }

    public async Task<BurnResult> BurnAsync(BurnRequest request)
    {
        var endpoint = Environment.GetEnvironmentVariable("STABLECOIN_API_ENDPOINT");
        if (string.IsNullOrWhiteSpace(endpoint))
        {
            _logger.LogError("Stablecoin burn blocked: STABLECOIN_API_ENDPOINT not configured");
            return new BurnResult(false, null, request.Amount, "PRODUCTION ENFORCEMENT: STABLECOIN_API_ENDPOINT must be configured for real burn operations.");
        }

        var client = _httpClientFactory.CreateClient("StablecoinBlockchain");
        var httpResponse = await client.PostAsJsonAsync($"{endpoint}/api/v1/burn", new { symbol = request.Symbol, amount = request.Amount, timestamp = DateTime.UtcNow });
        if (!httpResponse.IsSuccessStatusCode)
        {
            var err = await httpResponse.Content.ReadAsStringAsync();
            _logger.LogError("Stablecoin burn failed HTTP {Status}: {Body}", httpResponse.StatusCode, err);
            return new BurnResult(false, null, request.Amount, $"Burn API error {(int)httpResponse.StatusCode}: {err}");
        }
        var responseJson = await httpResponse.Content.ReadAsStringAsync();
        using var doc = System.Text.Json.JsonDocument.Parse(responseJson);
        var root = doc.RootElement;
        var txId = root.TryGetProperty("txId", out var ti) ? ti.GetString()
            : root.TryGetProperty("txHash", out var th) ? th.GetString() : null;
        if (string.IsNullOrWhiteSpace(txId))
        {
            _logger.LogError("Stablecoin burn response missing on-chain txId/txHash");
            return new BurnResult(false, null, request.Amount, "Burn API response missing on-chain txId/txHash.");
        }
        await _structuredLogger.LogInformationAsync("Stablecoin.Burn", new { request.Symbol, request.Amount });
        await _auditTrail.LogAsync("Stablecoin.Burn", new { txId, request.Symbol, request.Amount });
        return new BurnResult(true, txId, request.Amount, null);
    }

    public async Task<IEnumerable<MintBurnRecord>> GetMintBurnHistoryAsync(string symbol, DateTime? from = null, DateTime? to = null)
    {
        var query = $"/api/v1/mintburn?symbol={Uri.EscapeDataString(symbol)}"
            + (from.HasValue ? $"&from={from.Value:O}" : "")
            + (to.HasValue ? $"&to={to.Value:O}" : "");
        var root = await GetApiJsonAsync(query);
        var records = new List<MintBurnRecord>();
        var arr = root.ValueKind == System.Text.Json.JsonValueKind.Array ? root
            : root.ValueKind == System.Text.Json.JsonValueKind.Object && root.TryGetProperty("records", out var r) && r.ValueKind == System.Text.Json.JsonValueKind.Array ? r
            : (System.Text.Json.JsonElement?)null;
        if (arr.HasValue)
        {
            foreach (var el in arr.Value.EnumerateArray())
            {
                records.Add(new MintBurnRecord(
                    GetString(el, "txId") ?? GetString(el, "id") ?? "",
                    (GetString(el, "type") ?? "").ToLowerInvariant(),
                    GetString(el, "symbol") ?? symbol,
                    GetDecimal(el, "amount"),
                    GetString(el, "address") ?? "",
                    GetString(el, "chain") ?? "",
                    GetDateTime(el, "timestamp"),
                    GetString(el, "reference") ?? ""));
            }
        }
        await _auditTrail.LogAsync("Stablecoin.GetMintBurnHistory", new { symbol, count = records.Count });
        return records;
    }

    // Cross-Chain Operations
    public async Task<BridgeResult> BridgeAsync(BridgeRequest request)
    {
        _logger.LogInformation("PRODUCTION: Executing cross-chain bridge {Symbol} to {DestinationChain}", request.Symbol, request.DestinationChain);
        
        var koreBridgeEndpoint = Environment.GetEnvironmentVariable("KOREBRIDGE_ENDPOINT")
            ?? throw new InvalidOperationException("PRODUCTION ENFORCEMENT: KOREBRIDGE_ENDPOINT must be configured for real cross-chain bridge operations.");
        
        var client = _httpClientFactory.CreateClient("KoreBridge");
        var bridgePayload = new
        {
            symbol = request.Symbol,
            amount = request.Amount,
            sourceChain = request.SourceChain,
            destinationChain = request.DestinationChain,
            timestamp = DateTime.UtcNow
        };
        
        var httpResponse = await client.PostAsJsonAsync($"{koreBridgeEndpoint}/bridge", bridgePayload);
        httpResponse.EnsureSuccessStatusCode();
        var responseJson = await httpResponse.Content.ReadAsStringAsync();
        using var doc = System.Text.Json.JsonDocument.Parse(responseJson);
        var bridgeId = doc.RootElement.GetProperty("bridgeId").GetString() ?? throw new InvalidOperationException("Bridge API did not return bridgeId");
        var sourceTxId = doc.RootElement.GetProperty("sourceTxId").GetString() ?? throw new InvalidOperationException("Bridge API did not return sourceTxId");
        
        await _auditTrail.LogAsync("Stablecoin.Bridge", new 
        { 
            bridgeId,
            sourceTxId,
            request.Symbol, 
            request.Amount,
            request.SourceChain,
            request.DestinationChain,
            koreBridgeEndpoint,
            timestamp = DateTime.UtcNow
        });
        
        return new BridgeResult(
            Success: true, 
            BridgeId: bridgeId, 
            SourceTxId: sourceTxId, 
            Status: "pending", 
            EstimatedCompletion: DateTime.UtcNow.AddMinutes(15), 
            ErrorMessage: null);
    }

    public async Task<BridgeStatus> GetBridgeStatusAsync(string bridgeId)
    {
        var koreBridgeEndpoint = Environment.GetEnvironmentVariable("KOREBRIDGE_ENDPOINT")
            ?? throw new InvalidOperationException("PRODUCTION ENFORCEMENT: KOREBRIDGE_ENDPOINT must be configured for real bridge status queries.");

        var client = _httpClientFactory.CreateClient("KoreBridge");
        var httpResponse = await client.GetAsync($"{koreBridgeEndpoint}/bridge/{bridgeId}");
        httpResponse.EnsureSuccessStatusCode();
        var responseJson = await httpResponse.Content.ReadAsStringAsync();
        using var doc = System.Text.Json.JsonDocument.Parse(responseJson);
        var root = doc.RootElement;
        return new BridgeStatus(
            bridgeId,
            root.TryGetProperty("status", out var st) ? st.GetString() ?? "" : "",
            root.TryGetProperty("sourceTxId", out var so) ? so.GetString() : null,
            root.TryGetProperty("destinationTxId", out var de) ? de.GetString() : null,
            root.TryGetProperty("amount", out var am) ? am.GetDecimal() : 0m,
            root.TryGetProperty("sourceChain", out var sc) ? sc.GetString() ?? "" : "",
            root.TryGetProperty("destinationChain", out var dc) ? dc.GetString() ?? "" : "",
            root.TryGetProperty("initiatedAt", out var ia) && ia.TryGetDateTime(out var iad) ? iad : DateTime.UtcNow,
            root.TryGetProperty("completedAt", out var ca) && ca.TryGetDateTime(out var cad) ? cad : (DateTime?)null);
    }

    public async Task<IEnumerable<BridgeInfo>> GetSupportedBridgesAsync(string symbol)
    {
        var root = await GetApiJsonAsync($"/api/v1/bridges?symbol={Uri.EscapeDataString(symbol)}");
        var bridges = new List<BridgeInfo>();
        var arr = root.ValueKind == System.Text.Json.JsonValueKind.Array ? root
            : root.ValueKind == System.Text.Json.JsonValueKind.Object && root.TryGetProperty("bridges", out var b) && b.ValueKind == System.Text.Json.JsonValueKind.Array ? b
            : (System.Text.Json.JsonElement?)null;
        if (arr.HasValue)
        {
            foreach (var el in arr.Value.EnumerateArray())
            {
                var min = GetDecimal(el, "minAmount");
                var max = GetDecimal(el, "maxAmount");
                var fee = GetDecimal(el, "fee");
                var minutes = GetDecimal(el, "estimatedMinutes", 15m);
                bridges.Add(new BridgeInfo(
                    GetString(el, "bridgeId") ?? "",
                    GetString(el, "name") ?? "",
                    GetString(el, "sourceChain") ?? "",
                    GetString(el, "destinationChain") ?? "",
                    min, max, fee, TimeSpan.FromMinutes((double)minutes)));
            }
        }
        await _auditTrail.LogAsync("Stablecoin.GetSupportedBridges", new { symbol, count = bridges.Count });
        return bridges;
    }

    // Swap Operations
    public async Task<SwapQuote> GetSwapQuoteAsync(SwapQuoteRequest request)
    {
        // Real quote from the stablecoin/swap backend — no fabricated rate.
        var endpoint = RequireStablecoinEndpoint();
        var client = _httpClientFactory.CreateClient("StablecoinBlockchain");
        var response = await client.PostAsJsonAsync($"{endpoint}/api/v1/swap/quote", new
        {
            fromSymbol = request.FromSymbol,
            toSymbol = request.ToSymbol,
            amount = request.Amount,
            chain = request.Chain,
            timestamp = DateTime.UtcNow
        });
        if (!response.IsSuccessStatusCode)
        {
            var body = await response.Content.ReadAsStringAsync();
            throw new InvalidOperationException($"Swap quote API error {(int)response.StatusCode}: {body}");
        }
        var json = await response.Content.ReadAsStringAsync();
        using var doc = System.Text.Json.JsonDocument.Parse(json);
        var root = doc.RootElement;
        await _auditTrail.LogAsync("Stablecoin.GetSwapQuote", new { request.FromSymbol, request.ToSymbol, request.Amount });
        return new SwapQuote(
            GetString(root, "quoteId") ?? throw new InvalidOperationException("Swap quote API response missing quoteId"),
            GetString(root, "fromSymbol") ?? request.FromSymbol,
            GetString(root, "toSymbol") ?? request.ToSymbol,
            GetDecimal(root, "fromAmount", request.Amount),
            GetDecimal(root, "toAmount"),
            GetDecimal(root, "rate"),
            GetDecimal(root, "fee"),
            GetDecimal(root, "slippage"),
            GetDateTime(root, "expiresAt"));
    }

    public async Task<SwapResult> ExecuteSwapAsync(SwapRequest request)
    {
        var endpoint = Environment.GetEnvironmentVariable("STABLECOIN_API_ENDPOINT");
        if (string.IsNullOrWhiteSpace(endpoint))
        {
            _logger.LogError("Stablecoin swap blocked: STABLECOIN_API_ENDPOINT not configured");
            return new SwapResult(false, null, 0m, 0m, 0m, 0m, "PRODUCTION ENFORCEMENT: STABLECOIN_API_ENDPOINT must be configured for real swap operations.");
        }

        var client = _httpClientFactory.CreateClient("StablecoinBlockchain");
        var httpResponse = await client.PostAsJsonAsync($"{endpoint}/api/v1/swap", new { quoteId = request.QuoteId, timestamp = DateTime.UtcNow });
        if (!httpResponse.IsSuccessStatusCode)
        {
            var err = await httpResponse.Content.ReadAsStringAsync();
            _logger.LogError("Stablecoin swap failed HTTP {Status}: {Body}", httpResponse.StatusCode, err);
            return new SwapResult(false, null, 0m, 0m, 0m, 0m, $"Swap API error {(int)httpResponse.StatusCode}: {err}");
        }
        var responseJson = await httpResponse.Content.ReadAsStringAsync();
        using var doc = System.Text.Json.JsonDocument.Parse(responseJson);
        var root = doc.RootElement;
        var txId = root.TryGetProperty("txId", out var ti) ? ti.GetString()
            : root.TryGetProperty("txHash", out var th) ? th.GetString() : null;
        if (string.IsNullOrWhiteSpace(txId))
        {
            _logger.LogError("Stablecoin swap response missing on-chain txId/txHash");
            return new SwapResult(false, null, 0m, 0m, 0m, 0m, "Swap API response missing on-chain txId/txHash.");
        }
        var fromAmount = root.TryGetProperty("fromAmount", out var fa) ? fa.GetDecimal() : 0m;
        var toAmount = root.TryGetProperty("toAmount", out var toa) ? toa.GetDecimal() : 0m;
        var actualRate = root.TryGetProperty("actualRate", out var ar) ? ar.GetDecimal() : 0m;
        var fee = root.TryGetProperty("fee", out var fe) ? fe.GetDecimal() : 0m;
        await _structuredLogger.LogInformationAsync("Stablecoin.Swap", new { request.QuoteId });
        await _auditTrail.LogAsync("Stablecoin.Swap", new { txId, request.QuoteId });
        return new SwapResult(true, txId, fromAmount, toAmount, actualRate, fee, null);
    }

    public async Task<IEnumerable<SwapInfo>> GetSwapHistoryAsync(string walletId, int limit = 50)
    {
        var root = await GetApiJsonAsync($"/api/v1/wallets/{Uri.EscapeDataString(walletId)}/swaps?limit={limit}");
        var records = new List<SwapInfo>();
        var arr = root.ValueKind == System.Text.Json.JsonValueKind.Array ? root
            : root.ValueKind == System.Text.Json.JsonValueKind.Object && root.TryGetProperty("swaps", out var s) && s.ValueKind == System.Text.Json.JsonValueKind.Array ? s
            : (System.Text.Json.JsonElement?)null;
        if (arr.HasValue)
        {
            foreach (var el in arr.Value.EnumerateArray())
            {
                records.Add(new SwapInfo(
                    GetString(el, "txId") ?? "",
                    GetString(el, "fromSymbol") ?? "",
                    GetString(el, "toSymbol") ?? "",
                    GetDecimal(el, "fromAmount"),
                    GetDecimal(el, "toAmount"),
                    GetDecimal(el, "rate"),
                    GetDecimal(el, "fee"),
                    GetDateTime(el, "timestamp")));
            }
        }
        await _auditTrail.LogAsync("Stablecoin.GetSwapHistory", new { walletId, count = records.Count });
        return records;
    }

    // Compliance & Reserves
    public async Task<ReserveInfo> GetReserveInfoAsync(string symbol)
    {
        var root = await GetApiJsonAsync($"/api/v1/reserves/{Uri.EscapeDataString(symbol)}");
        var assets = new List<ReserveAsset>();
        var arr = root.ValueKind == System.Text.Json.JsonValueKind.Object && root.TryGetProperty("assets", out var a) && a.ValueKind == System.Text.Json.JsonValueKind.Array ? a
            : (System.Text.Json.JsonElement?)null;
        if (arr.HasValue)
        {
            foreach (var el in arr.Value.EnumerateArray())
            {
                assets.Add(new ReserveAsset(
                    GetString(el, "assetType") ?? "",
                    GetDecimal(el, "amount"),
                    GetDecimal(el, "percentage"),
                    GetString(el, "custodian") ?? ""));
            }
        }
        await _auditTrail.LogAsync("Stablecoin.GetReserveInfo", new { symbol });
        return new ReserveInfo(
            GetString(root, "symbol") ?? symbol,
            GetDecimal(root, "totalSupply"),
            GetDecimal(root, "totalReserves"),
            GetDecimal(root, "reserveRatio"),
            assets,
            GetDateTime(root, "lastUpdated"));
    }

    public async Task<AttestationReport> GetLatestAttestationAsync(string symbol)
    {
        var attestationEndpoint = Environment.GetEnvironmentVariable("ATTESTATION_SERVICE_ENDPOINT");
        if (string.IsNullOrWhiteSpace(attestationEndpoint))
        {
            // Honest: no attestation service configured — report Pending rather
            // than fabricating an auditor/reserve figure.
            return new AttestationReport(symbol, "Pending", DateTime.UtcNow, 0m, 0m, "Pending", "");
        }

        var client = _httpClientFactory.CreateClient("StablecoinBlockchain");
        var response = await client.GetAsync($"{attestationEndpoint}/api/v1/attestations/{Uri.EscapeDataString(symbol)}/latest");
        if (!response.IsSuccessStatusCode)
        {
            var body = await response.Content.ReadAsStringAsync();
            throw new InvalidOperationException($"Attestation service returned HTTP {(int)response.StatusCode}: {body}");
        }
        var json = await response.Content.ReadAsStringAsync();
        using var doc = System.Text.Json.JsonDocument.Parse(json);
        var root = doc.RootElement;
        await _auditTrail.LogAsync("Stablecoin.GetLatestAttestation", new { symbol });
        return new AttestationReport(
            GetString(root, "symbol") ?? symbol,
            GetString(root, "auditor") ?? "",
            GetDateTime(root, "date"),
            GetDecimal(root, "totalSupply"),
            GetDecimal(root, "totalReserves"),
            GetString(root, "status") ?? "",
            GetString(root, "reportUrl") ?? "");
    }

    public async Task<ComplianceStatus> CheckComplianceAsync(string walletId, string symbol)
    {
        var root = await GetApiJsonAsync($"/api/v1/compliance/{Uri.EscapeDataString(walletId)}/{Uri.EscapeDataString(symbol)}");
        var issues = new List<string>();
        if (root.ValueKind == System.Text.Json.JsonValueKind.Object && root.TryGetProperty("issues", out var iss) && iss.ValueKind == System.Text.Json.JsonValueKind.Array)
        {
            foreach (var i in iss.EnumerateArray())
            {
                if (i.ValueKind == System.Text.Json.JsonValueKind.String && i.GetString() is { } s) issues.Add(s);
            }
        }
        var checkedAt = GetDateTime(root, "checkedAt");
        var compliant = GetBool(root, "isCompliant", issues.Count == 0);
        await _auditTrail.LogAsync("Stablecoin.CheckCompliance", new { walletId, symbol, compliant });
        return new ComplianceStatus(walletId, symbol, compliant, issues, checkedAt);
    }

    // Price & Market Data
    public async Task<PriceInfo> GetPriceAsync(string symbol, string quoteCurrency = "USD")
    {
        var root = await GetApiJsonAsync($"/api/v1/prices/{Uri.EscapeDataString(symbol)}?quote={Uri.EscapeDataString(quoteCurrency)}");
        await _auditTrail.LogAsync("Stablecoin.GetPrice", new { symbol, quoteCurrency });
        return new PriceInfo(
            GetString(root, "symbol") ?? symbol,
            GetString(root, "quoteCurrency") ?? quoteCurrency,
            GetDecimal(root, "price"),
            GetDecimal(root, "change24h"),
            GetDecimal(root, "changePercent24h"),
            GetDateTime(root, "timestamp"));
    }

    public async Task<MarketData> GetMarketDataAsync(string symbol)
    {
        var root = await GetApiJsonAsync($"/api/v1/market/{Uri.EscapeDataString(symbol)}");
        await _auditTrail.LogAsync("Stablecoin.GetMarketData", new { symbol });
        return new MarketData(
            GetString(root, "symbol") ?? symbol,
            GetDecimal(root, "price"),
            GetDecimal(root, "marketCap"),
            GetDecimal(root, "volume24h"),
            GetDecimal(root, "circulatingSupply"),
            GetDecimal(root, "totalSupply"),
            (int)GetDecimal(root, "rank"));
    }

    // Fee Estimation
    public async Task<FeeEstimate> EstimateFeeAsync(FeeEstimateRequest request)
    {
        var root = await GetApiJsonAsync(
            $"/api/v1/fees/estimate?symbol={Uri.EscapeDataString(request.Symbol)}&chain={Uri.EscapeDataString(request.Chain)}&amount={request.Amount}&type={Uri.EscapeDataString(request.TransactionType)}");
        await _auditTrail.LogAsync("Stablecoin.EstimateFee", new { request.Symbol, request.Chain, request.Amount });
        return new FeeEstimate(
            GetString(root, "symbol") ?? request.Symbol,
            GetString(root, "chain") ?? request.Chain,
            GetDecimal(root, "networkFee"),
            GetDecimal(root, "serviceFee"),
            GetDecimal(root, "totalFee"),
            GetString(root, "feeCurrency") ?? request.Symbol);
    }
}
