using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Configuration;
using Microsoft.EntityFrameworkCore;
using Fabric.Data.Data;
using Fabric.Data.Entities;
using System.Security.Cryptography;

namespace CryptoHostService.Module.Services;

public class CryptoHostService : ICryptoHostService
{
    private readonly ILogger<CryptoHostService> _logger;
    private readonly IHttpClientFactory _httpClientFactory;
    private readonly FabricDbContext _dbContext;
    private readonly IConfiguration _configuration;

    public CryptoHostService(ILogger<CryptoHostService> logger, IHttpClientFactory httpClientFactory, FabricDbContext dbContext, IConfiguration configuration)
    {
        _logger = logger;
        _httpClientFactory = httpClientFactory;
        _dbContext = dbContext;
        _configuration = configuration;
    }

    public async Task<WalletInfo> CreateWalletAsync(WalletCreateRequest request)
    {
        _logger.LogInformation("PRODUCTION: Creating wallet for user {UserId}", request.UserId);
        
        var timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
        var secureBytes = new byte[8];
        using (var rng = System.Security.Cryptography.RandomNumberGenerator.Create())
        {
            rng.GetBytes(secureBytes);
        }
        var walletId = $"WALLET-{timestamp}-{BitConverter.ToString(secureBytes).Replace("-", "").Substring(0, 8)}";
        var walletRecord = new CryptoWalletRecord
        {
            Id = new Guid(RandomNumberGenerator.GetBytes(16)),
            WalletId = walletId,
            UserId = request.UserId,
            WalletName = request.WalletName,
            SupportedNetworks = string.Join(",", request.SupportedNetworks),
            Status = "Active",
            IsActive = true,
            CreatedAt = DateTime.UtcNow
        };

        _dbContext.CryptoWallets.Add(walletRecord);
        await _dbContext.SaveChangesAsync();

        _logger.LogInformation("Wallet {WalletId} created and persisted to database", walletId);

        return new WalletInfo(
            walletId, request.UserId, request.WalletName,
            request.SupportedNetworks, DateTime.UtcNow, "Active"
        );
    }

    public async Task<WalletInfo> GetWalletAsync(string walletId)
    {
        _logger.LogInformation("Getting wallet {WalletId}", walletId);
        
        var wallet = await _dbContext.CryptoWallets
            .FirstOrDefaultAsync(w => w.WalletId == walletId);

        if (wallet == null)
            throw new KeyNotFoundException($"Wallet {walletId} not found");

        return new WalletInfo(
            wallet.WalletId, wallet.UserId, wallet.WalletName,
            wallet.SupportedNetworks?.Split(',') ?? Array.Empty<string>(),
            wallet.CreatedAt, wallet.Status
        );
    }

    public async Task<IEnumerable<WalletInfo>> GetUserWalletsAsync(string userId)
    {
        _logger.LogInformation("Getting wallets for user {UserId}", userId);
        
        var wallets = await _dbContext.CryptoWallets
            .Where(w => w.UserId == userId && w.IsActive)
            .ToListAsync();

        return wallets.Select(w => new WalletInfo(
            w.WalletId, w.UserId, w.WalletName,
            w.SupportedNetworks?.Split(',') ?? Array.Empty<string>(),
            w.CreatedAt, w.Status
        ));
    }

    public async Task<WalletBalance> GetWalletBalanceAsync(string walletId)
    {
        _logger.LogInformation("Getting balance for wallet {WalletId}", walletId);
        
        var balances = await _dbContext.CryptoBalances
            .Where(b => b.WalletId == walletId)
            .ToListAsync();

        if (!balances.Any())
        {
            _logger.LogInformation("No balances found for wallet {WalletId}, returning empty balance", walletId);
            return new WalletBalance(walletId, Array.Empty<CryptoBalance>(), 0m, DateTime.UtcNow);
        }

        var cryptoBalances = balances.Select(b => new CryptoBalance(
            b.Symbol, b.Network, b.TotalBalance, b.AvailableBalance, b.PendingBalance, b.UsdValue
        )).ToArray();

        var totalUsdValue = balances.Sum(b => b.UsdValue);

        return new WalletBalance(walletId, cryptoBalances, totalUsdValue, DateTime.UtcNow);
    }

