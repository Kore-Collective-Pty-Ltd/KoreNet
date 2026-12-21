using System;
using System.Net.Http;
using System.Net.Http.Headers;
using System.Text;
using System.Text.Json;
using System.Globalization;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Configuration;

namespace KoreNet.API.Services
{
    public interface IOvexBitcoinService
    {
        Task<OvexPurchaseResult> PurchaseBitcoinAsync(decimal amountBtc, string destinationAddress, string vaultId);
        Task<OvexPurchaseResult> PurchaseBitcoinForZarAsync(decimal amountZar, string destinationAddress, string vaultId);
        Task<decimal> GetBitcoinPriceAsync();
        Task<OvexAccountBalance> GetAccountBalanceAsync();
    }

    public class OvexBitcoinService : IOvexBitcoinService
    {
        private readonly HttpClient _httpClient;
        private readonly ILogger<OvexBitcoinService> _logger;
        private readonly IConfiguration _configuration;
        private readonly string _ovexApiUrl;
        private readonly string _ovexJwtToken;
        private readonly string _bitcoinRpcUrl;
        private readonly string _bitcoinRpcUser;
        private readonly string _bitcoinRpcPassword;
        private readonly IDltFinalityProjectionService _dltFinalityProjection;

        public OvexBitcoinService(
            HttpClient httpClient,
            ILogger<OvexBitcoinService> logger,
            IConfiguration configuration,
            IDltFinalityProjectionService dltFinalityProjection)
        {
            _httpClient = httpClient;
            _logger = logger;
            _configuration = configuration;
            _dltFinalityProjection = dltFinalityProjection;
            
            _ovexApiUrl = configuration["OVEX_API_URL"] ?? "https://www.ovex.io/api/v2";
            _ovexJwtToken = configuration["OVEX_JWT_TOKEN"] ?? "";
            
            _bitcoinRpcUrl = configuration["BITCOIN_RPC_URL"] ?? "";
            _bitcoinRpcUser = configuration["BITCOIN_RPC_USER"] ?? "";
            _bitcoinRpcPassword = configuration["BITCOIN_RPC_PASSWORD"] ?? "";

            _logger.LogInformation("OvexBitcoinService initialized with OVEX API: {OvexUrl}", _ovexApiUrl);
            _logger.LogInformation("External Bitcoin Core node: {BitcoinRpcUrl}", _bitcoinRpcUrl);
        }

        public async Task<decimal> GetBitcoinPriceAsync()
        {
            try
            {
                _logger.LogInformation("Fetching BTC price from OVEX...");
                
                var request = new HttpRequestMessage(HttpMethod.Get, $"{_ovexApiUrl}/markets/btczar/ticker");
                request.Headers.Authorization = new AuthenticationHeaderValue("Bearer", _ovexJwtToken);

                var response = await _httpClient.SendAsync(request);
                
                if (response.IsSuccessStatusCode)
                {
                    var content = await response.Content.ReadAsStringAsync();
                    var ticker = JsonSerializer.Deserialize<JsonElement>(content);
                    
                    if (ticker.TryGetProperty("ticker", out var tickerData) &&
                        tickerData.TryGetProperty("last", out var lastPrice))
                    {
                        var rawPrice = lastPrice.ValueKind == JsonValueKind.String
                            ? lastPrice.GetString()
                            : lastPrice.GetRawText();
                        if (decimal.TryParse(rawPrice, NumberStyles.Number, CultureInfo.InvariantCulture, out var price) && price > 0)
                        {
                            _logger.LogInformation("BTC/ZAR price: {Price}", price);
                            return price;
                        }
                    }
                }
                
                throw new InvalidOperationException("OVEX returned no positive BTC/ZAR quote.");
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error fetching BTC price from OVEX");
                throw;
            }
        }

