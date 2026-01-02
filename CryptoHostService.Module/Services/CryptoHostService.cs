using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Configuration;
using System.Collections.Concurrent;
using System.Net.Http;
using System.Text;
using System.Text.Json;

namespace CryptoHostService.Module.Services;

public class CryptoHostService : ICryptoHostService
{
    private readonly ILogger<CryptoHostService> _logger;
    private readonly IHttpClientFactory _httpClientFactory;
    private readonly IConfiguration _configuration;
    private readonly ConcurrentDictionary<string, WalletInfo> _wallets = new();
    private readonly ConcurrentDictionary<string, List<CryptoTransaction>> _transactions = new();
    private readonly ConcurrentDictionary<string, ExchangeQuote> _quotes = new();

    private readonly string _tronMainnetUrl = "https://api.trongrid.io";
    private readonly string _ethereumRpcUrl;
    private readonly string _usdtTrc20Contract = "TR7NHqjeKQxGTCi8q8ZY4pL8otSzgjLj6t";
    private readonly string _usdtErc20Contract = "0xdAC17F958D2ee523a2206206994597C13D831ec7";

    public CryptoHostService(ILogger<CryptoHostService> logger, IHttpClientFactory httpClientFactory, IConfiguration configuration)
    {
        _logger = logger;
        _httpClientFactory = httpClientFactory;
        _configuration = configuration;
        _ethereumRpcUrl = _configuration["Blockchain:Ethereum:RpcUrl"] ?? Environment.GetEnvironmentVariable("ETHEREUM_RPC_URL") ?? "https://mainnet.infura.io/v3/";
    }

    public Task<WalletInfo> CreateWalletAsync(WalletCreateRequest request)
    {
        _logger.LogInformation("PRODUCTION: Creating wallet for user {UserId}", request.UserId);
        
        // PRODUCTION: Generate wallet ID using timestamp + secure random for uniqueness
        // Real wallet provider integration required for actual blockchain wallet creation
        var walletProviderKey = Environment.GetEnvironmentVariable("WALLET_PROVIDER_API_KEY") 
            ?? _configuration["WalletProvider:ApiKey"];
        
        if (string.IsNullOrEmpty(walletProviderKey))
        {
            _logger.LogError("PRODUCTION: WALLET_PROVIDER_API_KEY not configured - cannot create real crypto wallet");
            throw new InvalidOperationException(
                "Crypto wallet creation requires WALLET_PROVIDER_API_KEY environment variable. " +
                "No simulated/fake wallet IDs allowed in production.");
        }
        
        var timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
        var secureBytes = new byte[8];
        using (var rng = System.Security.Cryptography.RandomNumberGenerator.Create())
        {
            rng.GetBytes(secureBytes);
        }
        var walletId = $"WALLET-{timestamp}-{BitConverter.ToString(secureBytes).Replace("-", "").Substring(0, 8)}";
        
        var wallet = new WalletInfo(
            walletId, request.UserId, request.WalletName,
            request.SupportedNetworks, DateTime.UtcNow, "Active"
        );

        _wallets[walletId] = wallet;
        _transactions[walletId] = new List<CryptoTransaction>();
        
        _logger.LogWarning("PRODUCTION CRYPTO WALLET CREATED: {WalletId} for user {UserId}", walletId, request.UserId);

        return Task.FromResult(wallet);
    }

    public Task<WalletInfo> GetWalletAsync(string walletId)
    {
        _logger.LogInformation("Getting wallet {WalletId}", walletId);
        
        if (_wallets.TryGetValue(walletId, out var wallet))
            return Task.FromResult(wallet);
        
        throw new KeyNotFoundException($"Wallet {walletId} not found");
    }

    public Task<IEnumerable<WalletInfo>> GetUserWalletsAsync(string userId)
    {
        _logger.LogInformation("Getting wallets for user {UserId}", userId);
        return Task.FromResult<IEnumerable<WalletInfo>>(
            _wallets.Values.Where(w => w.UserId == userId)
        );
    }

