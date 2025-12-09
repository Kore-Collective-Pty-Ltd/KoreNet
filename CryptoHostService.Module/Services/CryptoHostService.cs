using Microsoft.Extensions.Logging;
using System.Collections.Concurrent;

namespace CryptoHostService.Module.Services;

public class CryptoHostService : ICryptoHostService
{
    private readonly ILogger<CryptoHostService> _logger;
    private readonly IHttpClientFactory _httpClientFactory;
    private readonly ConcurrentDictionary<string, WalletInfo> _wallets = new();
    private readonly ConcurrentDictionary<string, List<CryptoTransaction>> _transactions = new();
    private readonly ConcurrentDictionary<string, ExchangeQuote> _quotes = new();

    public CryptoHostService(ILogger<CryptoHostService> logger, IHttpClientFactory httpClientFactory)
    {
        _logger = logger;
        _httpClientFactory = httpClientFactory;
    }

    public Task<WalletInfo> CreateWalletAsync(WalletCreateRequest request)
    {
        _logger.LogInformation("Creating wallet for user {UserId}", request.UserId);
        
        var walletId = $"WALLET-{Guid.NewGuid():N}".Substring(0, 20);
        var wallet = new WalletInfo(
            walletId, request.UserId, request.WalletName,
            request.SupportedNetworks, DateTime.UtcNow, "Active"
        );

        _wallets[walletId] = wallet;
        _transactions[walletId] = new List<CryptoTransaction>();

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

    public Task<CryptoTransactionResult> SendCryptoAsync(CryptoSendRequest request)
    {
        _logger.LogInformation("Sending {Amount} {Symbol} from wallet {WalletId}", request.Amount, request.Symbol, request.WalletId);
        
        var isProduction = Environment.GetEnvironmentVariable("ASPNETCORE_ENVIRONMENT") == "Production" ||
                          Environment.GetEnvironmentVariable("DOTNET_ENVIRONMENT") == "Production";

        if (isProduction)
        {
            throw new InvalidOperationException(
                "PRODUCTION ERROR: SendCryptoAsync requires real blockchain integration. " +
                "Mock transaction hash generation is not allowed in production. " +
                "Configure real crypto wallet provider for production transfers.");
        }

        // NON-PRODUCTION ONLY: Generate placeholder crypto transaction for development/testing
        _logger.LogWarning("NON-PRODUCTION: Generating placeholder crypto transaction for development/testing");
        var transactionId = $"TX-{Guid.NewGuid():N}".Substring(0, 20);
        var txHash = $"0x{Guid.NewGuid():N}{Guid.NewGuid():N}".Substring(0, 66);
        var fee = request.Symbol switch
        {
            "BTC" => 0.0001m,
            "ETH" => 0.005m,
            "USDT" => 1m,
            _ => 0.01m
        };

        var transaction = new CryptoTransaction(
            transactionId, txHash, "Send",
            request.Amount, request.Symbol, request.Network,
            "Pending", DateTime.UtcNow, null, request.ToAddress, fee, 0
        );

        if (_transactions.TryGetValue(request.WalletId, out var txList))
            txList.Add(transaction);

        return Task.FromResult(new CryptoTransactionResult(
            transactionId, txHash, "Pending",
            request.Amount, request.Symbol, request.Network,
            fee, DateTime.UtcNow
        ));
    }

    public Task<DepositAddress> GenerateDepositAddressAsync(string walletId, string network)
    {
        _logger.LogInformation("Generating deposit address for wallet {WalletId} on {Network}", walletId, network);
        
        var address = network switch
        {
            "Bitcoin" => $"bc1q{Guid.NewGuid():N}".Substring(0, 42),
            "Ethereum" => $"0x{Guid.NewGuid():N}".Substring(0, 42),
            "TRON" => $"T{Guid.NewGuid():N}".Substring(0, 34),
            "Solana" => $"{Guid.NewGuid():N}{Guid.NewGuid():N}".Substring(0, 44),
            _ => $"0x{Guid.NewGuid():N}".Substring(0, 42)
        };

        return Task.FromResult(new DepositAddress(
            walletId, address, network, null, DateTime.UtcNow, null
        ));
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
        _logger.LogInformation("Getting exchange quote for {Amount} {From} to {To}", request.Amount, request.FromSymbol, request.ToSymbol);
        
        var quoteId = $"QUOTE-{Guid.NewGuid():N}".Substring(0, 16);
        var rate = GetExchangeRate(request.FromSymbol, request.ToSymbol);
        var toAmount = request.Amount * rate * 0.995m;
        var fee = request.Amount * 0.005m;

        var quote = new ExchangeQuote(
            quoteId, request.FromSymbol, request.ToSymbol,
            request.Amount, toAmount, rate, fee,
            DateTime.UtcNow.AddMinutes(5)
        );

        _quotes[quoteId] = quote;
        return Task.FromResult(quote);
    }

    public Task<ExchangeResult> ExecuteExchangeAsync(ExchangeExecuteRequest request)
    {
        _logger.LogInformation("Executing exchange for quote {QuoteId}", request.QuoteId);
        
        if (!_quotes.TryGetValue(request.QuoteId, out var quote))
            throw new KeyNotFoundException($"Quote {request.QuoteId} not found");

        var exchangeId = $"EX-{Guid.NewGuid():N}".Substring(0, 16);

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
            var variation = (decimal)(new Random().NextDouble() * 0.1 - 0.05);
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
        
        var stakingId = $"STAKE-{Guid.NewGuid():N}".Substring(0, 16);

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
