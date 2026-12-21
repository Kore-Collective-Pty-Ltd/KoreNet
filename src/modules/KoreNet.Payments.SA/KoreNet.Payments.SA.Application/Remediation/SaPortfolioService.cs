using KoreNet.Bankserv.SA.Core.Interfaces;
using KoreNet.Channel.SA.Core.Interfaces;
using KoreNet.Compliance.SA.Core.Enums;
using KoreNet.Compliance.SA.Core.Interfaces;
using KoreNet.GLControl.SA.Core.Interfaces;
using KoreNet.Payments.SA.Application.Remediation.Models;
using KoreNet.Treasury.SA.Core.Interfaces;
using Microsoft.Extensions.Logging;

namespace KoreNet.Payments.SA.Application.Remediation;

public interface ISaPortfolioService
{
    Task<PortfolioSnapshot> GetSnapshotAsync(CancellationToken ct = default);
}

public sealed class SaPortfolioService : ISaPortfolioService
{
    private readonly IBankservSettlementRepository _settlementRepo;
    private readonly IGlSuspenseRepository _glSuspenseRepo;
    private readonly IComplianceFlagRepository _complianceFlagRepo;
    private readonly ILiquidityStateRepository _liquidityRepo;
    private readonly ILogger<SaPortfolioService> _logger;

    public SaPortfolioService(
        IBankservSettlementRepository settlementRepo,
        IGlSuspenseRepository glSuspenseRepo,
        IComplianceFlagRepository complianceFlagRepo,
        ILiquidityStateRepository liquidityRepo,
        ILogger<SaPortfolioService> logger)
    {
        _settlementRepo = settlementRepo;
        _glSuspenseRepo = glSuspenseRepo;
        _complianceFlagRepo = complianceFlagRepo;
        _liquidityRepo = liquidityRepo;
        _logger = logger;
    }

    public async Task<PortfolioSnapshot> GetSnapshotAsync(CancellationToken ct = default)
    {
        _logger.LogInformation("Generating SA portfolio snapshot");

        var activeSuspenses = await _glSuspenseRepo.GetActiveAsync(1000, ct);
        var activeHolds = await _complianceFlagRepo.GetByStatusAsync(ComplianceFlagStatus.Active, 1000, ct);
        var liquidityStates = await _liquidityRepo.GetAllAsync(ct);

        var blockerBreakdown = new Dictionary<string, int>();
        var bankBacklog = new Dictionary<string, int>();

        if (activeSuspenses.Count > 0)
            blockerBreakdown["GL_SUSPENSE"] = activeSuspenses.Count;
        if (activeHolds.Count > 0)
            blockerBreakdown["VALID_COMPLIANCE_HOLD"] = activeHolds.Count;

        var settlements = await _settlementRepo.GetRecentAsync(10000, ct);
        var totalSettled = settlements.Count;
        var notSpendable = activeSuspenses.Count + activeHolds.Count;
        var spendable = totalSettled > notSpendable ? totalSettled - notSpendable : 0;
        var stateBreakdown = new Dictionary<string, int>
        {
            ["GL_SUSPENSE"] = activeSuspenses.Count,
            ["COMPLIANCE_HOLD"] = activeHolds.Count,
            ["SPENDABLE"] = spendable
        };

        var agingBuckets = new List<AgingBucket>();
        var now = DateTime.UtcNow;
        var under24h = activeSuspenses.Count(s => (now - s.CreatedAt).TotalHours < 24);
        var under72h = activeSuspenses.Count(s => (now - s.CreatedAt).TotalHours >= 24 && (now - s.CreatedAt).TotalHours < 72);
        var over72h = activeSuspenses.Count(s => (now - s.CreatedAt).TotalHours >= 72);

        agingBuckets.Add(new AgingBucket { Label = "< 24 hours", Count = under24h });
        agingBuckets.Add(new AgingBucket { Label = "24-72 hours", Count = under72h });
        agingBuckets.Add(new AgingBucket { Label = "> 72 hours", Count = over72h });

        return new PortfolioSnapshot
        {
            TotalTransactions = totalSettled,
            Spendable = spendable,
            NotSpendable = notSpendable,
            StateBreakdown = stateBreakdown,
            BlockerBreakdown = blockerBreakdown,
            BankBacklog = bankBacklog,
            AgingBuckets = agingBuckets,
            GeneratedAt = DateTime.UtcNow
        };
    }
}
