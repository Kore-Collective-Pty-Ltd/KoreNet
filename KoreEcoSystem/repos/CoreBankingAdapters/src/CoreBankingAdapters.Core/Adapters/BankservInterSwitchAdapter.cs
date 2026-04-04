using Microsoft.Extensions.Logging;

namespace CoreBankingAdapters.Core.Adapters;

/// <summary>
/// BankservAfrica interbank switching adapter
/// Category: Switched/Interbank
/// FAIL CLOSED unless configured with official endpoints/credentials.
/// </summary>
public sealed class BankservInterSwitchAdapter : ICoreAdapter
{
    private readonly ILogger<BankservInterSwitchAdapter> _logger;

    public string AdapterName => "BankservAfrica InterSwitch";
    public bool IsConfigured => false; // Must be explicitly configured with real credentials

    public BankservInterSwitchAdapter(ILogger<BankservInterSwitchAdapter> logger) => _logger = logger;

    public Task<AdapterHealthResult> HealthCheckAsync(CancellationToken ct = default)
    {
        if (!IsConfigured)
            return Task.FromResult(new AdapterHealthResult(false, AdapterName,
                "Not configured. Fail closed - requires official BankservAfrica InterSwitch endpoints/credentials."));
        return Task.FromResult(new AdapterHealthResult(true, AdapterName, null));
    }

    public Task<PostingResult> PostTransactionAsync(PostingRequest request, CancellationToken ct = default)
    {
        if (!IsConfigured)
            throw new InvalidOperationException($"{AdapterName} adapter not configured. Fail closed.");
        _logger.LogInformation("{Adapter} posting: {Ref}", AdapterName, request.Reference);
        return Task.FromResult(new PostingResult(false, null, "BankservAfrica InterSwitch adapter not connected to system"));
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
