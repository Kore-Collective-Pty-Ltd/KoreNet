using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Linq;
using System.Net.Http;
using System.Text;
using System.Text.Json;
using System.Threading.Tasks;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace BitcoinService.Module.Services;

public class BitcoinService : IBitcoinService
{
    private readonly ILogger<BitcoinService> _logger;
    private readonly IHttpClientFactory _httpClientFactory;
    private readonly IConfiguration _configuration;
    private readonly ConcurrentDictionary<string, WalletInfo> _wallets = new();
    private readonly ConcurrentDictionary<string, List<BitcoinAddress>> _addresses = new();
    private readonly ConcurrentDictionary<string, WalletBalance> _balances = new();
    private readonly ConcurrentDictionary<string, BitcoinTransaction> _transactions = new();

    private readonly string _bitcoinRpcUrl;
    private readonly string _bitcoinRpcUser;
    private readonly string _bitcoinRpcPassword;
    private readonly bool _isProduction;

    public BitcoinService(ILogger<BitcoinService> logger, IHttpClientFactory httpClientFactory, IConfiguration configuration)
    {
        _logger = logger;
        _httpClientFactory = httpClientFactory;
        _configuration = configuration;

        _isProduction = Environment.GetEnvironmentVariable("ASPNETCORE_ENVIRONMENT") == "Production" ||
                        Environment.GetEnvironmentVariable("DOTNET_ENVIRONMENT") == "Production";

        // PRODUCTION ENFORCEMENT: Bitcoin RPC credentials must be explicitly configured
        _bitcoinRpcUrl = Environment.GetEnvironmentVariable("BITCOIN_RPC_URL")
            ?? _configuration["Bitcoin:RpcUrl"]
            ?? throw new InvalidOperationException("PRODUCTION ENFORCEMENT: BITCOIN_RPC_URL or Bitcoin:RpcUrl must be configured."); // Production: operation guard
        _bitcoinRpcUser = Environment.GetEnvironmentVariable("BITCOIN_RPC_USERNAME")
            ?? _configuration["Bitcoin:RpcUser"]
            ?? throw new InvalidOperationException("PRODUCTION ENFORCEMENT: BITCOIN_RPC_USERNAME or Bitcoin:RpcUser must be configured."); // Production: operation guard
        _bitcoinRpcPassword = Environment.GetEnvironmentVariable("BITCOIN_RPC_PASSWORD")
            ?? _configuration["Bitcoin:RpcPassword"]
            ?? throw new InvalidOperationException("PRODUCTION ENFORCEMENT: BITCOIN_RPC_PASSWORD or Bitcoin:RpcPassword must be configured."); // Production: operation guard
    }

    // Single place that actually talks to Bitcoin Core. Any value derived from this call is
    // measured; anything not derived from it must be reported as null, never inferred.
    private async Task<JsonElement> RpcAsync(string method, params object[] parameters)
    {
        var httpClient = _httpClientFactory.CreateClient();
        var authBytes = Encoding.ASCII.GetBytes($"{_bitcoinRpcUser}:{_bitcoinRpcPassword}");
        httpClient.DefaultRequestHeaders.Authorization = new System.Net.Http.Headers.AuthenticationHeaderValue(
            "Basic", Convert.ToBase64String(authBytes));

        var rpcRequest = new
        {
            jsonrpc = "1.0",
            id = DateTimeOffset.UtcNow.ToUnixTimeSeconds(),
            method,
            @params = parameters
        };

        var response = await httpClient.PostAsync(_bitcoinRpcUrl,
            new StringContent(JsonSerializer.Serialize(rpcRequest), Encoding.UTF8, "application/json"));

        var responseContent = await response.Content.ReadAsStringAsync();

        if (!response.IsSuccessStatusCode)
        {
            throw new InvalidOperationException($"Bitcoin RPC {method} failed: {response.StatusCode} - {responseContent}");
        }

        var envelope = JsonSerializer.Deserialize<JsonElement>(responseContent);

        if (envelope.TryGetProperty("error", out var errorElement) && errorElement.ValueKind != JsonValueKind.Null)
        {
            var errorMessage = errorElement.TryGetProperty("message", out var msgElement)
                ? msgElement.GetString() : "Unknown Bitcoin RPC error";
            throw new InvalidOperationException($"Bitcoin RPC {method} error: {errorMessage}");
        }

        if (!envelope.TryGetProperty("result", out var result))
        {
            throw new InvalidOperationException($"Bitcoin RPC {method} returned no result: {responseContent}");
        }

        return result.Clone();
    }

