using Microsoft.Extensions.Logging;

namespace CoreBankingAdapters.Core.Adapters;

/// <summary>
/// Thomson Reuters World-Check sanctions screening adapter
/// Category: KYC/AML/Screening
/// FAIL CLOSED unless configured with official endpoints/credentials.
/// </summary>
public sealed class ThomsonsReutersWorldCheckAdapter : ICoreAdapter
{
    private readonly ILogger<ThomsonsReutersWorldCheckAdapter> _logger;

    public string AdapterName => "Thomson Reuters World-Check";
    public bool IsConfigured => false; // Must be explicitly configured with real credentials

    public ThomsonsReutersWorldCheckAdapter(ILogger<ThomsonsReutersWorldCheckAdapter> logger) => _logger = logger;

    public Task<AdapterHealthResult> HealthCheckAsync(CancellationToken ct = default)
    {
        if (!IsConfigured)
            return Task.FromResult(new AdapterHealthResult(false, AdapterName,
                "Not configured. Fail closed - requires official Thomson Reuters World-Check endpoints/credentials."));
        return Task.FromResult(new AdapterHealthResult(true, AdapterName, null));
    }

    public Task<PostingResult> PostTransactionAsync(PostingRequest request, CancellationToken ct = default)
    {
        if (!IsConfigured)
            throw new InvalidOperationException($"{AdapterName} adapter not configured. Fail closed.");
        throw new AdapterFailGateException(AdapterName, "real implementation not connected. Fail closed.");
    }

    public Task<BalanceResult> GetBalanceAsync(string accountId, CancellationToken ct = default)
    {
        if (!IsConfigured)
            throw new InvalidOperationException($"{AdapterName} adapter not configured. Fail closed.");
        throw new AdapterFailGateException(AdapterName, "balance unavailable - real implementation not connected. Fail closed.");
    }

    public Task<GLEntryResult> GetGLEntryAsync(string transactionId, CancellationToken ct = default)
    {
        if (!IsConfigured)
            throw new InvalidOperationException($"{AdapterName} adapter not configured. Fail closed.");
        throw new AdapterFailGateException(AdapterName, "GL entry unavailable - real implementation not connected. Fail closed.");
    }
}
