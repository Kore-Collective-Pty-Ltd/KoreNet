namespace FinancialDataProviders.Module.Services;

/// <summary>
/// SWIFT GPI Tracker for payment tracking and visibility - UETR Search integration
/// Wired to EventBus, Graph API, and Transaction Store
/// </summary>
public interface IGPITrackerUetrSearchService
{
    Task<GPITrackerUetrSearchResult> SearchByUetrAsync(string uetr, CancellationToken cancellationToken = default);
    Task<GPITrackerUetrSearchResult> SearchByKoreIdAsync(string koreId, CancellationToken cancellationToken = default);
    Task<IEnumerable<GPITrackerUetrSearchResult>> BatchSearchByUetrAsync(IEnumerable<string> uetrs, CancellationToken cancellationToken = default);
}

public record GPITrackerUetrSearchResult(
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