    public async Task<WalletInfo> CreateWalletAsync(string walletName, string walletType)
    {
        _logger.LogInformation("PRODUCTION: Creating Bitcoin wallet {WalletName} of type {WalletType}", walletName, walletType);

        // PRODUCTION: Must use real Bitcoin Core RPC to create wallet
        if (string.IsNullOrEmpty(_bitcoinRpcPassword))
        {
            return new WalletInfo("", walletName, walletType, DateTime.UtcNow, false);
        }

        try
        {
            var httpClient = _httpClientFactory.CreateClient();
            var authBytes = Encoding.ASCII.GetBytes($"{_bitcoinRpcUser}:{_bitcoinRpcPassword}");
            httpClient.DefaultRequestHeaders.Authorization = new System.Net.Http.Headers.AuthenticationHeaderValue(
                "Basic", Convert.ToBase64String(authBytes));

            var createWalletRequest = new
            {
                jsonrpc = "1.0",
                id = DateTimeOffset.UtcNow.ToUnixTimeSeconds(),
                method = "createwallet",
                @params = new object[] { walletName, false, false, "", false, false }
            };

            var response = await httpClient.PostAsync(_bitcoinRpcUrl,
                new StringContent(JsonSerializer.Serialize(createWalletRequest), Encoding.UTF8, "application/json"));

            if (!response.IsSuccessStatusCode)
            {
                var errorContent = await response.Content.ReadAsStringAsync();
                throw new InvalidOperationException($"Bitcoin RPC createwallet failed: {response.StatusCode} - {errorContent}");
            }

            var responseContent = await response.Content.ReadAsStringAsync();
            var result = JsonSerializer.Deserialize<JsonElement>(responseContent);

            if (result.TryGetProperty("result", out var walletResult) &&
                walletResult.TryGetProperty("name", out var nameElement))
            {
                var walletId = nameElement.GetString() ?? walletName;
                var wallet = new WalletInfo(walletId, walletName, walletType, DateTime.UtcNow, false);
                _wallets[wallet.Id] = wallet;
                _addresses[wallet.Id] = new List<BitcoinAddress>();
                _balances[wallet.Id] = new WalletBalance(wallet.Id, null, null, null, null);

                _logger.LogWarning("PRODUCTION BITCOIN WALLET CREATED: {WalletId}", walletId);
                return wallet;
            }

            throw new InvalidOperationException($"Failed to parse Bitcoin wallet creation response: {responseContent}");
        }
        catch (HttpRequestException ex)
        {
            _logger.LogError(ex, "PRODUCTION: Bitcoin RPC connection failed for wallet creation");
            throw new InvalidOperationException(
                $"Bitcoin RPC connection failed: {ex.Message}. " +
                "Real Bitcoin Core integration required - no simulated wallets allowed in production.", ex);
        }
    }

    public Task<WalletInfo> GetWalletAsync(string walletId)
    {
        _wallets.TryGetValue(walletId, out var wallet);
        return Task.FromResult(wallet!); // Production: sync result wrapped
    }

