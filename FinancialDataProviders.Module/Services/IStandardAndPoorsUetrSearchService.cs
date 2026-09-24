namespace FinancialDataProviders.Module.Services;

/// <summary>
/// S&P Global credit ratings and market analytics - UETR Search integration
/// Wired to EventBus, Graph API, and Transaction Store
/// </summary>
public interface IStandardAndPoorsUetrSearchService
{
    Task<StandardAndPoorsUetrSearchResult> SearchByUetrAsync(string uetr, CancellationToken cancellationToken = default);
    Task<StandardAndPoorsUetrSearchResult> SearchByKoreIdAsync(string koreId, CancellationToken cancellationToken = default);
    Task<IEnumerable<StandardAndPoorsUetrSearchResult>> BatchSearchByUetrAsync(IEnumerable<string> uetrs, CancellationToken cancellationToken = default);
}

public record StandardAndPoorsUetrSearchResult(
    bool Success,
    string Uetr,
    string? KoreId,
    string? CoreStatus,
    string? KoreStatus,
    decimal? Amount,
    string? Currency,
    string? BeneficiaryName,
    string? BeneficiaryAccount,
    string? SenderBic,
    string? BeneficiaryBic,
    string Source,
    DateTime Timestamp,
    string? ProviderReference,
    string? ProviderStatus,
    Dictionary<string, object> ProviderData
);
