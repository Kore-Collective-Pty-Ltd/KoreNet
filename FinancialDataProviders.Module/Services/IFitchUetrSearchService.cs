namespace FinancialDataProviders.Module.Services;

/// <summary>
/// Fitch credit ratings and financial intelligence - UETR Search integration
/// Wired to EventBus, Graph API, and Transaction Store
/// </summary>
public interface IFitchUetrSearchService
{
    Task<FitchUetrSearchResult> SearchByUetrAsync(string uetr, CancellationToken cancellationToken = default);
    Task<FitchUetrSearchResult> SearchByKoreIdAsync(string koreId, CancellationToken cancellationToken = default);
    Task<IEnumerable<FitchUetrSearchResult>> BatchSearchByUetrAsync(IEnumerable<string> uetrs, CancellationToken cancellationToken = default);
}

public record FitchUetrSearchResult(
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
