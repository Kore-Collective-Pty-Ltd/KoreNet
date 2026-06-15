using System.Text.Json;
using KoreNet.GenesisFinalization.Core.Enums;
using KoreNet.GenesisFinalization.Core.Interfaces;
using KoreNet.PostGenesisVerification.Core.Entities;
using KoreNet.PostGenesisVerification.Core.Enums;
using KoreNet.PostGenesisVerification.Core.Interfaces;
using Microsoft.Extensions.Logging;

namespace KoreNet.PostGenesisVerification.Application.Verifiers;

/// <summary>
/// Section 4 — Treasury System Verification.
/// Validates treasury structures post-Genesis.
/// </summary>
public sealed class V04_TreasurySystemVerificationVerifier : ISectionVerifier
{
    public VerificationSection Section => VerificationSection.TreasurySystemVerification;
    public int Order => 4;

    private readonly IInstitutionRepository _institutionRepo;
    private readonly ITreasuryProfileRepository _treasuryRepo;
    private readonly IAccountRepository _accountRepo;
    private readonly IVerificationCheckEntryRepository _checkRepo;
    private readonly ILogger<V04_TreasurySystemVerificationVerifier> _logger;

    public V04_TreasurySystemVerificationVerifier(
        IInstitutionRepository institutionRepo,
        ITreasuryProfileRepository treasuryRepo,
        IAccountRepository accountRepo,
        IVerificationCheckEntryRepository checkRepo,
        ILogger<V04_TreasurySystemVerificationVerifier> logger)
    {
        _institutionRepo = institutionRepo;
        _treasuryRepo = treasuryRepo;
        _accountRepo = accountRepo;
        _checkRepo = checkRepo;
        _logger = logger;
    }

