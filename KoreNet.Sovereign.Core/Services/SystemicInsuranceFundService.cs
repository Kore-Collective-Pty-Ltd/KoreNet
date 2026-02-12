using KoreNet.Sovereign.Core.Data;
using KoreNet.Sovereign.Core.Domain;
using KoreNet.Sovereign.Core.Enums;
using KoreNet.Sovereign.Core.Interfaces;
using Microsoft.EntityFrameworkCore;
using System.Security.Cryptography;

namespace KoreNet.Sovereign.Core.Services;

public class SystemicInsuranceFundService : ISystemicInsuranceFundService
{
    private readonly SovereignDbContext _context;
    private readonly IConstitutionalEnforcementService _constitutionalService;

    public SystemicInsuranceFundService(SovereignDbContext context, IConstitutionalEnforcementService constitutionalService)
    {
        _context = context;
        _constitutionalService = constitutionalService;
    }

    public async Task<SystemicInsuranceFund> GetFundAsync(Guid id, CancellationToken ct = default)
    {
        return await _context.SystemicInsuranceFunds.FindAsync(new object[] { id }, ct)
            ?? throw new InvalidOperationException($"Systemic insurance fund with ID {id} not found");
    }

    public async Task<SystemicInsuranceFund> CreateFundAsync(SystemicInsuranceFund fund, CancellationToken ct = default)
    {
        fund.Id = fund.Id == Guid.Empty ? new Guid(RandomNumberGenerator.GetBytes(16)) : fund.Id;
        fund.CreatedAtUtc = DateTime.UtcNow;
        fund.ModifiedAtUtc = DateTime.UtcNow;
        fund.IsActive = true;
        _context.SystemicInsuranceFunds.Add(fund);
        await _context.SaveChangesAsync(ct);
        return fund;
    }

    public async Task<SystemicInsuranceFund> UpdateFundBalanceAsync(Guid fundId, decimal newBalance, CancellationToken ct = default)
    {
        var fund = await GetFundAsync(fundId, ct);
        fund.TotalFundValue = newBalance;
        fund.AvailableFundValue = newBalance - fund.CommittedFundValue;
        fund.ModifiedAtUtc = DateTime.UtcNow;
        await _context.SaveChangesAsync(ct);
        return fund;
    }

    public async Task<InsuranceCoverage> GetCoverageAsync(Guid id, CancellationToken ct = default)
    {
        return await _context.InsuranceCoverages.FindAsync(new object[] { id }, ct)
            ?? throw new InvalidOperationException($"Insurance coverage with ID {id} not found");
    }

    public async Task<InsuranceCoverage> CreateCoverageAsync(InsuranceCoverage coverage, CancellationToken ct = default)
    {
        coverage.Id = coverage.Id == Guid.Empty ? new Guid(RandomNumberGenerator.GetBytes(16)) : coverage.Id;
        coverage.CreatedAtUtc = DateTime.UtcNow;
        coverage.ModifiedAtUtc = DateTime.UtcNow;
        coverage.IsActive = true;
        _context.InsuranceCoverages.Add(coverage);
        await _context.SaveChangesAsync(ct);
        return coverage;
    }

    public async Task<InsuranceCoverage> ActivateCoverageAsync(Guid coverageId, CancellationToken ct = default)
    {
        var coverage = await GetCoverageAsync(coverageId, ct);
        coverage.EffectiveDateUtc = DateTime.UtcNow;
        coverage.IsActive = true;
        coverage.ModifiedAtUtc = DateTime.UtcNow;
        await _context.SaveChangesAsync(ct);
        return coverage;
    }

    public async Task<InsuranceCoverage> SuspendCoverageAsync(Guid coverageId, string reason, CancellationToken ct = default)
    {
        var coverage = await GetCoverageAsync(coverageId, ct);
        coverage.IsActive = false;
        coverage.ModifiedAtUtc = DateTime.UtcNow;
        await _context.SaveChangesAsync(ct);
        return coverage;
    }

    public async Task<InsuranceCoverage> TerminateCoverageAsync(Guid coverageId, string reason, CancellationToken ct = default)
    {
        var coverage = await GetCoverageAsync(coverageId, ct);
        coverage.ExpiryDateUtc = DateTime.UtcNow;
        coverage.IsActive = false;
        coverage.ModifiedAtUtc = DateTime.UtcNow;
        await _context.SaveChangesAsync(ct);
        return coverage;
    }

    public async Task<IEnumerable<InsuranceCoverage>> GetCoveragesByFundAsync(Guid fundId, CancellationToken ct = default)
    {
        return await _context.InsuranceCoverages.Where(c => c.InsuranceFundId == fundId && c.IsActive).ToListAsync(ct);
    }

