using Microsoft.Extensions.Logging;

namespace CoreBankingAdapters.Core.Adapters;

/// <summary>
/// Dow Jones Risk and Compliance screening adapter
/// Category: KYC/AML/Screening
/// FAIL CLOSED unless configured with official endpoints/credentials.
/// </summary>
public sealed class DowJonesRiskAdapter : ICoreAdapter
{
    private readonly ILogger<DowJonesRiskAdapter> _logger;

    public string AdapterName => "Dow Jones Risk & Compliance";
    public bool IsConfigured => false; // Must be explicitly configured with real credentials

    public DowJonesRiskAdapter(ILogger<DowJonesRiskAdapter> logger) => _logger = logger;

    public Task<AdapterHealthResult> HealthCheckAsync(CancellationToken ct = default)
    {
        if (!IsConfigured)
            return Task.FromResult(new AdapterHealthResult(false, AdapterName,
                "Not configured. Fail closed - requires official Dow Jones Risk & Compliance endpoints/credentials."));
        return Task.FromResult(new AdapterHealthResult(true, AdapterName, null));
    }

    public Task<PostingResult> PostTransactionAsync(PostingRequest request, CancellationToken ct = default)
    {
        if (!IsConfigured)
            throw new InvalidOperationException($"{AdapterName} adapter not configured. Fail closed.");
        _logger.LogInformation("{Adapter} posting: {Ref}", AdapterName, request.Reference);
        return Task.FromResult(new PostingResult(false, null, "Dow Jones Risk & Compliance adapter not connected to system"));
    }

    public Task<BalanceResult> GetBalanceAsync(string accountId, CancellationToken ct = default)
    {
        if (!IsConfigured)
            throw new InvalidOperationException($"{AdapterName} adapter not configured. Fail closed.");
        return Task.FromResult(new BalanceResult(0, 0, "USD"));
    }

    public Task<GLEntryResult> GetGLEntryAsync(string transactionId, CancellationToken ct = default)
    {
        if (!IsConfigured)
            throw new InvalidOperationException($"{AdapterName} adapter not configured. Fail closed.");
        return Task.FromResult(new GLEntryResult(transactionId, 0, "NotConnected", DateTimeOffset.UtcNow));
    }
}