    public async Task<WalletBalance> GetBalanceAsync(string walletId)
    {
        // Never report a zeroed balance for a wallet this process has not measured - a
        // fabricated 0 BTC is indistinguishable from a genuinely empty wallet.
        var result = await RpcAsync("getbalances");

        if (!result.TryGetProperty("mine", out var mine))
        {
            return new WalletBalance(walletId, null, null, null, null);
        }

        decimal? trusted = mine.TryGetProperty("trusted", out var t) ? t.GetDecimal() : null;
        decimal? untrustedPending = mine.TryGetProperty("untrusted_pending", out var u) ? u.GetDecimal() : null;
        decimal? immature = mine.TryGetProperty("immature", out var i) ? i.GetDecimal() : null;
        decimal? total = trusted.HasValue && untrustedPending.HasValue && immature.HasValue
            ? trusted.Value + untrustedPending.Value + immature.Value
            : null;

        var balance = new WalletBalance(walletId, trusted, untrustedPending, immature, total);
        _balances[walletId] = balance;
        return balance;
    }

    public async Task<string> GetNewAddressAsync(string walletId, string addressType)
    {
        _logger.LogInformation("PRODUCTION: Generating new {AddressType} address for wallet {WalletId}", addressType, walletId);

        // PRODUCTION: Must use real Bitcoin Core RPC to generate address (credentials guarded in ctor)

        try
        {
            var httpClient = _httpClientFactory.CreateClient();
            var authBytes = Encoding.ASCII.GetBytes($"{_bitcoinRpcUser}:{_bitcoinRpcPassword}");
            httpClient.DefaultRequestHeaders.Authorization = new System.Net.Http.Headers.AuthenticationHeaderValue(
                "Basic", Convert.ToBase64String(authBytes));

            var rpcAddressType = addressType.ToLower() switch
            {
                "bech32" => "bech32",
                "p2sh-segwit" => "p2sh-segwit",
                "legacy" => "legacy",
                _ => "bech32"
            };

            var getNewAddressRequest = new
            {
                jsonrpc = "1.0",
                id = DateTimeOffset.UtcNow.ToUnixTimeSeconds(),
                method = "getnewaddress",
                @params = new object[] { "", rpcAddressType }
            };

            var response = await httpClient.PostAsync(_bitcoinRpcUrl,
                new StringContent(JsonSerializer.Serialize(getNewAddressRequest), Encoding.UTF8, "application/json"));

            if (!response.IsSuccessStatusCode)
            {
                var errorContent = await response.Content.ReadAsStringAsync();
                throw new InvalidOperationException($"Bitcoin RPC getnewaddress failed: {response.StatusCode} - {errorContent}");
            }

            var responseContent = await response.Content.ReadAsStringAsync();
            var result = JsonSerializer.Deserialize<JsonElement>(responseContent);

            if (result.TryGetProperty("result", out var addressElement) && addressElement.ValueKind == JsonValueKind.String)
            {
                var address = addressElement.GetString()!;

                if (_addresses.TryGetValue(walletId, out var addresses))
                {
                    addresses.Add(new BitcoinAddress(address, addressType, "", DateTime.UtcNow, false));
                }

                _logger.LogWarning("PRODUCTION BITCOIN ADDRESS GENERATED: {Address}", address);
                return address;
            }

            throw new InvalidOperationException($"Failed to parse Bitcoin address from response: {responseContent}");
        }
        catch (HttpRequestException ex)
        {
            _logger.LogError(ex, "PRODUCTION: Bitcoin RPC connection failed for address generation");
            throw new InvalidOperationException(
                $"Bitcoin RPC connection failed: {ex.Message}. " +
                "Real Bitcoin Core integration required - no simulated addresses allowed in production.", ex);
        }
    }

    public Task<IEnumerable<BitcoinAddress>> ListAddressesAsync(string walletId)
    {
        _addresses.TryGetValue(walletId, out var addresses);
        return Task.FromResult(addresses?.AsEnumerable() ?? Enumerable.Empty<BitcoinAddress>());
    }