    public async Task<InsuranceClaim> GetClaimAsync(Guid id, CancellationToken ct = default)
    {
        return await _context.InsuranceClaims.FindAsync(new object[] { id }, ct)
            ?? throw new InvalidOperationException($"Insurance claim with ID {id} not found");
    }

    public async Task<InsuranceClaim> FileClaimAsync(InsuranceClaim claim, CancellationToken ct = default)
    {
        claim.Id = claim.Id == Guid.Empty ? new Guid(RandomNumberGenerator.GetBytes(16)) : claim.Id;
        claim.FiledAtUtc = DateTime.UtcNow;
        claim.ClaimStatus = "FILED";
        claim.CreatedAtUtc = DateTime.UtcNow;
        claim.ModifiedAtUtc = DateTime.UtcNow;
        _context.InsuranceClaims.Add(claim);
        await _context.SaveChangesAsync(ct);
        return claim;
    }

    public async Task<InsuranceClaim> AssessClaimAsync(Guid claimId, string assessmentNotes, CancellationToken ct = default)
    {
        var claim = await GetClaimAsync(claimId, ct);
        claim.ClaimStatus = "UNDER_REVIEW";
        claim.AssessmentNotes = assessmentNotes;
        claim.AssessedAtUtc = DateTime.UtcNow;
        claim.ModifiedAtUtc = DateTime.UtcNow;
        await _context.SaveChangesAsync(ct);
        return claim;
    }

    public async Task<InsuranceClaim> ApproveClaimAsync(Guid claimId, decimal approvedAmount, string approvedBy, CancellationToken ct = default)
    {
        var claim = await GetClaimAsync(claimId, ct);
        claim.ClaimStatus = "APPROVED";
        claim.ApprovedAmount = approvedAmount;
        claim.ApprovedAtUtc = DateTime.UtcNow;
        claim.AssessorId = approvedBy;
        claim.ModifiedAtUtc = DateTime.UtcNow;
        await _context.SaveChangesAsync(ct);
        return claim;
    }

    public async Task<InsuranceClaim> RejectClaimAsync(Guid claimId, string reason, CancellationToken ct = default)
    {
        var claim = await GetClaimAsync(claimId, ct);
        claim.ClaimStatus = "REJECTED";
        claim.RejectionReason = reason;
        claim.RejectedAtUtc = DateTime.UtcNow;
        claim.ModifiedAtUtc = DateTime.UtcNow;
        await _context.SaveChangesAsync(ct);
        return claim;
    }

    public async Task<InsuranceClaim> PayClaimAsync(Guid claimId, CancellationToken ct = default)
    {
        var claim = await GetClaimAsync(claimId, ct);
        claim.ClaimStatus = "PAID";
        claim.PaidAtUtc = DateTime.UtcNow;
        claim.ModifiedAtUtc = DateTime.UtcNow;
        await _context.SaveChangesAsync(ct);
        return claim;
    }

    public async Task<IEnumerable<InsuranceClaim>> GetClaimsByStatusAsync(string status, CancellationToken ct = default)
    {
        return await _context.InsuranceClaims.Where(c => c.ClaimStatus == status).ToListAsync(ct);
    }

    public async Task<DefaultWaterfall> GetWaterfallAsync(Guid id, CancellationToken ct = default)
    {
        return await _context.DefaultWaterfalls.FindAsync(new object[] { id }, ct)
            ?? throw new InvalidOperationException($"Default waterfall with ID {id} not found");
    }

    public async Task<DefaultWaterfall> CreateWaterfallAsync(DefaultWaterfall waterfall, CancellationToken ct = default)
    {
        waterfall.Id = waterfall.Id == Guid.Empty ? new Guid(RandomNumberGenerator.GetBytes(16)) : waterfall.Id;
        waterfall.CreatedAtUtc = DateTime.UtcNow;
        waterfall.ModifiedAtUtc = DateTime.UtcNow;
        waterfall.IsActive = true;
        _context.DefaultWaterfalls.Add(waterfall);
        await _context.SaveChangesAsync(ct);
        return waterfall;
    }

    public async Task<DefaultWaterfall> ActivateWaterfallAsync(Guid waterfallId, CancellationToken ct = default)
    {
        var waterfall = await GetWaterfallAsync(waterfallId, ct);
        waterfall.EffectiveDateUtc = DateTime.UtcNow;
        waterfall.IsActive = true;
        waterfall.ModifiedAtUtc = DateTime.UtcNow;
        await _context.SaveChangesAsync(ct);
        return waterfall;
    }

