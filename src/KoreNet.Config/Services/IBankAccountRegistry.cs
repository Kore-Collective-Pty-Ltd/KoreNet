using KoreNet.Shared.Contracts.Models;

namespace KoreNet.Config.Services;

/// <summary>
/// Registry for bank account profiles loaded from configuration.
/// Provides access to bank account profiles by bank code, SWIFT code, or account ID.
/// </summary>
public interface IBankAccountRegistry
{
    /// <summary>
    /// Gets all loaded bank account profiles.
    /// </summary>
    IReadOnlyList<BankAccountProfile> GetAllProfiles();

    /// <summary>
    /// Gets a bank account profile by its bank code.
    /// </summary>
    BankAccountProfile? GetByBankCode(string bankCode);

    /// <summary>
    /// Gets a bank account profile by its SWIFT code.
    /// </summary>
    BankAccountProfile? GetBySwiftCode(string swiftCode);

    /// <summary>
    /// Gets bank account profiles by currency.
    /// </summary>
    IReadOnlyList<BankAccountProfile> GetByCurrency(string currency);

    /// <summary>
    /// Gets bank account profiles by ledger model type.
    /// </summary>
    IReadOnlyList<BankAccountProfile> GetByLedgerModelType(string ledgerModelType);

    /// <summary>
    /// Gets a specific ledger account by its account ID across all banks.
    /// </summary>
    LedgerAccountConfig? GetAccountById(string accountId);

    /// <summary>
    /// Gets all ledger accounts of a specific class across all banks.
    /// </summary>
    IReadOnlyList<LedgerAccountConfig> GetAccountsByClass(string accountClass);

    /// <summary>
    /// Gets all ledger accounts of a specific type across all banks.
    /// </summary>
    IReadOnlyList<LedgerAccountConfig> GetAccountsByType(string accountType);

    /// <summary>
    /// Checks if a bank account profile exists for the given bank code.
    /// </summary>
    bool Exists(string bankCode);

    /// <summary>
    /// Reloads all bank account profiles from configuration.
    /// </summary>
    Task ReloadAsync(CancellationToken ct = default);
}