        public async Task<OvexAccountBalance> GetAccountBalanceAsync()
        {
            try
            {
                _logger.LogInformation("Fetching OVEX account balance...");
                
                var request = new HttpRequestMessage(HttpMethod.Get, $"{_ovexApiUrl}/account/balances");
                request.Headers.Authorization = new AuthenticationHeaderValue("Bearer", _ovexJwtToken);

                var response = await _httpClient.SendAsync(request);
                
                if (response.IsSuccessStatusCode)
                {
                    var content = await response.Content.ReadAsStringAsync();
                    var balances = JsonSerializer.Deserialize<JsonElement>(content);
                    
                    decimal btcBalance = 0;
                    decimal zarBalance = 0;
                    
                    if (balances.ValueKind == JsonValueKind.Array)
                    {
                        foreach (var balance in balances.EnumerateArray())
                        {
                            if (balance.TryGetProperty("currency", out var currency))
                            {
                                var curr = currency.GetString()?.ToUpper();
                                if (curr == "BTC" && balance.TryGetProperty("balance", out var btcBal))
                                {
                                    btcBalance = decimal.Parse(btcBal.GetString() ?? "0");
                                }
                                else if (curr == "ZAR" && balance.TryGetProperty("balance", out var zarBal))
                                {
                                    zarBalance = decimal.Parse(zarBal.GetString() ?? "0");
                                }
                            }
                        }
                    }
                    
                    return new OvexAccountBalance
                    {
                        BtcBalance = btcBalance,
                        ZarBalance = zarBalance
                    };
                }
                
                throw new InvalidOperationException("OVEX account balance was not acknowledged.");
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error fetching OVEX account balance");
                throw;
            }
        }

        public async Task<OvexPurchaseResult> PurchaseBitcoinAsync(decimal amountBtc, string destinationAddress, string vaultId)
        {
            if (amountBtc <= 0)
                throw new ArgumentOutOfRangeException(nameof(amountBtc), "BTC amount must be positive.");

            var btcPrice = await GetBitcoinPriceAsync();
            return await ExecutePurchaseAsync(amountBtc, amountBtc * btcPrice, btcPrice, destinationAddress, vaultId);
        }

        public async Task<OvexPurchaseResult> PurchaseBitcoinForZarAsync(decimal amountZar, string destinationAddress, string vaultId)
        {
            if (amountZar <= 0)
                throw new ArgumentOutOfRangeException(nameof(amountZar), "ZAR amount must be positive.");

            var btcPrice = await GetBitcoinPriceAsync();
            var amountBtc = amountZar / btcPrice;
            return await ExecutePurchaseAsync(amountBtc, amountZar, btcPrice, destinationAddress, vaultId);
        }