    public async Task<IEnumerable<DefaultWaterfall>> GetWaterfallsByFundAsync(Guid fundId, CancellationToken ct = default)
    {
        return await _context.DefaultWaterfalls.Where(w => w.InsuranceFundId == fundId && w.IsActive).ToListAsync(ct);
    }

    public async Task<WaterfallExecution> GetExecutionAsync(Guid id, CancellationToken ct = default)
    {
        return await _context.WaterfallExecutions.FindAsync(new object[] { id }, ct)
            ?? throw new InvalidOperationException($"Waterfall execution with ID {id} not found");
    }

    public async Task<WaterfallExecution> InitiateExecutionAsync(WaterfallExecution execution, CancellationToken ct = default)
    {
        execution.Id = execution.Id == Guid.Empty ? new Guid(RandomNumberGenerator.GetBytes(16)) : execution.Id;
        execution.InitiatedAtUtc = DateTime.UtcNow;
        execution.CreatedAtUtc = DateTime.UtcNow;
        execution.ModifiedAtUtc = DateTime.UtcNow;
        _context.WaterfallExecutions.Add(execution);
        await _context.SaveChangesAsync(ct);
        return execution;
    }

    public async Task<WaterfallExecution> ExecuteTierAsync(Guid executionId, int tierNumber, decimal amount, CancellationToken ct = default)
    {
        var execution = await GetExecutionAsync(executionId, ct);
        execution.TotalAbsorbed += amount;
        execution.ModifiedAtUtc = DateTime.UtcNow;
        await _context.SaveChangesAsync(ct);
        return execution;
    }

    public async Task<WaterfallExecution> CompleteExecutionAsync(Guid executionId, CancellationToken ct = default)
    {
        var execution = await GetExecutionAsync(executionId, ct);
        execution.CompletedAtUtc = DateTime.UtcNow;
        execution.ModifiedAtUtc = DateTime.UtcNow;
        await _context.SaveChangesAsync(ct);
        return execution;
    }

    public async Task<WaterfallExecution> AbortExecutionAsync(Guid executionId, string reason, CancellationToken ct = default)
    {
        var execution = await GetExecutionAsync(executionId, ct);
        execution.Shortfall = execution.TotalLoss - execution.TotalAbsorbed;
        execution.ModifiedAtUtc = DateTime.UtcNow;
        await _context.SaveChangesAsync(ct);
        return execution;
    }

    public async Task<IEnumerable<WaterfallExecution>> GetExecutionsByWaterfallAsync(Guid waterfallId, CancellationToken ct = default)
    {
        return await _context.WaterfallExecutions.Where(e => e.WaterfallId == waterfallId).ToListAsync(ct);
    }

    public async Task<PayoutAutomationRule> GetPayoutRuleAsync(Guid id, CancellationToken ct = default)
    {
        return await _context.PayoutAutomationRules.FindAsync(new object[] { id }, ct)
            ?? throw new InvalidOperationException($"Payout automation rule with ID {id} not found");
    }

    public async Task<PayoutAutomationRule> CreatePayoutRuleAsync(PayoutAutomationRule rule, CancellationToken ct = default)
    {
        rule.Id = rule.Id == Guid.Empty ? new Guid(RandomNumberGenerator.GetBytes(16)) : rule.Id;
        rule.CreatedAtUtc = DateTime.UtcNow;
        rule.ModifiedAtUtc = DateTime.UtcNow;
        rule.IsActive = true;
        _context.PayoutAutomationRules.Add(rule);
        await _context.SaveChangesAsync(ct);
        return rule;
    }

    public async Task<PayoutAutomationRule> ActivatePayoutRuleAsync(Guid ruleId, CancellationToken ct = default)
    {
        var rule = await GetPayoutRuleAsync(ruleId, ct);
        rule.IsActive = true;
        rule.ModifiedAtUtc = DateTime.UtcNow;
        await _context.SaveChangesAsync(ct);
        return rule;
    }

    public async Task<PayoutAutomationRule> DeactivatePayoutRuleAsync(Guid ruleId, CancellationToken ct = default)
    {
        var rule = await GetPayoutRuleAsync(ruleId, ct);
        rule.IsActive = false;
        rule.ModifiedAtUtc = DateTime.UtcNow;
        await _context.SaveChangesAsync(ct);
        return rule;
    }

    public async Task<IEnumerable<PayoutAutomationRule>> GetActivePayoutRulesAsync(Guid fundId, CancellationToken ct = default)
    {
        return await _context.PayoutAutomationRules.Where(r => r.InsuranceFundId == fundId && r.IsActive).ToListAsync(ct);
    }
}