    public async Task<SectionVerificationResult> VerifyAsync(VerificationContext context, CancellationToken ct = default)
    {
        _logger.LogInformation("V04: Verifying treasury system");
        var checks = new List<VerificationCheckEntry>();
        int passed = 0, failed = 0, warnings = 0;

        var institution = await _institutionRepo.GetByNameAsync("STANLIB", ct);
        if (institution is null)
        {
            checks.Add(VerificationCheckEntry.Create(context.TenantId, context.RunId, Section,
                "stanlib_exists", "STANLIB institution exists", CheckResult.Fail,
                "exists", "not found", "STANLIB not registered", FindingSeverity.Critical));
            failed++;
            await _checkRepo.AddRangeAsync(checks, ct); await _checkRepo.SaveChangesAsync(ct);
            return BuildResult(passed, failed, warnings, checks.Count);
        }

        var treasuryProfiles = await _treasuryRepo.GetByInstitutionIdAsync(institution.Id, ct);
        var root = await _treasuryRepo.GetRootByInstitutionIdAsync(institution.Id, ct);

        // Check 1: Treasury root exists
        var rootExists = root is not null;
        checks.Add(VerificationCheckEntry.Create(context.TenantId, context.RunId, Section,
            "treasury_root_exists", "Treasury root exists",
            rootExists ? CheckResult.Pass : CheckResult.Fail,
            "exists", rootExists ? "STANLIB_TREASURY" : "not found",
            rootExists ? null : "Treasury root not found", rootExists ? null : FindingSeverity.Critical));
        if (rootExists) passed++; else failed++;

        // Check 2: Treasury desks active (4 expected: Liquidity, Settlement, Reserve, Investment)
        var expectedDesks = new[] { TreasuryDesk.Liquidity, TreasuryDesk.Settlement, TreasuryDesk.Reserve, TreasuryDesk.Investment };
        var desks = treasuryProfiles.Where(p => p.ParentTreasuryId.HasValue).ToList();
        var deskTypes = desks.Select(d => d.Desk).Distinct().ToList();
        var allDesksPresent = expectedDesks.All(d => deskTypes.Contains(d));
        checks.Add(VerificationCheckEntry.Create(context.TenantId, context.RunId, Section,
            "treasury_desks_active", "All 4 treasury desks active",
            allDesksPresent ? CheckResult.Pass : CheckResult.Fail,
            "4", deskTypes.Count.ToString(),
            allDesksPresent ? null : $"Missing: {string.Join(", ", expectedDesks.Where(d => !deskTypes.Contains(d)))}"));
        if (allDesksPresent) passed++; else failed++;

        // Check 3: Treasury accounts mapped
        var accounts = await _accountRepo.GetByInstitutionIdAsync(institution.Id, ct);
        var treasuryAccounts = accounts.Where(a => a.AccountClass == AccountClass.TreasuryControl).ToList();
        var hasTreasuryAccounts = treasuryAccounts.Count > 0;
        checks.Add(VerificationCheckEntry.Create(context.TenantId, context.RunId, Section,
            "treasury_accounts_mapped", "Treasury accounts mapped",
            hasTreasuryAccounts ? CheckResult.Pass : CheckResult.Fail,
            ">0", treasuryAccounts.Count.ToString()));
        if (hasTreasuryAccounts) passed++; else failed++;

        // Check 4: Treasury liquidity rules active (RulesJson present on profiles)
        var allHaveRules = treasuryProfiles.All(p => !string.IsNullOrWhiteSpace(p.RulesJson));
        checks.Add(VerificationCheckEntry.Create(context.TenantId, context.RunId, Section,
            "liquidity_rules_active", "Treasury liquidity rules active",
            allHaveRules ? CheckResult.Pass : CheckResult.Warning,
            "all have rules", allHaveRules ? "all have rules" : "some missing"));
        if (allHaveRules) passed++; else warnings++;

        // Check 5: Reserve thresholds present
        var rootHasReserveRules = root is not null && !string.IsNullOrWhiteSpace(root.RulesJson);
        checks.Add(VerificationCheckEntry.Create(context.TenantId, context.RunId, Section,
            "reserve_thresholds_present", "Reserve thresholds present",
            rootHasReserveRules ? CheckResult.Pass : CheckResult.Warning,
            "present", rootHasReserveRules ? "present" : "missing"));
        if (rootHasReserveRules) passed++; else warnings++;

        // Check 6: Settlement routing rules active
        var settlementDesk = desks.FirstOrDefault(d => d.Desk == TreasuryDesk.Settlement);
        var hasSettlementRouting = settlementDesk is not null && !string.IsNullOrWhiteSpace(settlementDesk.RulesJson);
        checks.Add(VerificationCheckEntry.Create(context.TenantId, context.RunId, Section,
            "settlement_routing_active", "Settlement routing rules active",
            hasSettlementRouting ? CheckResult.Pass : CheckResult.Warning,
            "active", hasSettlementRouting ? "active" : "missing"));
        if (hasSettlementRouting) passed++; else warnings++;

        // Check 7: Treasury account balances valid (accounts exist with proper structure)
        var allAccountsValid = treasuryAccounts.All(a => a.IsActive);
        checks.Add(VerificationCheckEntry.Create(context.TenantId, context.RunId, Section,
            "treasury_balances_valid", "Treasury account balances valid (accounts active)",
            allAccountsValid ? CheckResult.Pass : CheckResult.Warning,
            "all active", allAccountsValid ? "all active" : "some inactive"));
        if (allAccountsValid) passed++; else warnings++;

        await _checkRepo.AddRangeAsync(checks, ct); await _checkRepo.SaveChangesAsync(ct);
        return BuildResult(passed, failed, warnings, checks.Count,
            JsonSerializer.Serialize(new { treasuryProfileCount = treasuryProfiles.Count, deskCount = desks.Count, treasuryAccountCount = treasuryAccounts.Count }));
    }

    private SectionVerificationResult BuildResult(int passed, int failed, int warnings, int total, string? detail = null)
    {
        var status = failed > 0 ? VerificationSectionStatus.Failed : warnings > 0 ? VerificationSectionStatus.PassedWithWarnings : VerificationSectionStatus.Passed;
        return new SectionVerificationResult { Section = Section, Status = status, ChecksPassed = passed, ChecksFailed = failed, ChecksWarning = warnings, TotalChecks = total, DetailJson = detail };
    }
}
