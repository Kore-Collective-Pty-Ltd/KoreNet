using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;
using KMA.Module.Models;

namespace KMA.Module.Services
{
    /// <summary>
    /// KMA (Kore Money Access) Service Interface
    /// Universal Money Address System for KoreNet - Similar to UMA.me
    /// Provides money visibility, infinity/treasury pulls, and crypto conversion
    /// Version: 77777.7.7 - Genesis Celestial Quantum State
    /// </summary>
    public interface IKMAService
    {
        // Address Management
        Task<KMAAddressRegistrationResult> RegisterAddressAsync(KMAAddressRegistrationRequest request, CancellationToken ct = default);
        Task<KMAAddressResolutionResult> ResolveAddressAsync(KMAAddressResolutionRequest request, CancellationToken ct = default);
        Task<bool> ValidateAddressAsync(string kmaAddress, CancellationToken ct = default);
        Task<KMAAddress?> GetAddressAsync(string kmaAddress, CancellationToken ct = default);
        Task<List<KMAAddress>> GetUserAddressesAsync(string koreId, CancellationToken ct = default);

        // Money Visibility - See money in its natural state
        Task<MoneyVisibilityState> GetMoneyVisibilityAsync(MoneyVisibilityRequest request, CancellationToken ct = default);
        Task<List<MoneySource>> GetMoneySourcesAsync(string kmaAddress, CancellationToken ct = default);
        Task<decimal> GetTotalBalanceUsdAsync(string kmaAddress, CancellationToken ct = default);

        // Transfers
        Task<KMATransferResult> ExecuteTransferAsync(KMATransferRequest request, CancellationToken ct = default);
        Task<KMATransferStatus> GetTransferStatusAsync(string transferId, CancellationToken ct = default);
        Task<List<KMATransferResult>> GetTransferHistoryAsync(string kmaAddress, DateTime from, DateTime to, CancellationToken ct = default);

        // Infinity/Treasury Pulls
        Task<InfinityPullResult> ExecuteInfinityPullAsync(InfinityPullRequest request, CancellationToken ct = default);
        Task<TreasuryPullResult> ExecuteTreasuryPullAsync(TreasuryPullRequest request, CancellationToken ct = default);

        // Crypto Conversion
        Task<CryptoConversionQuote> GetConversionQuoteAsync(CryptoConversionQuoteRequest request, CancellationToken ct = default);
        Task<CryptoConversionResult> ExecuteConversionAsync(CryptoConversionRequest request, CancellationToken ct = default);

        // FX Rates
        Task<FXRateResult> GetFXRateAsync(FXRateRequest request, CancellationToken ct = default);
        Task<List<FXRateResult>> GetAllFXRatesAsync(string baseCurrency, CancellationToken ct = default);

        // Compliance
        Task<KMAComplianceResult> VerifyComplianceAsync(KMAComplianceRequest request, CancellationToken ct = default);

        // Health
        Task<KMAHealthStatus> GetHealthAsync(CancellationToken ct = default);
    }

    /// <summary>
    /// Money Visibility Service - See money in its "natural state"
    /// Aggregates balances from all sources: vaults, infinity accounts, treasuries, exchanges, banks
    /// </summary>
    public interface IMoneyVisibilityService
    {
        Task<MoneyVisibilityState> GetVisibilityStateAsync(string kmaAddress, MoneyVisibilityRequest request, CancellationToken ct = default);
        Task<List<MoneySource>> AggregateSourcesAsync(string koreId, CancellationToken ct = default);
        Task<List<CurrencyBalance>> GetFiatBalancesAsync(string koreId, CancellationToken ct = default);
        Task<List<CryptoBalance>> GetCryptoBalancesAsync(string koreId, CancellationToken ct = default);
        Task<decimal> CalculateTotalUsdValueAsync(string koreId, CancellationToken ct = default);
    }

    /// <summary>
    /// Infinity Pull Service - Pull funds from infinity accounts
    /// Supports T+0 real-time settlement with instant settlement flags
    /// </summary>
    public interface IInfinityPullService
    {
        Task<InfinityPullResult> ExecutePullAsync(InfinityPullRequest request, CancellationToken ct = default);
        Task<decimal> GetAvailableInfinityBalanceAsync(string infinityAccountId, string currency, CancellationToken ct = default);
        Task<bool> ValidateInfinityPullAsync(string kmaAddress, string infinityAccountId, decimal amount, string currency, CancellationToken ct = default);
    }

    /// <summary>
    /// Treasury Pull Service - Pull funds from treasuries
    /// Requires multi-signature authorization (minimum 2 signers)
    /// </summary>
    public interface ITreasuryPullService
    {
        Task<TreasuryPullResult> ExecutePullAsync(TreasuryPullRequest request, CancellationToken ct = default);
        Task<decimal> GetAvailableTreasuryBalanceAsync(string treasuryId, string currency, CancellationToken ct = default);
        Task<bool> ValidateTreasuryPullAsync(string kmaAddress, string treasuryId, decimal amount, string currency, List<string> signers, CancellationToken ct = default);
    }

    /// <summary>
    /// Crypto Conversion Service - Convert between fiat and crypto
    /// Integrates with exchanges (OKX, Binance, OVEX) for real conversions
    /// </summary>
    public interface ICryptoConversionService
    {
        Task<CryptoConversionQuote> GetQuoteAsync(CryptoConversionQuoteRequest request, CancellationToken ct = default);
        Task<CryptoConversionResult> ExecuteConversionAsync(CryptoConversionRequest request, CancellationToken ct = default);
        Task<List<string>> GetSupportedConversionPairsAsync(CancellationToken ct = default);
        Task<decimal> GetExchangeRateAsync(string fromCurrency, string toCurrency, CancellationToken ct = default);
    }

    /// <summary>
    /// KMA Address Registry Service - Manages KMA address registration and resolution
    /// </summary>
    public interface IKMAAddressRegistryService
    {
        Task<KMAAddressRegistrationResult> RegisterAsync(KMAAddressRegistrationRequest request, CancellationToken ct = default);
        Task<KMAAddressResolutionResult> ResolveAsync(string kmaAddress, CancellationToken ct = default);
        Task<bool> ValidateAsync(string kmaAddress, CancellationToken ct = default);
        Task<bool> IsAvailableAsync(string username, CancellationToken ct = default);
        Task<KMAAddress?> GetByAddressAsync(string kmaAddress, CancellationToken ct = default);
        Task<KMAAddress?> GetByKoreIdAsync(string koreId, CancellationToken ct = default);
        Task<List<KMAAddress>> GetByUserAsync(string koreId, CancellationToken ct = default);
    }
}
