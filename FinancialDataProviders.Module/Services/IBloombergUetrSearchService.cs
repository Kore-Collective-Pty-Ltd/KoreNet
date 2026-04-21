namespace FinancialDataProviders.Module.Services;

/// <summary>
/// Bloomberg financial data terminal and market data - UETR Search integration
/// Wired to EventBus, Graph API, and Transaction Store
/// </summary>
public interface IBloombergUetrSearchService
{
    Task<BloombergUetrSearchResult> SearchByUetrAsync(string uetr, CancellationToken cancellationToken = default);
    Task<BloombergUetrSearchResult> SearchByKoreIdAsync(string koreId, CancellationToken cancellationToken = default);
    Task<IEnumerable<BloombergUetrSearchResult>> BatchSearchByUetrAsync(IEnumerable<string> uetrs, CancellationToken cancellationToken = default);
}

public record BloombergUetrSearchResult(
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
