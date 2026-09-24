using Microsoft.Extensions.Logging;

namespace CoreBankingAdapters.Core.Adapters;

/// <summary>
/// ACI Worldwide payment hub adapter
/// Category: Card Systems
/// FAIL CLOSED unless configured with official endpoints/credentials.
/// </summary>
public sealed class S1PaymentHubAdapter : ICoreAdapter
{
    private readonly ILogger<S1PaymentHubAdapter> _logger;

    public string AdapterName => "ACI Worldwide (S1)";
    public bool IsConfigured => false; // Must be explicitly configured with real credentials

    public S1PaymentHubAdapter(ILogger<S1PaymentHubAdapter> logger) => _logger = logger;

    public Task<AdapterHealthResult> HealthCheckAsync(CancellationToken ct = default)
    {
        if (!IsConfigured)
            return Task.FromResult(new AdapterHealthResult(false, AdapterName,
                "Not configured. Fail closed - requires official ACI Worldwide (S1) endpoints/credentials."));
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