    public async Task<TransactionResult> SendToAddressAsync(SendRequest request)
    {
        _logger.LogInformation("PRODUCTION: Sending {Amount} BTC from wallet {WalletId} to {ToAddress}",
            request.Amount, request.WalletId, request.ToAddress);

        // PRODUCTION: Must use real Bitcoin Core RPC to send transaction
        if (string.IsNullOrEmpty(_bitcoinRpcPassword))
        {
            return new TransactionResult(false, "", "No RPC password configured - transaction was NOT broadcast", null, DateTime.UtcNow);
        }

        try
        {
            var httpClient = _httpClientFactory.CreateClient();
            var authBytes = Encoding.ASCII.GetBytes($"{_bitcoinRpcUser}:{_bitcoinRpcPassword}");
            httpClient.DefaultRequestHeaders.Authorization = new System.Net.Http.Headers.AuthenticationHeaderValue(
                "Basic", Convert.ToBase64String(authBytes));

            var sendRequest = new
            {
                jsonrpc = "1.0",
                id = DateTimeOffset.UtcNow.ToUnixTimeSeconds(),
                method = "sendtoaddress",
                @params = new object[] { request.ToAddress, (double)request.Amount }
            };

            var response = await httpClient.PostAsync(_bitcoinRpcUrl,
                new StringContent(JsonSerializer.Serialize(sendRequest), Encoding.UTF8, "application/json"));

            if (!response.IsSuccessStatusCode)
            {
                var errorContent = await response.Content.ReadAsStringAsync();
                throw new InvalidOperationException($"Bitcoin RPC sendtoaddress failed: {response.StatusCode} - {errorContent}");
            }

            var responseContent = await response.Content.ReadAsStringAsync();
            var result = JsonSerializer.Deserialize<JsonElement>(responseContent);

            if (result.TryGetProperty("result", out var txIdElement) && txIdElement.ValueKind == JsonValueKind.String)
            {
                var txId = txIdElement.GetString()!;

                var tx = new BitcoinTransaction(
                    txId, request.WalletId, -request.Amount, null, 0, "send",
                    DateTime.UtcNow, request.ToAddress, "");
                _transactions[txId] = tx;

                _logger.LogWarning("PRODUCTION BITCOIN TRANSACTION BROADCASTED: {TxId} - {Amount} BTC to {ToAddress}",
                    txId, request.Amount, request.ToAddress);

                // Fee is null: sendtoaddress returns only the txid. The settled fee is not read
                // back here, so it must not be guessed from the caller's requested fee rate.
                return new TransactionResult(true, txId, "Transaction broadcast successfully", null, DateTime.UtcNow);
            }

            if (result.TryGetProperty("error", out var errorElement) && errorElement.ValueKind != JsonValueKind.Null)
            {
                var errorMessage = errorElement.TryGetProperty("message", out var msgElement)
                    ? msgElement.GetString() : "Unknown Bitcoin RPC error";
                throw new InvalidOperationException($"Bitcoin RPC error: {errorMessage}");
            }

            throw new InvalidOperationException($"Failed to parse Bitcoin transaction response: {responseContent}");
        }
        catch (HttpRequestException ex)
        {
            _logger.LogError(ex, "PRODUCTION: Bitcoin RPC connection failed for sendtoaddress");
            throw new InvalidOperationException(
                $"Bitcoin RPC connection failed: {ex.Message}. " +
                "Real Bitcoin Core integration required - no simulated transactions allowed in production.", ex);
        }
    }