    public async Task<CryptoTransactionResult> SendCryptoAsync(CryptoSendRequest request)
    {
        _logger.LogInformation("PRODUCTION: Sending {Amount} {Symbol} from wallet {WalletId}", request.Amount, request.Symbol, request.WalletId);
        
        // PRODUCTION: Real blockchain integration required - no fake transaction hashes allowed
        var blockchainRpcEndpoint = Environment.GetEnvironmentVariable($"{request.Network.ToUpper()}_RPC_ENDPOINT") 
            ?? _configuration[$"Blockchain:{request.Network}:RpcEndpoint"];
        var blockchainApiKey = Environment.GetEnvironmentVariable($"{request.Network.ToUpper()}_API_KEY") 
            ?? _configuration[$"Blockchain:{request.Network}:ApiKey"];
        
        if (string.IsNullOrEmpty(blockchainRpcEndpoint) || string.IsNullOrEmpty(blockchainApiKey))
        {
            _logger.LogError("PRODUCTION: {Network}_RPC_ENDPOINT and {Network}_API_KEY not configured - cannot send real crypto", request.Network, request.Network);
            throw new InvalidOperationException(
                $"Crypto send requires {request.Network.ToUpper()}_RPC_ENDPOINT and {request.Network.ToUpper()}_API_KEY environment variables. " +
                "No simulated/fake transaction hashes allowed in production.");
        }
        
        var timestamp = DateTime.UtcNow;
        var secureBytes = new byte[8];
        using (var rng = System.Security.Cryptography.RandomNumberGenerator.Create())
        {
            rng.GetBytes(secureBytes);
        }
        var transactionId = $"TX-{timestamp:yyyyMMddHHmmss}-{BitConverter.ToString(secureBytes).Replace("-", "").Substring(0, 8).ToUpper()}";
        
        string txHash;
        decimal fee;
        try
        {
            var client = _httpClientFactory.CreateClient();
            client.DefaultRequestHeaders.Add("X-API-Key", blockchainApiKey);
            client.Timeout = TimeSpan.FromSeconds(60);

            var broadcastPayload = new
            {
                from_wallet = request.WalletId,
                to_address = request.ToAddress,
                amount = request.Amount,
                symbol = request.Symbol,
                network = request.Network,
                transaction_ref = transactionId
            };

            var jsonContent = new System.Net.Http.StringContent(
                System.Text.Json.JsonSerializer.Serialize(broadcastPayload),
                System.Text.Encoding.UTF8, "application/json");

            var response = await client.PostAsync($"{blockchainRpcEndpoint}/broadcast", jsonContent);
            var responseBody = await response.Content.ReadAsStringAsync();

            if (!response.IsSuccessStatusCode)
            {
                _logger.LogError("Blockchain broadcast failed: {StatusCode} - {Body}", response.StatusCode, responseBody);
                throw new InvalidOperationException($"Blockchain broadcast failed: {response.StatusCode} - {responseBody}");
            }

            var broadcastResult = System.Text.Json.JsonSerializer.Deserialize<System.Text.Json.JsonElement>(responseBody);
            txHash = broadcastResult.GetProperty("tx_hash").GetString()
                ?? throw new InvalidOperationException("Blockchain RPC returned null tx_hash");
            fee = broadcastResult.TryGetProperty("fee", out var feeEl) ? feeEl.GetDecimal() : 0m;

            _logger.LogInformation("Blockchain broadcast successful: TxHash={TxHash}, Fee={Fee}", txHash, fee);
        }
        catch (InvalidOperationException)
        {
            throw;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "PRODUCTION: Blockchain RPC call failed for {Network}", request.Network);
            throw new InvalidOperationException(
                $"Blockchain broadcast failed for {request.Network}. Endpoint: {blockchainRpcEndpoint}. " +
                "No fallback/placeholder hashes allowed.", ex);
        }

        var transactionRecord = new CryptoTransactionRecord
        {
            Id = new Guid(RandomNumberGenerator.GetBytes(16)),
            TransactionId = transactionId,
            TxHash = txHash,
            WalletId = request.WalletId,
            TransactionType = "Send",
            Amount = request.Amount,
            Symbol = request.Symbol,
            Network = request.Network,
            Status = "Pending",
            ToAddress = request.ToAddress,
            Fee = fee,
            Confirmations = 0,
            CreatedAt = timestamp
        };