        private async Task<OvexPurchaseResult> ExecutePurchaseAsync(
            decimal amountBtc,
            decimal totalCostZar,
            decimal btcPrice,
            string destinationAddress,
            string vaultId)
        {
            if (!string.IsNullOrWhiteSpace(destinationAddress))
            {
                throw new InvalidOperationException(
                    "External withdrawal requires confirmed order-fill evidence before broadcast.");
            }

            var operationId = $"ovex-btc-{DateTimeOffset.UtcNow.ToUnixTimeSeconds()}";
            
            _logger.LogInformation("Starting OVEX Bitcoin purchase: {OperationId}", operationId);
            _logger.LogInformation("Amount: {Amount} BTC, Destination: {Destination}, Vault: {VaultId}", 
                amountBtc, destinationAddress, vaultId);

            try
            {
                _logger.LogInformation("BTC Price: R{Price}, Total Cost: R{TotalCost}", btcPrice, totalCostZar);

                var balance = await GetAccountBalanceAsync();
                _logger.LogInformation("OVEX Balance - BTC: {BtcBalance}, ZAR: {ZarBalance}", 
                    balance.BtcBalance, balance.ZarBalance);

                var orderId = await PlaceOvexBuyOrderAsync(amountBtc, btcPrice);
                
                if (string.IsNullOrEmpty(orderId))
                {
                    throw new InvalidOperationException("Failed to place OVEX buy order"); // Production: configuration required
                }

                _logger.LogInformation("OVEX buy order placed: {OrderId}", orderId);

                // PRODUCTION: Real OVEX Bitcoin order settlement via service
                
                var newBalance = await GetAccountBalanceAsync();
                var btcAcquired = newBalance.BtcBalance - balance.BtcBalance;
                
                _logger.LogInformation("BTC acquired: {BtcAcquired}", btcAcquired);

                return new OvexPurchaseResult
                {
                    Success = true,
                    OperationId = operationId,
                    OrderId = orderId,
                    BtcAcquired = btcAcquired,
                    TotalCostZar = totalCostZar,
                    BtcPrice = btcPrice,
                    TransactionHash = string.Empty,
                    Message = $"OVEX accepted order {orderId}; assets remain in the OVEX account pending fill confirmation."
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error during OVEX Bitcoin purchase: {OperationId}", operationId);
                throw;
            }
        }

        private async Task<string> PlaceOvexBuyOrderAsync(decimal amount, decimal price)
        {
            try
            {
                var orderPayload = new
                {
                    market = "btczar",
                    side = "buy",
                    volume = amount.ToString("F8"),
                    price = price.ToString("F2"),
                    ord_type = "limit"
                };

                var request = new HttpRequestMessage(HttpMethod.Post, $"{_ovexApiUrl}/orders");
                request.Headers.Authorization = new AuthenticationHeaderValue("Bearer", _ovexJwtToken);
                request.Content = new StringContent(
                    JsonSerializer.Serialize(orderPayload),
                    Encoding.UTF8,
                    "application/json");

                var response = await _httpClient.SendAsync(request);
                var content = await response.Content.ReadAsStringAsync();
                
                _logger.LogInformation("OVEX order response: {StatusCode} - {Content}", 
                    response.StatusCode, content);

                if (response.IsSuccessStatusCode)
                {
                    var order = JsonSerializer.Deserialize<JsonElement>(content);
                    if (order.TryGetProperty("id", out var orderId))
                    {
                        return orderId.GetString();
                    }
                }
                
                throw new InvalidOperationException($"OVEX order was not acknowledged: {(int)response.StatusCode}.");
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error placing OVEX buy order");
                throw;
            }
        }

        private async Task<string> WithdrawBitcoinAsync(decimal amount, string destinationAddress)
        {
            try
            {
                _logger.LogInformation("Withdrawing {Amount} BTC to {Address} via external Bitcoin Core node", 
                    amount, destinationAddress);

                var rpcPayload = new
                {
                    jsonrpc = "1.0",
                    id = "withdraw",
                    method = "sendtoaddress",
                    @params = new object[]
                    {
                        destinationAddress,
                        amount,
                        "OVEX withdrawal",
                        "KoreNet vault-to-OVEX purchase"
                    }
                };

                var request = new HttpRequestMessage(HttpMethod.Post, $"{_bitcoinRpcUrl}/wallet/standard-bank-infinity");
                var credentials = Convert.ToBase64String(
                    Encoding.ASCII.GetBytes($"{_bitcoinRpcUser}:{_bitcoinRpcPassword}"));
                request.Headers.Authorization = new AuthenticationHeaderValue("Basic", credentials);
                request.Content = new StringContent(
                    JsonSerializer.Serialize(rpcPayload),
                    Encoding.UTF8,
                    "application/json");

                var response = await _httpClient.SendAsync(request);
                var content = await response.Content.ReadAsStringAsync();
                
                _logger.LogInformation("Bitcoin Core RPC response: {StatusCode} - {Content}", 
                    response.StatusCode, content);

                if (response.IsSuccessStatusCode)
                {
                    var result = JsonSerializer.Deserialize<JsonElement>(content);
                    if (result.TryGetProperty("result", out var txHash))
                    {
                        var hash = txHash.GetString();
                        _logger.LogInformation("Bitcoin withdrawal successful: {TxHash}", hash);
                        await _dltFinalityProjection.ProjectAsync(
                            "bitcoin", "BTC", amount, destinationAddress, hash,
                            $"OVEX-WITHDRAW-{destinationAddress}", "OvexBitcoinService.WithdrawBitcoinAsync");
                        return hash;
                    }
                }
                
                throw new InvalidOperationException($"Bitcoin Core RPC failed: {content}");
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error withdrawing Bitcoin via external node");
                throw;
            }
        }
    }

    public class OvexPurchaseResult
    {
        public bool Success { get; set; }
        public string OperationId { get; set; }
        public string OrderId { get; set; }
        public decimal BtcAcquired { get; set; }
        public decimal TotalCostZar { get; set; }
        public decimal BtcPrice { get; set; }
        public string TransactionHash { get; set; }
        public string Message { get; set; }
        public string PurchaseId => OrderId;
        public decimal BtcAmount => BtcAcquired;
        public decimal ZarAmount => TotalCostZar;
    }

    public class OvexAccountBalance
    {
        public decimal BtcBalance { get; set; }
        public decimal ZarBalance { get; set; }
    }
}