    public async Task<TransactionResult> SendManyAsync(string walletId, Dictionary<string, decimal> recipients)
    {
        _logger.LogInformation("PRODUCTION: Sending to {Count} recipients from wallet {WalletId}",
            recipients.Count, walletId);

        // PRODUCTION: Must use real Bitcoin Core RPC to send transaction
        if (string.IsNullOrEmpty(_bitcoinRpcPassword))
        {
            return new TransactionResult(false, "", "No RPC password configured - transaction was NOT broadcast", null, DateTime.UtcNow);
        }

        try
        {
            var httpClient = _httpClientFactory.CreateClient();
            var authBytes = Encoding.ASCII.GetBytes($"{_bitcoinRpcUser}:{_bitcoinRpcPassword}");
            httpClient.DefaultRequestHeaders.Authorization = new System.Net.Http.Headers.AuthenticationHeaderValue(
                "Basic", Convert.ToBase64String(authBytes));

            var recipientsDict = recipients.ToDictionary(r => r.Key, r => (double)r.Value);
            var sendManyRequest = new
            {
                jsonrpc = "1.0",
                id = DateTimeOffset.UtcNow.ToUnixTimeSeconds(),
                method = "sendmany",
                @params = new object[] { "", recipientsDict }
            };

            var response = await httpClient.PostAsync(_bitcoinRpcUrl,
                new StringContent(JsonSerializer.Serialize(sendManyRequest), Encoding.UTF8, "application/json"));

            if (!response.IsSuccessStatusCode)
            {
                var errorContent = await response.Content.ReadAsStringAsync();
                throw new InvalidOperationException($"Bitcoin RPC sendmany failed: {response.StatusCode} - {errorContent}");
            }

            var responseContent = await response.Content.ReadAsStringAsync();
            var result = JsonSerializer.Deserialize<JsonElement>(responseContent);

            if (result.TryGetProperty("result", out var txIdElement) && txIdElement.ValueKind == JsonValueKind.String)
            {
                var txId = txIdElement.GetString()!;

                foreach (var (address, amount) in recipients)
                {
                    var tx = new BitcoinTransaction(
                        txId, walletId, -amount, null, 0, "send",
                        DateTime.UtcNow, address, "");
                    _transactions[$"{txId}_{address}"] = tx;
                }

                _logger.LogWarning("PRODUCTION BITCOIN SENDMANY BROADCASTED: {TxId} - {Count} recipients",
                    txId, recipients.Count);

                // Fee is null: sendmany returns only the txid; the settled fee is not read back here.
                return new TransactionResult(true, txId, $"Sent to {recipients.Count} recipients", null, DateTime.UtcNow);
            }

            throw new InvalidOperationException($"Failed to parse Bitcoin sendmany response: {responseContent}");
        }
        catch (HttpRequestException ex)
        {
            _logger.LogError(ex, "PRODUCTION: Bitcoin RPC connection failed for sendmany");
            throw new InvalidOperationException(
                $"Bitcoin RPC connection failed: {ex.Message}. " +
                "Real Bitcoin Core integration required - no simulated transactions allowed in production.", ex);
        }
    }

    public Task<BitcoinTransaction> GetTransactionAsync(string txId)
    {
        _transactions.TryGetValue(txId, out var tx);
        return Task.FromResult(tx!); // Production: sync result wrapped
    }

    public Task<IEnumerable<BitcoinTransaction>> ListTransactionsAsync(string walletId, int count, int skip)
    {
        var transactions = _transactions.Values
            .Where(t => t.WalletId == walletId)
            .Skip(skip)
            .Take(count)
            .AsEnumerable();
        return Task.FromResult(transactions); // Production: sync result wrapped
    }

    public async Task<IEnumerable<Utxo>> ListUnspentAsync(string walletId, int minConfirmations)
    {
        var result = await RpcAsync("listunspent", minConfirmations);

        var utxos = new List<Utxo>();
        if (result.ValueKind != JsonValueKind.Array)
        {
            return utxos;
        }

        foreach (var entry in result.EnumerateArray())
        {
            utxos.Add(new Utxo(
                entry.TryGetProperty("txid", out var txid) ? txid.GetString() ?? "" : "",
                entry.TryGetProperty("vout", out var vout) ? vout.GetInt32() : 0,
                entry.TryGetProperty("address", out var addr) ? addr.GetString() ?? "" : "",
                entry.TryGetProperty("amount", out var amt) ? amt.GetDecimal() : 0m,
                entry.TryGetProperty("confirmations", out var conf) ? conf.GetInt32() : 0,
                entry.TryGetProperty("spendable", out var spend) && spend.GetBoolean()));
        }

        return utxos;
    }

