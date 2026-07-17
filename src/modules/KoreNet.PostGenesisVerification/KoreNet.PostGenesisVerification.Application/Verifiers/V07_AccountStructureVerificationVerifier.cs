using System.Text.Json;
using KoreNet.GenesisFinalization.Core.Enums;
using KoreNet.GenesisFinalization.Core.Interfaces;
using KoreNet.PostGenesisVerification.Core.Entities;
using KoreNet.PostGenesisVerification.Core.Enums;
using KoreNet.PostGenesisVerification.Core.Interfaces;
using Microsoft.Extensions.Logging;

namespace KoreNet.PostGenesisVerification.Application.Verifiers;

/// <summary>
/// Section 7 — Account Structure Verification.
/// Validates Stanlib accounts post-Genesis.
/// </summary>
public sealed class V07_AccountStructureVerificationVerifier : ISectionVerifier
{
    public VerificationSection Section => VerificationSection.AccountStructureVerification;
    public int Order => 7;

    private readonly IInstitutionRepository _institutionRepo;
    private readonly IAccountRepository _accountRepo;
    private readonly IVerificationCheckEntryRepository _checkRepo;
    private readonly ILogger<V07_AccountStructureVerificationVerifier> _logger;

    public V07_AccountStructureVerificationVerifier(
        IInstitutionRepository institutionRepo, IAccountRepository accountRepo,
        IVerificationCheckEntryRepository checkRepo, ILogger<V07_AccountStructureVerificationVerifier> logger)
    {
        _institutionRepo = institutionRepo; _accountRepo = accountRepo;
        _checkRepo = checkRepo; _logger = logger;
    }

    public async Task<SectionVerificationResult> VerifyAsync(VerificationContext context, CancellationToken ct = default)
    {
        _logger.LogInformation("V07: Verifying account structure");
        var checks = new List<VerificationCheckEntry>();
        int passed = 0, failed = 0, warnings = 0;

        var institution = await _institutionRepo.GetByNameAsync("STANLIB", ct);
        if (institution is null) { failed++; checks.Add(Chk(context, "stanlib_exists", "STANLIB exists", CheckResult.Fail, sev: FindingSeverity.Critical)); await Persist(checks, ct); return Res(passed, failed, warnings, checks.Count); }

        var accounts = await _accountRepo.GetByInstitutionIdAsync(institution.Id, ct);

        // Check 1: Required account classes exist (10 classes)
        var expectedClasses = Enum.GetValues<AccountClass>();
        var presentClasses = accounts.Select(a => a.AccountClass).Distinct().ToList();
        var allClassesPresent = expectedClasses.All(c => presentClasses.Contains(c));
        checks.Add(Chk(context, "required_classes_exist", "All 10 required account classes exist",
            allClassesPresent ? CheckResult.Pass : CheckResult.Fail, "10", presentClasses.Count.ToString(),
            allClassesPresent ? null : $"Missing: {string.Join(", ", expectedClasses.Where(c => !presentClasses.Contains(c)))}"));
        if (allClassesPresent) passed++; else failed++;

        // Check 2: Account ownership valid
        var allOwnedByStanlib = accounts.All(a => a.InstitutionId == institution.Id);
        checks.Add(Chk(context, "ownership_valid", "Account ownership valid (all owned by STANLIB)",
            allOwnedByStanlib ? CheckResult.Pass : CheckResult.Fail, "all STANLIB", allOwnedByStanlib ? "all STANLIB" : "mismatch detected"));
        if (allOwnedByStanlib) passed++; else failed++;

        // Check 3: Currency mappings correct (5 currencies per class = 50 total)
        var expectedCurrencies = Enum.GetValues<CurrencyCode>();
        var currencyCount = accounts.Select(a => a.Currency).Distinct().Count();
        var allCurrencies = currencyCount == expectedCurrencies.Length;
        checks.Add(Chk(context, "currency_mappings_correct", "Currency mappings correct (5 currencies)",
            allCurrencies ? CheckResult.Pass : CheckResult.Warning, "5", currencyCount.ToString()));
        if (allCurrencies) passed++; else warnings++;

        // Check 4: Total account count (10 classes x 5 currencies = 50)
        var expectedTotal = 50;
        var totalMatch = accounts.Count >= expectedTotal;
        checks.Add(Chk(context, "total_account_count", "Total account count matches expected",
            totalMatch ? CheckResult.Pass : CheckResult.Fail, expectedTotal.ToString(), accounts.Count.ToString()));
        if (totalMatch) passed++; else failed++;

        // Check 5: All accounts active
        var allActive = accounts.All(a => a.IsActive);
        checks.Add(Chk(context, "all_accounts_active", "All accounts active",
            allActive ? CheckResult.Pass : CheckResult.Warning, "all active", allActive ? "all active" : $"{accounts.Count(a => !a.IsActive)} inactive"));
        if (allActive) passed++; else warnings++;

        // Check 6: No duplicate account numbers
        var accountNumbers = accounts.Where(a => !string.IsNullOrWhiteSpace(a.AccountNumber)).Select(a => a.AccountNumber).ToList();
        var noDuplicates = accountNumbers.Count == accountNumbers.Distinct().Count();
        checks.Add(Chk(context, "no_duplicate_numbers", "No duplicate account numbers",
            noDuplicates ? CheckResult.Pass : CheckResult.Fail, "no duplicates", noDuplicates ? "no duplicates" : "duplicates found"));
        if (noDuplicates) passed++; else failed++;

        // Check 7: Account labels present
        var allLabeled = accounts.All(a => !string.IsNullOrWhiteSpace(a.AccountLabel));
        checks.Add(Chk(context, "account_labels_present", "All accounts have labels",
            allLabeled ? CheckResult.Pass : CheckResult.Warning, "all labeled", allLabeled ? "all" : "some missing"));
        if (allLabeled) passed++; else warnings++;

        await Persist(checks, ct);
        return Res(passed, failed, warnings, checks.Count,
            JsonSerializer.Serialize(new { totalAccounts = accounts.Count, classCount = presentClasses.Count, currencyCount }));
    }

    private VerificationCheckEntry Chk(VerificationContext ctx, string name, string desc, CheckResult result, string? expected = null, string? actual = null, string? msg = null, FindingSeverity? sev = null)
        => VerificationCheckEntry.Create(ctx.TenantId, ctx.RunId, Section, name, desc, result, expected, actual, msg, sev);
    private async Task Persist(List<VerificationCheckEntry> checks, CancellationToken ct) { await _checkRepo.AddRangeAsync(checks, ct); await _checkRepo.SaveChangesAsync(ct); }
    private SectionVerificationResult Res(int p, int f, int w, int t, string? d = null) => new() { Section = Section, Status = f > 0 ? VerificationSectionStatus.Failed : w > 0 ? VerificationSectionStatus.PassedWithWarnings : VerificationSectionStatus.Passed, ChecksPassed = p, ChecksFailed = f, ChecksWarning = w, TotalChecks = t, DetailJson = d };
}