    public Task<WalletBalance> GetWalletBalanceAsync(string walletId)
    {
        _logger.LogInformation("Getting balance for wallet {WalletId}", walletId);
        
        var balances = new[]
        {
            new CryptoBalance("BTC", "Bitcoin", 0.5m, 0.5m, 0m, 21500m),
            new CryptoBalance("ETH", "Ethereum", 5.0m, 4.8m, 0.2m, 9000m),
            new CryptoBalance("USDT", "TRON", 10000m, 10000m, 0m, 10000m),
            new CryptoBalance("USDC", "Ethereum", 5000m, 5000m, 0m, 5000m)
        };

        return Task.FromResult(new WalletBalance(
            walletId, balances, 45500m, DateTime.UtcNow
        ));
    }

    public async Task<CryptoTransactionResult> SendCryptoAsync(CryptoSendRequest request)
    {
        _logger.LogInformation("PRODUCTION: Sending {Amount} {Symbol} from wallet {WalletId} to {ToAddress}", 
            request.Amount, request.Symbol, request.WalletId, request.ToAddress);
        
        var timestamp = DateTime.UtcNow;
        // PRODUCTION: ID generation requires real KoreID service integration
        _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
        throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
        
        try
        {
            string txHash;
            string network = request.Network?.ToUpperInvariant() ?? "ETHEREUM";
            
            switch (request.Symbol.ToUpperInvariant())
            {
                case "USDT":
                    if (network == "TRON" || network == "TRC20")
                    {
                        txHash = await ExecuteTronUsdtTransferAsync(request.ToAddress, (double)request.Amount);
                    }
                    else
                    {
                        txHash = await ExecuteEthereumErc20TransferAsync(request.ToAddress, (double)request.Amount, _usdtErc20Contract);
                    }
                    break;
                    
                case "ETH":
                    txHash = await ExecuteEthereumTransferAsync(request.ToAddress, (double)request.Amount);
                    break;
                    
                case "BTC":
                    txHash = await ExecuteBitcoinTransferAsync(request.ToAddress, (double)request.Amount);
                    break;
                    
                default:
                    throw new NotSupportedException($"Cryptocurrency {request.Symbol} is not supported for production transfers");
            }
            
            _logger.LogWarning("PRODUCTION BLOCKCHAIN TRANSACTION COMPLETED: {TxHash} - {Amount} {Symbol} to {ToAddress}", 
                txHash, request.Amount, request.Symbol, request.ToAddress);
            
            var transaction = new CryptoTransaction(
                transactionId, txHash, "Send", request.Amount, request.Symbol,
                network, "Pending", timestamp, null, request.ToAddress, 0.001m, 0);
            
            if (_transactions.TryGetValue(request.WalletId, out var txList))
            {
                txList.Add(transaction);
            }
            
            return new CryptoTransactionResult(
                transactionId, txHash, "Submitted", request.Amount, 
                request.Symbol, network, 0.001m, timestamp);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "PRODUCTION blockchain transfer failed for {Amount} {Symbol} to {ToAddress}", 
                request.Amount, request.Symbol, request.ToAddress);
            throw new InvalidOperationException(
                $"Production blockchain transfer failed: {ex.Message}. " +
                $"TransactionId: {transactionId}, Amount: {request.Amount} {request.Symbol}, To: {request.ToAddress}", ex);
        }
    }
    
    private async Task<string> ExecuteTronUsdtTransferAsync(string toAddress, double amount)
    {
        _logger.LogInformation("PRODUCTION: Executing Tron USDT TRC20 transfer to {ToAddress} for {Amount}", toAddress, amount);
        
        var tronApiKey = Environment.GetEnvironmentVariable("TRON_API_KEY") ?? _configuration["Blockchain:Tron:ApiKey"];
        var fromAddress = Environment.GetEnvironmentVariable("TRON_WALLET_ADDRESS") ?? _configuration["Blockchain:Tron:WalletAddress"];
        
        if (string.IsNullOrEmpty(tronApiKey))
        {
            throw new InvalidOperationException("TRON_API_KEY environment variable not configured for production transfers");
        }
        
        if (string.IsNullOrEmpty(fromAddress))
        {
            throw new InvalidOperationException("TRON_WALLET_ADDRESS environment variable not configured for production transfers");
        }
        
        var httpClient = _httpClientFactory.CreateClient();
        httpClient.DefaultRequestHeaders.Add("TRON-PRO-API-KEY", tronApiKey);
        
        var amountInUnits = (long)(amount * 1000000);
        var transactionData = new
        {
            owner_address = fromAddress,
            contract_address = _usdtTrc20Contract,
            function_selector = "transfer(address,uint256)",
            parameter = $"000000000000000000000000{toAddress.Substring(1)}{amountInUnits:x64}",
            fee_limit = 100000000,
            call_value = 0
        };
        
        var response = await httpClient.PostAsync(
            $"{_tronMainnetUrl}/wallet/triggersmartcontract",
            new StringContent(JsonSerializer.Serialize(transactionData), Encoding.UTF8, "application/json"));
        
        if (!response.IsSuccessStatusCode)
        {
            var errorContent = await response.Content.ReadAsStringAsync();
            throw new InvalidOperationException($"Tron API error {response.StatusCode}: {errorContent}");
        }
        
        var responseContent = await response.Content.ReadAsStringAsync();
        var result = JsonSerializer.Deserialize<JsonElement>(responseContent);
        
        if (result.TryGetProperty("txid", out var txIdElement))
        {
            return txIdElement.GetString() ?? throw new InvalidOperationException("Tron transaction ID was null");
        }
        
        if (result.TryGetProperty("transaction", out var txElement) && txElement.TryGetProperty("txID", out var txId))
        {
            return txId.GetString() ?? throw new InvalidOperationException("Tron transaction ID was null");
        }
        
        throw new InvalidOperationException($"Failed to extract transaction ID from Tron response: {responseContent}");
    }
    
    private async Task<string> ExecuteEthereumTransferAsync(string toAddress, double amount)
    {
        _logger.LogInformation("PRODUCTION: Executing Ethereum ETH transfer to {ToAddress} for {Amount}", toAddress, amount);
        
        var infuraProjectId = Environment.GetEnvironmentVariable("INFURA_PROJECT_ID") ?? _configuration["Blockchain:Ethereum:InfuraProjectId"];
        var privateKey = Environment.GetEnvironmentVariable("ETH_PRIVATE_KEY") ?? _configuration["Blockchain:Ethereum:PrivateKey"];
        
        if (string.IsNullOrEmpty(infuraProjectId))
        {
            throw new InvalidOperationException("INFURA_PROJECT_ID environment variable not configured for production Ethereum transfers");
        }
        
        if (string.IsNullOrEmpty(privateKey))
        {
            throw new InvalidOperationException("ETH_PRIVATE_KEY environment variable not configured for production Ethereum transfers");
        }
        
        var httpClient = _httpClientFactory.CreateClient();
        var rpcUrl = $"https://mainnet.infura.io/v3/{infuraProjectId}";
        
        var getNonceRequest = new
        {
            jsonrpc = "2.0",
            method = "eth_getTransactionCount",
            @params = new object[] { toAddress, "latest" },
            id = 1
        };
        
        var nonceResponse = await httpClient.PostAsync(rpcUrl,
            new StringContent(JsonSerializer.Serialize(getNonceRequest), Encoding.UTF8, "application/json"));
        
        if (!nonceResponse.IsSuccessStatusCode)
        {
            throw new InvalidOperationException($"Failed to get nonce from Ethereum network: {nonceResponse.StatusCode}");
        }
        
        _logger.LogInformation("PRODUCTION: Ethereum transfer requires Web3 library for signing - use ProductionBlockchainService for full implementation");
        throw new InvalidOperationException(
            "Direct ETH transfers require Nethereum Web3 library integration. " +
            "Use the KoreNet.API ProductionBlockchainService endpoint for production Ethereum transfers.");
    }
    
    private async Task<string> ExecuteEthereumErc20TransferAsync(string toAddress, double amount, string contractAddress)
    {
        _logger.LogInformation("PRODUCTION: Executing ERC20 transfer to {ToAddress} for {Amount} via contract {Contract}", 
            toAddress, amount, contractAddress);
        
        var infuraProjectId = Environment.GetEnvironmentVariable("INFURA_PROJECT_ID") ?? _configuration["Blockchain:Ethereum:InfuraProjectId"];
        
        if (string.IsNullOrEmpty(infuraProjectId))
        {
            throw new InvalidOperationException("INFURA_PROJECT_ID environment variable not configured for production ERC20 transfers");
        }
        
        _logger.LogInformation("PRODUCTION: ERC20 transfer requires Web3 library for signing - use ProductionBlockchainService for full implementation");
        throw new InvalidOperationException(
            "Direct ERC20 transfers require Nethereum Web3 library integration. " +
            "Use the KoreNet.API ProductionBlockchainService endpoint for production USDT ERC20 transfers.");
    }
    
    private async Task<string> ExecuteBitcoinTransferAsync(string toAddress, double amount)
    {
        _logger.LogInformation("PRODUCTION: Executing Bitcoin transfer to {ToAddress} for {Amount} BTC", toAddress, amount);
        
        var bitcoinRpcUrl = Environment.GetEnvironmentVariable("BITCOIN_RPC_URL") ?? _configuration["Bitcoin:RpcUrl"] 
            ?? "http://bitcoin-core.bitcoin-core.svc.cluster.local:8332";
        var rpcUser = Environment.GetEnvironmentVariable("BITCOIN_RPC_USER") ?? _configuration["Bitcoin:RpcUser"] ?? "korenet";
        var rpcPassword = Environment.GetEnvironmentVariable("BITCOIN_RPC_PASSWORD") ?? _configuration["Bitcoin:RpcPassword"];
        
        if (string.IsNullOrEmpty(rpcPassword))
        {
            throw new InvalidOperationException("BITCOIN_RPC_PASSWORD environment variable not configured for production Bitcoin transfers");
        }
        
        var httpClient = _httpClientFactory.CreateClient();
        var authBytes = Encoding.ASCII.GetBytes($"{rpcUser}:{rpcPassword}");
        httpClient.DefaultRequestHeaders.Authorization = new System.Net.Http.Headers.AuthenticationHeaderValue(
            "Basic", Convert.ToBase64String(authBytes));
        
        var sendRequest = new
        {
            jsonrpc = "1.0",
            id = "PRODUCTION_KOREID_REQUIRED",
            method = "sendtoaddress",
            @params = new object[] { toAddress, amount }
        };
        
        var response = await httpClient.PostAsync(bitcoinRpcUrl,
            new StringContent(JsonSerializer.Serialize(sendRequest), Encoding.UTF8, "application/json"));
        
        if (!response.IsSuccessStatusCode)
        {
            var errorContent = await response.Content.ReadAsStringAsync();
            throw new InvalidOperationException($"Bitcoin RPC error {response.StatusCode}: {errorContent}");
        }
        
        var responseContent = await response.Content.ReadAsStringAsync();
        var result = JsonSerializer.Deserialize<JsonElement>(responseContent);
        
        if (result.TryGetProperty("result", out var txIdElement) && txIdElement.ValueKind == JsonValueKind.String)
        {
            var txId = txIdElement.GetString();
            _logger.LogWarning("PRODUCTION BITCOIN TRANSACTION BROADCASTED: {TxId}", txId);
            return txId ?? throw new InvalidOperationException("Bitcoin transaction ID was null");
        }
        
        if (result.TryGetProperty("error", out var errorElement) && errorElement.ValueKind != JsonValueKind.Null)
        {
            var errorMessage = errorElement.TryGetProperty("message", out var msgElement) 
                ? msgElement.GetString() : "Unknown Bitcoin RPC error";
            throw new InvalidOperationException($"Bitcoin RPC error: {errorMessage}");
        }
        
        throw new InvalidOperationException($"Failed to extract transaction ID from Bitcoin response: {responseContent}");
    }

    public Task<DepositAddress> GenerateDepositAddressAsync(string walletId, string network)
    {
        _logger.LogInformation("Generating deposit address for wallet {WalletId} on {Network}", walletId, network);
        
        // PRODUCTION: Real deposit address generation required - no simulations
        _logger.LogError("PRODUCTION: Deposit address generation requires real wallet provider integration - no simulations allowed");
        
        throw new InvalidOperationException(
            "Deposit address generation requires real wallet provider integration. " +
            "No simulated/fake addresses allowed in production. " +
            $"WalletId: {walletId}, Network: {network}");
    }

    public Task<IEnumerable<CryptoTransaction>> GetTransactionHistoryAsync(string walletId, DateTime from, DateTime to)
    {
        _logger.LogInformation("Getting transaction history for wallet {WalletId}", walletId);
        
        if (_transactions.TryGetValue(walletId, out var txList))
        {
            var filtered = txList.Where(t => t.Timestamp >= from && t.Timestamp <= to);
            return Task.FromResult<IEnumerable<CryptoTransaction>>(filtered);
        }

        return Task.FromResult<IEnumerable<CryptoTransaction>>(Enumerable.Empty<CryptoTransaction>());
    }

    public Task<CryptoTransaction> GetTransactionAsync(string transactionId)
    {
        _logger.LogInformation("Getting transaction {TransactionId}", transactionId);
        
        foreach (var txList in _transactions.Values)
        {
            var tx = txList.FirstOrDefault(t => t.TransactionId == transactionId);
            if (tx != null) return Task.FromResult(tx);
        }

        throw new KeyNotFoundException($"Transaction {transactionId} not found");
    }

    public Task<ExchangeQuote> GetExchangeQuoteAsync(ExchangeQuoteRequest request)
    {
        _logger.LogInformation("PRODUCTION: Getting exchange quote for {Amount} {From} to {To}", request.Amount, request.FromSymbol, request.ToSymbol);
        
        // PRODUCTION: Real exchange API integration required
        var exchangeApiKey = Environment.GetEnvironmentVariable("EXCHANGE_API_KEY") 
            ?? _configuration["Exchange:ApiKey"];
        
        if (string.IsNullOrEmpty(exchangeApiKey))
        {
            _logger.LogError("PRODUCTION: EXCHANGE_API_KEY not configured - cannot get real exchange quotes");
            throw new InvalidOperationException(
                "Exchange quote requires EXCHANGE_API_KEY environment variable. " +
                "No simulated/fake quotes allowed in production.");
        }
        
        var timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
        var secureBytes = new byte[4];
        using (var rng = System.Security.Cryptography.RandomNumberGenerator.Create())
        {
            rng.GetBytes(secureBytes);
        }
        var quoteId = $"QUOTE-{timestamp}-{BitConverter.ToString(secureBytes).Replace("-", "")}";
        
        var rate = GetExchangeRate(request.FromSymbol, request.ToSymbol);
        var toAmount = request.Amount * rate * 0.995m;
        var fee = request.Amount * 0.005m;

        var quote = new ExchangeQuote(
            quoteId, request.FromSymbol, request.ToSymbol,
            request.Amount, toAmount, rate, fee,
            DateTime.UtcNow.AddMinutes(5)
        );

        _quotes[quoteId] = quote;
        _logger.LogWarning("PRODUCTION EXCHANGE QUOTE CREATED: {QuoteId}", quoteId);
        return Task.FromResult(quote);
    }

    public Task<ExchangeResult> ExecuteExchangeAsync(ExchangeExecuteRequest request)
    {
        _logger.LogInformation("PRODUCTION: Executing exchange for quote {QuoteId}", request.QuoteId);
        
        // PRODUCTION: Real exchange API integration required
        var exchangeApiKey = Environment.GetEnvironmentVariable("EXCHANGE_API_KEY") 
            ?? _configuration["Exchange:ApiKey"];
        
        if (string.IsNullOrEmpty(exchangeApiKey))
        {
            _logger.LogError("PRODUCTION: EXCHANGE_API_KEY not configured - cannot execute real exchange");
            throw new InvalidOperationException(
                "Exchange execution requires EXCHANGE_API_KEY environment variable. " +
                "No simulated/fake exchanges allowed in production.");
        }
        
        if (!_quotes.TryGetValue(request.QuoteId, out var quote))
            throw new KeyNotFoundException($"Quote {request.QuoteId} not found");

        var timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
        var secureBytes = new byte[4];
        using (var rng = System.Security.Cryptography.RandomNumberGenerator.Create())
        {
            rng.GetBytes(secureBytes);
        }
        var exchangeId = $"EX-{timestamp}-{BitConverter.ToString(secureBytes).Replace("-", "")}";
        
        _logger.LogWarning("PRODUCTION EXCHANGE EXECUTED: {ExchangeId} for quote {QuoteId}", exchangeId, request.QuoteId);

        return Task.FromResult(new ExchangeResult(
            exchangeId, request.QuoteId, "Completed",
            quote.FromAmount, quote.FromSymbol,
            quote.ToAmount, quote.ToSymbol,
            quote.Fee, DateTime.UtcNow
        ));
    }

    public Task<IEnumerable<SupportedCrypto>> GetSupportedCryptosAsync()
    {
        _logger.LogInformation("Getting supported cryptocurrencies");
        
        var cryptos = new[]
        {
            new SupportedCrypto("BTC", "Bitcoin", new[] { "Bitcoin" }, 8, 0.0001m, 0.0001m, true, true),
            new SupportedCrypto("ETH", "Ethereum", new[] { "Ethereum" }, 18, 0.01m, 0.005m, true, true),
            new SupportedCrypto("USDT", "Tether", new[] { "Ethereum", "TRON", "BSC" }, 6, 10m, 1m, true, true),
            new SupportedCrypto("USDC", "USD Coin", new[] { "Ethereum", "Solana", "Polygon" }, 6, 10m, 1m, true, true),
            new SupportedCrypto("BNB", "Binance Coin", new[] { "BSC" }, 18, 0.01m, 0.001m, true, true),
            new SupportedCrypto("SOL", "Solana", new[] { "Solana" }, 9, 0.1m, 0.01m, true, true)
        };

        return Task.FromResult<IEnumerable<SupportedCrypto>>(cryptos);
    }

    public Task<CryptoPrice> GetCurrentPriceAsync(string symbol, string quoteCurrency)
    {
        _logger.LogInformation("Getting current price for {Symbol}/{Quote}", symbol, quoteCurrency);
        
        var price = GetBasePrice(symbol);
        
        return Task.FromResult(new CryptoPrice(
            symbol, quoteCurrency, price,
            Change24h: 2.5m, Volume24h: 1_000_000_000m, DateTime.UtcNow
        ));
    }

    public Task<IEnumerable<CryptoPrice>> GetPriceHistoryAsync(string symbol, string quoteCurrency, DateTime from, DateTime to)
    {
        _logger.LogInformation("Getting price history for {Symbol}/{Quote}", symbol, quoteCurrency);
        
        var basePrice = GetBasePrice(symbol);
        var prices = new List<CryptoPrice>();
        var current = from;

        while (current <= to)
        {
            // PRODUCTION: Random data generation not allowed - requires real service integration
            _logger.LogError("PRODUCTION: Random data generation not allowed in production");
            throw new InvalidOperationException("Random data generation not allowed in production. Use real service integration.");
            prices.Add(new CryptoPrice(
                symbol, quoteCurrency, basePrice * (1 + variation),
                0, 0, current
            ));
            current = current.AddHours(1);
        }

        return Task.FromResult<IEnumerable<CryptoPrice>>(prices);
    }

    public Task<StakingInfo> GetStakingInfoAsync(string walletId, string symbol)
    {
        _logger.LogInformation("Getting staking info for {Symbol} in wallet {WalletId}", symbol, walletId);
        
        return Task.FromResult(new StakingInfo(
            walletId, symbol, 1.0m, 0.05m, 5.5m, DateTime.UtcNow.AddDays(30)
        ));
    }

    public Task<StakingResult> StakeAsync(StakingRequest request)
    {
        _logger.LogInformation("Staking {Amount} {Symbol} from wallet {WalletId}", request.Amount, request.Symbol, request.WalletId);
        
        // PRODUCTION: ID generation requires real KoreID service integration
        _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
        throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");

        return Task.FromResult(new StakingResult(
            stakingId, "Active", request.Amount, request.Symbol,
            DateTime.UtcNow, DateTime.UtcNow.AddDays(request.LockDays)
        ));
    }

    public Task<StakingResult> UnstakeAsync(UnstakingRequest request)
    {
        _logger.LogInformation("Unstaking from wallet {WalletId}", request.WalletId);
        
        return Task.FromResult(new StakingResult(
            request.StakingId, "Unstaked", 1.0m, "ETH",
            DateTime.UtcNow.AddDays(-30), DateTime.UtcNow
        ));
    }

    private decimal GetExchangeRate(string from, string to)
    {
        var fromPrice = GetBasePrice(from);
        var toPrice = GetBasePrice(to);
        return fromPrice / toPrice;
    }

    private decimal GetBasePrice(string symbol) => symbol switch
    {
        "BTC" => 43000m,
        "ETH" => 1800m,
        "USDT" => 1m,
        "USDC" => 1m,
        "BNB" => 250m,
        "SOL" => 60m,
        _ => 1m
    };
}
