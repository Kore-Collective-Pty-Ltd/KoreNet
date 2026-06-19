namespace CryptoHostService.Module.Services;

public interface ICryptoHostService
{
    Task<WalletInfo> CreateWalletAsync(WalletCreateRequest request);
    Task<WalletInfo> GetWalletAsync(string walletId);
    Task<IEnumerable<WalletInfo>> GetUserWalletsAsync(string userId);
    Task<WalletBalance> GetWalletBalanceAsync(string walletId);
    Task<CryptoTransactionResult> SendCryptoAsync(CryptoSendRequest request);
    Task<DepositAddress> GenerateDepositAddressAsync(string walletId, string network);
    Task<IEnumerable<CryptoTransaction>> GetTransactionHistoryAsync(string walletId, DateTime from, DateTime to);
    Task<CryptoTransaction> GetTransactionAsync(string transactionId);
    Task<ExchangeQuote> GetExchangeQuoteAsync(ExchangeQuoteRequest request);
    Task<ExchangeResult> ExecuteExchangeAsync(ExchangeExecuteRequest request);
    Task<IEnumerable<SupportedCrypto>> GetSupportedCryptosAsync();
    Task<CryptoPrice> GetCurrentPriceAsync(string symbol, string quoteCurrency);
    Task<IEnumerable<CryptoPrice>> GetPriceHistoryAsync(string symbol, string quoteCurrency, DateTime from, DateTime to);
    Task<StakingInfo> GetStakingInfoAsync(string walletId, string symbol);
    Task<StakingResult> StakeAsync(StakingRequest request);
    Task<StakingResult> UnstakeAsync(UnstakingRequest request);
}

public record WalletCreateRequest(
    string UserId, string WalletName, string[] SupportedNetworks);

public record WalletInfo(
    string WalletId, string UserId, string WalletName,
    string[] SupportedNetworks, DateTime CreatedAt, string Status);

public record WalletBalance(
    string WalletId, IEnumerable<CryptoBalance> Balances,
    decimal TotalValueUsd, DateTime LastUpdated);

public record CryptoBalance(
    string Symbol, string Network, decimal Balance,
    decimal AvailableBalance, decimal PendingBalance,
    decimal ValueUsd);

public record CryptoSendRequest(
    string WalletId, string ToAddress, string Symbol,
    string Network, decimal Amount, string? Memo);

public record CryptoTransactionResult(
    string TransactionId, string TxHash, string Status,
    decimal Amount, string Symbol, string Network,
    decimal Fee, DateTime Timestamp);

public record DepositAddress(
    string WalletId, string Address, string Network,
    string? Memo, DateTime GeneratedAt, DateTime? ExpiresAt);

public record CryptoTransaction(
    string TransactionId, string TxHash, string Type,
    decimal Amount, string Symbol, string Network,
    string Status, DateTime Timestamp, string? FromAddress,
    string? ToAddress, decimal Fee, int Confirmations);

public record ExchangeQuoteRequest(
    string FromSymbol, string ToSymbol, decimal Amount);

public record ExchangeQuote(
    string QuoteId, string FromSymbol, string ToSymbol,
    decimal FromAmount, decimal ToAmount, decimal Rate,
    decimal Fee, DateTime ExpiresAt);

public record ExchangeExecuteRequest(string QuoteId, string WalletId);

public record ExchangeResult(
    string ExchangeId, string QuoteId, string Status,
    decimal FromAmount, string FromSymbol,
    decimal ToAmount, string ToSymbol,
    decimal Fee, DateTime ExecutedAt);

public record SupportedCrypto(
    string Symbol, string Name, string[] Networks,
    int Decimals, decimal MinWithdrawal, decimal WithdrawalFee,
    bool DepositEnabled, bool WithdrawalEnabled);

public record CryptoPrice(
    string Symbol, string QuoteCurrency, decimal Price,
    decimal Change24h, decimal Volume24h, DateTime Timestamp);

public record StakingInfo(
    string WalletId, string Symbol, decimal StakedAmount,
    decimal RewardsEarned, decimal Apy, DateTime? UnlockDate);

public record StakingRequest(
    string WalletId, string Symbol, decimal Amount, int LockDays);

public record StakingResult(
    string StakingId, string Status, decimal Amount,
    string Symbol, DateTime StartDate, DateTime? UnlockDate);

public record UnstakingRequest(string WalletId, string StakingId);