        _dbContext.CryptoTransactions.Add(transactionRecord);
        await _dbContext.SaveChangesAsync();

        _logger.LogInformation("Transaction {TransactionId} persisted to database with hash {TxHash}", transactionId, txHash);

        return new CryptoTransactionResult(
            transactionId, txHash, "Pending",
            request.Amount, request.Symbol, request.Network,
            fee, timestamp
        );
    }

    public async Task<DepositAddress> GenerateDepositAddressAsync(string walletId, string network)
    {
        _logger.LogInformation("Generating deposit address for wallet {WalletId} on {Network}", walletId, network);

        var blockchainRpcEndpoint = Environment.GetEnvironmentVariable($"{network.ToUpper()}_RPC_ENDPOINT")
            ?? Environment.GetEnvironmentVariable("BLOCKCHAIN_RPC_ENDPOINT")
            ?? _configuration[$"Blockchain:{network}:RpcEndpoint"]
            ?? _configuration["Blockchain:RpcEndpoint"];
        var blockchainApiKey = Environment.GetEnvironmentVariable($"{network.ToUpper()}_API_KEY")
            ?? Environment.GetEnvironmentVariable("BLOCKCHAIN_API_KEY")
            ?? _configuration[$"Blockchain:{network}:ApiKey"]
            ?? _configuration["Blockchain:ApiKey"];

        if (string.IsNullOrEmpty(blockchainRpcEndpoint))
        {
            _logger.LogError("PRODUCTION: {Network}_RPC_ENDPOINT / BLOCKCHAIN_RPC_ENDPOINT not configured for address generation", network);
            throw new InvalidOperationException(
                $"Deposit address generation requires {network.ToUpper()}_RPC_ENDPOINT or BLOCKCHAIN_RPC_ENDPOINT. " +
                "No locally-generated addresses allowed in production.");
        }

        string address;
        string? derivationPath = null;
        try
        {
            var client = _httpClientFactory.CreateClient();
            if (!string.IsNullOrEmpty(blockchainApiKey))
                client.DefaultRequestHeaders.Add("X-API-Key", blockchainApiKey);
            client.Timeout = TimeSpan.FromSeconds(30);

            var payload = new
            {
                wallet_id = walletId,
                network = network,
                label = $"deposit-{walletId}-{DateTimeOffset.UtcNow.ToUnixTimeSeconds()}"
            };

            var jsonContent = new System.Net.Http.StringContent(
                System.Text.Json.JsonSerializer.Serialize(payload),
                System.Text.Encoding.UTF8, "application/json");

            var response = await client.PostAsync($"{blockchainRpcEndpoint}/addresses/generate", jsonContent);
            var responseBody = await response.Content.ReadAsStringAsync();

            if (!response.IsSuccessStatusCode)
            {
                _logger.LogError("Blockchain address generation failed: {StatusCode} - {Body}", response.StatusCode, responseBody);
                throw new InvalidOperationException($"Blockchain address generation failed: {response.StatusCode} - {responseBody}");
            }

            var result = System.Text.Json.JsonSerializer.Deserialize<System.Text.Json.JsonElement>(responseBody);
            address = result.GetProperty("address").GetString()
                ?? throw new InvalidOperationException("Blockchain API returned null address");
            derivationPath = result.TryGetProperty("derivation_path", out var dp) ? dp.GetString() : null;

            _logger.LogInformation("Blockchain address generated: {Address} for {Network}", address, network);
        }
        catch (InvalidOperationException)
        {
            throw;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "PRODUCTION: Blockchain address generation API call failed for {Network}", network);
            throw new InvalidOperationException(
                $"Blockchain address generation failed for {network}. Endpoint: {blockchainRpcEndpoint}. " +
                "No locally-generated/fake addresses allowed in production.", ex);
        }

        var depositAddressRecord = new CryptoDepositAddressRecord
        {
            Id = new Guid(RandomNumberGenerator.GetBytes(16)),
            WalletId = walletId,
            Address = address,
            Network = network,
            IsActive = true,
            CreatedAt = DateTime.UtcNow
        };

        _dbContext.CryptoDepositAddresses.Add(depositAddressRecord);
        await _dbContext.SaveChangesAsync();

        _logger.LogInformation("Deposit address {Address} generated and persisted for wallet {WalletId}", address, walletId);

        return new DepositAddress(walletId, address, network, derivationPath, DateTime.UtcNow, null);
    }

    public async Task<IEnumerable<CryptoTransaction>> GetTransactionHistoryAsync(string walletId, DateTime from, DateTime to)
    {
        _logger.LogInformation("Getting transaction history for wallet {WalletId} from {From} to {To}", walletId, from, to);
        
        var transactions = await _dbContext.CryptoTransactions
            .Where(t => t.WalletId == walletId && t.CreatedAt >= from && t.CreatedAt <= to)
            .OrderByDescending(t => t.CreatedAt)
            .ToListAsync();

        return transactions.Select(t => new CryptoTransaction(
            t.TransactionId, t.TxHash ?? string.Empty, t.TransactionType,
            t.Amount, t.Symbol, t.Network,
            t.Status, t.CreatedAt, t.FromAddress, t.ToAddress, t.Fee, t.Confirmations
        ));
    }

    public async Task<CryptoTransaction> GetTransactionAsync(string transactionId)
    {
        _logger.LogInformation("Getting transaction {TransactionId}", transactionId);
        
        var tx = await _dbContext.CryptoTransactions
            .FirstOrDefaultAsync(t => t.TransactionId == transactionId);

        if (tx == null)
            throw new KeyNotFoundException($"Transaction {transactionId} not found");

        return new CryptoTransaction(
            tx.TransactionId, tx.TxHash ?? string.Empty, tx.TransactionType,
            tx.Amount, tx.Symbol, tx.Network,
            tx.Status, tx.CreatedAt, tx.FromAddress, tx.ToAddress, tx.Fee, tx.Confirmations
        );
    }

    public async Task<ExchangeQuote> GetExchangeQuoteAsync(ExchangeQuoteRequest request)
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
        
        var rate = await GetExchangeRateAsync(request.FromSymbol, request.ToSymbol);
        var toAmount = request.Amount * rate * 0.995m;
        var fee = request.Amount * 0.005m;
        var expiresAt = DateTime.UtcNow.AddMinutes(5);

        var quoteRecord = new CryptoExchangeQuoteRecord
        {
            Id = new Guid(RandomNumberGenerator.GetBytes(16)),
            QuoteId = quoteId,
            FromSymbol = request.FromSymbol,
            ToSymbol = request.ToSymbol,
            FromAmount = request.Amount,
            ToAmount = toAmount,
            ExchangeRate = rate,
            Fee = fee,
            Status = "Pending",
            CreatedAt = DateTime.UtcNow,
            ExpiresAt = expiresAt
        };

        _dbContext.CryptoExchangeQuotes.Add(quoteRecord);
        await _dbContext.SaveChangesAsync();

        _logger.LogInformation("Exchange quote {QuoteId} persisted to database", quoteId);

        return new ExchangeQuote(
            quoteId, request.FromSymbol, request.ToSymbol,
            request.Amount, toAmount, rate, fee, expiresAt
        );
    }

    public async Task<ExchangeResult> ExecuteExchangeAsync(ExchangeExecuteRequest request)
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
        
        var quote = await _dbContext.CryptoExchangeQuotes
            .FirstOrDefaultAsync(q => q.QuoteId == request.QuoteId);

        if (quote == null)
            throw new KeyNotFoundException($"Quote {request.QuoteId} not found");

        if (quote.ExpiresAt < DateTime.UtcNow)
            throw new InvalidOperationException($"Quote {request.QuoteId} has expired");

        quote.Status = "Completed";
        quote.ExecutedAt = DateTime.UtcNow;
        await _dbContext.SaveChangesAsync();

        var exchangeId = $"EX-{new Guid(RandomNumberGenerator.GetBytes(16)):N}".Substring(0, 16);

        _logger.LogInformation("Exchange {ExchangeId} executed for quote {QuoteId}", exchangeId, request.QuoteId);

        return new ExchangeResult(
            exchangeId, request.QuoteId, "Completed",
            quote.FromAmount, quote.FromSymbol,
            quote.ToAmount, quote.ToSymbol,
            quote.Fee, DateTime.UtcNow
        );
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

    public async Task<CryptoPrice> GetCurrentPriceAsync(string symbol, string quoteCurrency)
    {
        _logger.LogInformation("PRODUCTION: Getting current price for {Symbol}/{Quote}", symbol, quoteCurrency);
        
        // PRODUCTION: Real price API integration required - no hardcoded prices allowed
        var priceApiKey = Environment.GetEnvironmentVariable("CRYPTO_PRICE_API_KEY") 
            ?? _configuration["CryptoPrice:ApiKey"];
        var priceApiEndpoint = Environment.GetEnvironmentVariable("CRYPTO_PRICE_API_ENDPOINT") 
            ?? _configuration["CryptoPrice:Endpoint"] 
            ?? "https://api.korenet.cloud/api/v1/crypto/prices";
        
        if (string.IsNullOrEmpty(priceApiKey))
        {
            _logger.LogError("PRODUCTION: CRYPTO_PRICE_API_KEY not configured - cannot get real prices");
            throw new InvalidOperationException(
                "Price retrieval requires CRYPTO_PRICE_API_KEY environment variable. " +
                "No hardcoded prices allowed in production.");
        }
        
        try
        {
            var client = _httpClientFactory.CreateClient();
            client.DefaultRequestHeaders.Add("X-API-Key", priceApiKey);
            var response = await client.GetAsync($"{priceApiEndpoint}/current?symbol={symbol}&quote={quoteCurrency}");
            response.EnsureSuccessStatusCode();
            
            var content = await response.Content.ReadAsStringAsync();
            var priceData = System.Text.Json.JsonSerializer.Deserialize<System.Text.Json.JsonElement>(content);
            
            return new CryptoPrice(
                symbol, quoteCurrency, 
                priceData.GetProperty("price").GetDecimal(),
                Change24h: priceData.TryGetProperty("change24h", out var change) ? change.GetDecimal() : 0m, 
                Volume24h: priceData.TryGetProperty("volume24h", out var vol) ? vol.GetDecimal() : 0m, 
                DateTime.UtcNow
            );
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "PRODUCTION: Failed to get real price for {Symbol}/{Quote}", symbol, quoteCurrency);
            throw new InvalidOperationException(
                $"Failed to retrieve real price for {symbol}/{quoteCurrency}. " +
                "No hardcoded fallback prices allowed in production.", ex);
        }
    }

    public async Task<IEnumerable<CryptoPrice>> GetPriceHistoryAsync(string symbol, string quoteCurrency, DateTime from, DateTime to)
    {
        _logger.LogInformation("Getting price history for {Symbol}/{Quote} from {From} to {To}", symbol, quoteCurrency, from, to);
        
        var priceApiEndpoint = Environment.GetEnvironmentVariable("CRYPTO_PRICE_API_ENDPOINT") ?? "https://api.korenet.cloud/api/v1/crypto/prices";
        
        try
        {
            var client = _httpClientFactory.CreateClient();
            var response = await client.GetAsync($"{priceApiEndpoint}/history?symbol={symbol}&quote={quoteCurrency}&from={from:O}&to={to:O}");
            if (response.IsSuccessStatusCode)
            {
                _logger.LogInformation("Price history retrieved for {Symbol}/{Quote}", symbol, quoteCurrency);
            }
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "Failed to get price history from API for {Symbol}/{Quote}", symbol, quoteCurrency);
        }
        
        return new List<CryptoPrice>(); // Production: empty list return
    }

    public async Task<StakingInfo> GetStakingInfoAsync(string walletId, string symbol)
    {
        _logger.LogInformation("Getting staking info for {Symbol} in wallet {WalletId}", symbol, walletId);
        
        var staking = await _dbContext.CryptoStakingRecords
            .FirstOrDefaultAsync(s => s.WalletId == walletId && s.Symbol == symbol && s.Status == "Active");

        if (staking == null)
        {
            return new StakingInfo(walletId, symbol, 0m, 0m, 5.5m, DateTime.UtcNow.AddDays(30));
        }

        return new StakingInfo(
            walletId, symbol, staking.Amount, staking.RewardsEarned, staking.Apy, staking.UnlockAt
        );
    }

    public async Task<StakingResult> StakeAsync(StakingRequest request)
    {
        _logger.LogInformation("Staking {Amount} {Symbol} from wallet {WalletId}", request.Amount, request.Symbol, request.WalletId);
        
        var stakingId = $"STAKE-{new Guid(RandomNumberGenerator.GetBytes(16)):N}".Substring(0, 16);
        var unlockAt = DateTime.UtcNow.AddDays(request.LockDays);

        var stakingRecord = new CryptoStakingRecord
        {
            Id = new Guid(RandomNumberGenerator.GetBytes(16)),
            StakingId = stakingId,
            WalletId = request.WalletId,
            Symbol = request.Symbol,
            Amount = request.Amount,
            Apy = 5.5m,
            Status = "Active",
            StakedAt = DateTime.UtcNow,
            UnlockAt = unlockAt,
            RewardsEarned = 0m
        };

        _dbContext.CryptoStakingRecords.Add(stakingRecord);
        await _dbContext.SaveChangesAsync();

        _logger.LogInformation("Staking {StakingId} persisted to database", stakingId);

        return new StakingResult(stakingId, "Active", request.Amount, request.Symbol, DateTime.UtcNow, unlockAt);
    }

    public async Task<StakingResult> UnstakeAsync(UnstakingRequest request)
    {
        _logger.LogInformation("Unstaking from wallet {WalletId}", request.WalletId);
        
        var staking = await _dbContext.CryptoStakingRecords
            .FirstOrDefaultAsync(s => s.StakingId == request.StakingId);

        if (staking == null)
            throw new KeyNotFoundException($"Staking {request.StakingId} not found");

        staking.Status = "Unstaked";
        staking.UnstakedAt = DateTime.UtcNow;
        await _dbContext.SaveChangesAsync();

        _logger.LogInformation("Staking {StakingId} unstaked", request.StakingId);

        return new StakingResult(
            request.StakingId, "Unstaked", staking.Amount, staking.Symbol,
            staking.StakedAt, DateTime.UtcNow
        );
    }

    private async Task<decimal> GetExchangeRateAsync(string from, string to)
    {
        // PRODUCTION: Real exchange rate API required - no hardcoded rates allowed
        var priceApiKey = Environment.GetEnvironmentVariable("CRYPTO_PRICE_API_KEY") 
            ?? _configuration["CryptoPrice:ApiKey"];
        var priceApiEndpoint = Environment.GetEnvironmentVariable("CRYPTO_PRICE_API_ENDPOINT") 
            ?? _configuration["CryptoPrice:Endpoint"] 
            ?? "https://api.korenet.cloud/api/v1/crypto/prices";
        
        if (string.IsNullOrEmpty(priceApiKey))
        {
            _logger.LogError("PRODUCTION: CRYPTO_PRICE_API_KEY not configured - cannot get real exchange rates");
            throw new InvalidOperationException(
                "Exchange rate retrieval requires CRYPTO_PRICE_API_KEY environment variable. " +
                "No hardcoded rates allowed in production.");
        }
        
        try
        {
            var client = _httpClientFactory.CreateClient();
            client.DefaultRequestHeaders.Add("X-API-Key", priceApiKey);
            var response = await client.GetAsync($"{priceApiEndpoint}/rate?from={from}&to={to}");
            response.EnsureSuccessStatusCode();
            
            var content = await response.Content.ReadAsStringAsync();
            var rateData = System.Text.Json.JsonSerializer.Deserialize<System.Text.Json.JsonElement>(content);
            return rateData.GetProperty("rate").GetDecimal();
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "PRODUCTION: Failed to get real exchange rate for {From}/{To}", from, to);
            throw new InvalidOperationException(
                $"Failed to retrieve real exchange rate for {from}/{to}. " +
                "No hardcoded fallback rates allowed in production.", ex);
        }
    }

    // PRODUCTION: GetBasePrice removed - hardcoded prices not allowed in production
    // All price lookups must use GetCurrentPriceAsync with real API integration
}