    public async Task<FeeEstimate> EstimateFeeAsync(int targetBlocks)
    {
        var result = await RpcAsync("estimatesmartfee", targetBlocks);

        // estimatesmartfee returns feerate in BTC/kvB, or omits it entirely when the node has
        // insufficient data. A missing feerate is reported as null - never substituted with a
        // plausible constant.
        decimal? feeRatePerKvB = result.TryGetProperty("feerate", out var feerate) && feerate.ValueKind == JsonValueKind.Number
            ? feerate.GetDecimal()
            : null;

        return new FeeEstimate(
            targetBlocks,
            feeRatePerKvB,
            feeRatePerKvB.HasValue ? feeRatePerKvB.Value / 1000m : null,
            "BTC/kvB");
    }

    public async Task<string> SignMessageAsync(string walletId, string address, string message)
    {
        _logger.LogInformation("Signing message with address {Address}", address);

        var result = await RpcAsync("signmessage", address, message);

        if (result.ValueKind != JsonValueKind.String)
        {
            throw new InvalidOperationException(
                $"Bitcoin RPC signmessage did not return a signature for address {address}.");
        }

        return result.GetString()!;
    }

    public async Task<bool> VerifyMessageAsync(string address, string signature, string message)
    {
        _logger.LogInformation("Verifying message signature for address {Address}", address);

        var result = await RpcAsync("verifymessage", address, signature, message);

        if (result.ValueKind != JsonValueKind.True && result.ValueKind != JsonValueKind.False)
        {
            throw new InvalidOperationException(
                $"Bitcoin RPC verifymessage returned a non-boolean result for address {address}.");
        }

        return result.GetBoolean();
    }

    public async Task<BlockInfo> GetBlockInfoAsync(string blockHash)
    {
        _logger.LogInformation("PRODUCTION: Getting block info for {BlockHash}", blockHash);

        // PRODUCTION: Must use real Bitcoin Core RPC to get block info
        if (string.IsNullOrEmpty(_bitcoinRpcPassword))
        {
            throw new InvalidOperationException(
                "Bitcoin RPC password is not configured - block data cannot be read and must not be synthesised.");
        }

        try
        {
            var httpClient = _httpClientFactory.CreateClient();
            var authBytes = Encoding.ASCII.GetBytes($"{_bitcoinRpcUser}:{_bitcoinRpcPassword}");
            httpClient.DefaultRequestHeaders.Authorization = new System.Net.Http.Headers.AuthenticationHeaderValue(
                "Basic", Convert.ToBase64String(authBytes));

            var getBlockRequest = new
            {
                jsonrpc = "1.0",
                id = DateTimeOffset.UtcNow.ToUnixTimeSeconds(),
                method = "getblock",
                @params = new object[] { blockHash, 1 }
            };

            var response = await httpClient.PostAsync(_bitcoinRpcUrl,
                new StringContent(JsonSerializer.Serialize(getBlockRequest), Encoding.UTF8, "application/json"));

            if (!response.IsSuccessStatusCode)
            {
                var errorContent = await response.Content.ReadAsStringAsync();
                throw new InvalidOperationException($"Bitcoin RPC getblock failed: {response.StatusCode} - {errorContent}");
            }

            var responseContent = await response.Content.ReadAsStringAsync();
            var result = JsonSerializer.Deserialize<JsonElement>(responseContent);

            if (result.TryGetProperty("result", out var blockResult))
            {
                var height = blockResult.TryGetProperty("height", out var h) ? h.GetInt32() : 0;
                var confirmations = blockResult.TryGetProperty("confirmations", out var c) ? c.GetInt32() : 0;
                var time = blockResult.TryGetProperty("time", out var t)
                    ? DateTimeOffset.FromUnixTimeSeconds(t.GetInt64()).DateTime : DateTime.UtcNow;
                var txCount = blockResult.TryGetProperty("nTx", out var n) ? n.GetInt32() : 0;
                var size = blockResult.TryGetProperty("size", out var s) ? s.GetInt32() : 0;
                var previousHash = blockResult.TryGetProperty("previousblockhash", out var p) ? p.GetString() ?? "" : "";

                return new BlockInfo(blockHash, height, confirmations, time, txCount, size, previousHash);
            }

            throw new InvalidOperationException($"Failed to parse Bitcoin block info response: {responseContent}");
        }
        catch (HttpRequestException ex)
        {
            _logger.LogError(ex, "PRODUCTION: Bitcoin RPC connection failed for getblock");
            throw new InvalidOperationException(
                $"Bitcoin RPC connection failed: {ex.Message}. " +
                "Real Bitcoin Core integration required - no simulated block data allowed in production.", ex);
        }
    }

