namespace FinancialDataProviders.Module.Services;

/// <summary>
/// Moody's credit ratings and risk assessment - UETR Search integration
/// Wired to EventBus, Graph API, and Transaction Store
/// </summary>
public interface IMoodysUetrSearchService
{
    Task<MoodysUetrSearchResult> SearchByUetrAsync(string uetr, CancellationToken cancellationToken = default);
    Task<MoodysUetrSearchResult> SearchByKoreIdAsync(string koreId, CancellationToken cancellationToken = default);
    Task<IEnumerable<MoodysUetrSearchResult>> BatchSearchByUetrAsync(IEnumerable<string> uetrs, CancellationToken cancellationToken = default);
}

public record MoodysUetrSearchResult(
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
