using KoreNet.Payments.SA.Application.Remediation.Models;
using Microsoft.Extensions.Logging;

namespace KoreNet.Payments.SA.Application.Remediation;

public interface ISaPortfolioService
{
    Task<PortfolioSnapshot> GetSnapshotAsync(CancellationToken ct = default);
}

public sealed class SaPortfolioService : ISaPortfolioService
{
    private readonly ILogger<SaPortfolioService> _logger;

    public SaPortfolioService(ILogger<SaPortfolioService> logger)
    {
        _logger = logger;
    }

    public Task<PortfolioSnapshot> GetSnapshotAsync(CancellationToken ct = default)
    {
        _logger.LogInformation("Generating SA portfolio snapshot");

        return Task.FromResult(new PortfolioSnapshot
        {
            TotalTransactions = 0,
            Spendable = 0,
            NotSpendable = 0,
            StateBreakdown = new Dictionary<string, int>(),
            BlockerBreakdown = new Dictionary<string, int>(),
            BankBacklog = new Dictionary<string, int>(),
            AgingBuckets = Array.Empty<AgingBucket>(),
            GeneratedAt = DateTime.UtcNow
        });
    }
}