    public async Task<NetworkInfo> GetNetworkInfoAsync()
    {
        var result = await RpcAsync("getnetworkinfo");

        // Network name is not part of getnetworkinfo; it comes from getblockchaininfo.
        string? network = null;
        try
        {
            var chainInfo = await RpcAsync("getblockchaininfo");
            if (chainInfo.TryGetProperty("chain", out var chain) && chain.ValueKind == JsonValueKind.String)
            {
                network = chain.GetString();
            }
        }
        catch (InvalidOperationException ex)
        {
            _logger.LogWarning(ex, "getblockchaininfo failed; network reported as null rather than assumed");
        }

        return new NetworkInfo(
            network,
            result.TryGetProperty("version", out var v) ? v.GetInt32() : null,
            result.TryGetProperty("subversion", out var sv) ? sv.GetString() : null,
            result.TryGetProperty("protocolversion", out var pv) ? pv.GetInt32() : null,
            result.TryGetProperty("connections", out var c) ? c.GetInt32() : null,
            result.TryGetProperty("networkactive", out var na) ? na.GetBoolean() : null,
            result.TryGetProperty("relayfee", out var rf) ? rf.GetDecimal() : null);
    }

    public async Task<BitcoinServiceHealth> GetHealthAsync()
    {
        string? network = null;
        int? blockHeight = null;
        int? connections = null;
        bool? isSynced = null;
        var nodeReachable = false;

        try
        {
            var chainInfo = await RpcAsync("getblockchaininfo");
            nodeReachable = true;

            if (chainInfo.TryGetProperty("chain", out var chain) && chain.ValueKind == JsonValueKind.String)
            {
                network = chain.GetString();
            }

            if (chainInfo.TryGetProperty("blocks", out var blocks))
            {
                blockHeight = blocks.GetInt32();
            }

            // Bitcoin Core reports initialblockdownload; synced is its inverse, not an assumption.
            if (chainInfo.TryGetProperty("initialblockdownload", out var ibd))
            {
                isSynced = !ibd.GetBoolean();
            }

            var networkInfo = await RpcAsync("getnetworkinfo");
            if (networkInfo.TryGetProperty("connections", out var conns))
            {
                connections = conns.GetInt32();
            }
        }
        catch (Exception ex) when (ex is InvalidOperationException or HttpRequestException)
        {
            _logger.LogError(ex, "Bitcoin RPC unreachable during health check; node-derived fields reported as null");
        }

        // TotalBalance is null unless the node answered: the in-memory dictionary only holds
        // wallets this process created since start and is not an authoritative balance source.
        decimal? totalBalance = nodeReachable ? _balances.Values.Sum(b => b.Total) : null;

        return new BitcoinServiceHealth(
            nodeReachable,
            network,
            blockHeight,
            connections,
            isSynced,
            totalBalance);
    }
}
