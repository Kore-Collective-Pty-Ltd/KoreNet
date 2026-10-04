using KMA.Module.Models;

namespace KMA.Module.Services
{
    /// <summary>
    /// Durable store for KMA money-visibility state — user balances, linked
    /// accounts, activity feed, holding vaults, pull aggregates, and the KMA
    /// address registry. Replaces the process-local static collections in
    /// <see cref="MoneyVisibilityService"/> and
    /// <see cref="KMAAddressRegistryService"/> which lost all state on pod
    /// restart and were inconsistent across replicas.
    ///
    /// Balance mutations (<see cref="AddUserBalanceAsync"/>,
    /// <see cref="DeductUserBalanceAsync"/>, <see cref="ReleaseHoldingVaultAsync"/>)
    /// are atomic at the row level — a deduction that would overdraw returns
    /// false without mutating state, even under concurrent replicas.
    /// </summary>
    public interface IMoneyVisibilityStore
    {
        // ---- user balances ----
        Task AddUserBalanceAsync(string koreId, decimal amount, string currency, CancellationToken ct = default);
        Task<bool> DeductUserBalanceAsync(string koreId, decimal amount, string currency, CancellationToken ct = default);
        Task<decimal> GetUserBalanceAsync(string koreId, string currency, CancellationToken ct = default);
        Task<Dictionary<string, decimal>> GetUserBalancesAsync(string koreId, CancellationToken ct = default);
        Task EnsureUserInitializedAsync(string koreId, string kmaAddress, CancellationToken ct = default);

        // ---- linked accounts ----
        Task RecordLinkAccountAsync(string accountType, string accountName, string provider, string currency, string koreId, CancellationToken ct = default);
        Task RecordLinkAccountWithBalanceAsync(string accountType, string accountName, string provider, string currency, string koreId, decimal initialBalance, CancellationToken ct = default);
        Task RecordLinkBondAsync(string bondName, string bondType, string issuer, string currency, decimal faceValue, string koreId, CancellationToken ct = default);
        Task<List<MoneyVisibilityService.LinkedAccount>> GetLinkedAccountsAsync(string koreId, CancellationToken ct = default);
        Task UpdateLinkedAccountBalanceAsync(string accountId, decimal balance, CancellationToken ct = default);

        // ---- activity feed ----
        Task<List<MoneyVisibilityService.RecentActivity>> GetRecentActivitiesAsync(string koreId, int limit = 20, CancellationToken ct = default);
        Task RecordPaymentToLinkedAccountAsync(string linkedAccountId, string linkedAccountType, decimal amount, string currency, string koreId, CancellationToken ct = default);
        Task RecordConversionAsync(decimal fromAmount, string fromCurrency, decimal toAmount, string toCurrency, string koreId, CancellationToken ct = default);

        // ---- holding vaults ----
        Task<HoldingVault> CreateHoldingVaultAsync(string kmaAddress, string koreId, decimal amount, string currency, string sourceType, string sourceId, CancellationToken ct = default);
        Task<List<HoldingVault>> GetHoldingVaultsAsync(string koreId, CancellationToken ct = default);
        Task<HoldingVault?> GetHoldingVaultAsync(string holdingVaultId, CancellationToken ct = default);
        Task<bool> ReleaseHoldingVaultAsync(string holdingVaultId, decimal amount, string koreId, CancellationToken ct = default);

        // ---- pull aggregates ----
        Task RecordTreasuryPullAsync(string treasuryId, decimal amount, string currency, string koreId, string purpose, CancellationToken ct = default);
        Task<decimal> GetPulledAmountAsync(string treasuryId, string currency, CancellationToken ct = default);
        Task RecordInfinityPullAsync(string infinityAccountId, decimal amount, string currency, string koreId, string purpose, CancellationToken ct = default);
        Task<decimal> GetInfinityPulledAmountAsync(string infinityAccountId, string currency, CancellationToken ct = default);

        // ---- KMA address registry ----
        /// <summary>Persist a new address row. Returns false if the username/address is taken.</summary>
        Task<bool> RegisterAddressAsync(KMAAddress address, CancellationToken ct = default);
        Task<KMAAddress?> GetAddressAsync(string normalizedAddress, CancellationToken ct = default);
        Task<KMAAddress?> GetAddressByKoreIdAsync(string koreId, CancellationToken ct = default);
        Task<List<KMAAddress>> GetAddressesByUserAsync(string koreId, CancellationToken ct = default);
        Task<bool> IsUsernameTakenAsync(string normalizedUsername, CancellationToken ct = default);
        Task TouchAddressActivityAsync(string normalizedAddress, CancellationToken ct = default);
    }
}
