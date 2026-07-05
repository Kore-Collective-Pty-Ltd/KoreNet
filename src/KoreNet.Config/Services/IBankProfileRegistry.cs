using KoreNet.Shared.Contracts.Models;

namespace KoreNet.Config.Services;

/// <summary>
/// Registry for bank profiles loaded from configuration.
/// Provides access to bank profiles by code or SWIFT code.
/// </summary>
public interface IBankProfileRegistry
{
    /// <summary>
    /// Gets all loaded bank profiles.
    /// </summary>
    IReadOnlyList<BankProfile> GetAllProfiles();

    /// <summary>
    /// Gets a bank profile by its code.
    /// </summary>
    BankProfile? GetByCode(string bankCode);

    /// <summary>
    /// Gets a bank profile by its SWIFT code.
    /// </summary>
    BankProfile? GetBySwiftCode(string swiftCode);

    /// <summary>
    /// Gets bank profiles by region.
    /// </summary>
    IReadOnlyList<BankProfile> GetByRegion(string region);

    /// <summary>
    /// Gets bank profiles by country.
    /// </summary>
    IReadOnlyList<BankProfile> GetByCountry(string countryCode);

    /// <summary>
    /// Checks if a bank profile exists.
    /// </summary>
    bool Exists(string bankCode);

    /// <summary>
    /// Gets the currently selected bank profile (from BANK_PROFILE env var).
    /// Returns null if no profile is selected (all profiles mode).
    /// </summary>
    BankProfile? GetSelectedProfile();

    /// <summary>
    /// Reloads all bank profiles from configuration.
    /// </summary>
    Task ReloadAsync(CancellationToken ct = default);
}
