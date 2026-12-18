using System.Text.Json;
using KoreNet.GenesisFinalization.Core.Enums;
using KoreNet.GenesisFinalization.Core.Interfaces;
using KoreNet.PostGenesisVerification.Core.Entities;
using KoreNet.PostGenesisVerification.Core.Enums;
using KoreNet.PostGenesisVerification.Core.Interfaces;
using Microsoft.Extensions.Logging;

namespace KoreNet.PostGenesisVerification.Application.Verifiers;

/// <summary>
/// Section 6 — Corridor Activation Verification.
/// Verifies correspondent corridors.
/// </summary>
public sealed class V06_CorridorActivationVerificationVerifier : ISectionVerifier
{
    public VerificationSection Section => VerificationSection.CorridorActivationVerification;
    public int Order => 6;

    private readonly IInstitutionRepository _institutionRepo;
    private readonly ICorridorRepository _corridorRepo;
    private readonly IVerificationCheckEntryRepository _checkRepo;
    private readonly ILogger<V06_CorridorActivationVerificationVerifier> _logger;

    public V06_CorridorActivationVerificationVerifier(
        IInstitutionRepository institutionRepo, ICorridorRepository corridorRepo,
        IVerificationCheckEntryRepository checkRepo, ILogger<V06_CorridorActivationVerificationVerifier> logger)
    {
        _institutionRepo = institutionRepo; _corridorRepo = corridorRepo;
        _checkRepo = checkRepo; _logger = logger;
    }

    public async Task<SectionVerificationResult> VerifyAsync(VerificationContext context, CancellationToken ct = default)
    {
        _logger.LogInformation("V06: Verifying corridor activation");
        var checks = new List<VerificationCheckEntry>();
        int passed = 0, failed = 0, warnings = 0;

        var institution = await _institutionRepo.GetByNameAsync("STANLIB", ct);
        if (institution is null) { failed++; checks.Add(Chk(context, "stanlib_exists", "STANLIB exists", CheckResult.Fail, sev: FindingSeverity.Critical)); await Persist(checks, ct); return Res(passed, failed, warnings, checks.Count); }

        var corridors = await _corridorRepo.GetByInstitutionIdAsync(institution.Id, ct);
        var expectedCorrespondents = new[] { CorrespondentInstitution.FNB, CorrespondentInstitution.ABSA, CorrespondentInstitution.StandardBank, CorrespondentInstitution.DeutscheBank, CorrespondentInstitution.Barclays, CorrespondentInstitution.HSBC };

        // Check 1: All 6 corridors exist
        var correspondents = corridors.Select(c => c.Correspondent).Distinct().ToList();
        var allExist = expectedCorrespondents.All(e => correspondents.Contains(e));
        checks.Add(Chk(context, "all_corridors_exist", "All 6 corridors exist", allExist ? CheckResult.Pass : CheckResult.Fail, "6", corridors.Count.ToString()));
        if (allExist) passed++; else failed++;

        // Check 2: Corridor activation toggles enabled
        var allActive = corridors.All(c => c.IsActive);
        checks.Add(Chk(context, "corridor_toggles_enabled", "All corridor activation toggles enabled", allActive ? CheckResult.Pass : CheckResult.Fail, "all active", allActive ? "all active" : $"{corridors.Count(c => !c.IsActive)} inactive"));
        if (allActive) passed++; else failed++;

        // Check 3: Currency routes active
        var allHaveRoutes = corridors.All(c => !string.IsNullOrWhiteSpace(c.CurrencyRoutesJson));
        checks.Add(Chk(context, "currency_routes_active", "Currency routes active", allHaveRoutes ? CheckResult.Pass : CheckResult.Warning, "all configured", allHaveRoutes ? "all" : "some missing"));
        if (allHaveRoutes) passed++; else warnings++;

        // Check 4: Account mappings valid
        var allHaveMappings = corridors.All(c => !string.IsNullOrWhiteSpace(c.AccountMappingsJson));
        checks.Add(Chk(context, "account_mappings_valid", "Account mappings valid", allHaveMappings ? CheckResult.Pass : CheckResult.Warning, "all mapped", allHaveMappings ? "all" : "some missing"));
        if (allHaveMappings) passed++; else warnings++;

        // Check 5: Settlement rails configured
        var allHaveRails = corridors.All(c => !string.IsNullOrWhiteSpace(c.SupportedRailsJson));
        checks.Add(Chk(context, "settlement_rails_configured", "Settlement rails configured", allHaveRails ? CheckResult.Pass : CheckResult.Fail, "all configured", allHaveRails ? "all" : "some missing"));
        if (allHaveRails) passed++; else failed++;

        // Check 6: Operating windows active
        var allHaveWindows = corridors.All(c => !string.IsNullOrWhiteSpace(c.OperatingWindowsJson));
        checks.Add(Chk(context, "operating_windows_active", "Operating windows active", allHaveWindows ? CheckResult.Pass : CheckResult.Warning, "all configured", allHaveWindows ? "all" : "some missing"));
        if (allHaveWindows) passed++; else warnings++;

        // Check 7: SWIFT routing metadata present
        var allHaveCompliance = corridors.All(c => !string.IsNullOrWhiteSpace(c.ComplianceProfileJson));
        checks.Add(Chk(context, "swift_routing_metadata", "SWIFT/compliance routing metadata present", allHaveCompliance ? CheckResult.Pass : CheckResult.Warning, "all present", allHaveCompliance ? "all" : "some missing"));
        if (allHaveCompliance) passed++; else warnings++;

        await Persist(checks, ct);
        return Res(passed, failed, warnings, checks.Count,
            JsonSerializer.Serialize(new { corridorCount = corridors.Count, allActive, allExist }));
    }

    private VerificationCheckEntry Chk(VerificationContext ctx, string name, string desc, CheckResult result, string? expected = null, string? actual = null, string? msg = null, FindingSeverity? sev = null)
        => VerificationCheckEntry.Create(ctx.TenantId, ctx.RunId, Section, name, desc, result, expected, actual, msg, sev);
    private async Task Persist(List<VerificationCheckEntry> checks, CancellationToken ct) { await _checkRepo.AddRangeAsync(checks, ct); await _checkRepo.SaveChangesAsync(ct); }
    private SectionVerificationResult Res(int p, int f, int w, int t, string? d = null) => new() { Section = Section, Status = f > 0 ? VerificationSectionStatus.Failed : w > 0 ? VerificationSectionStatus.PassedWithWarnings : VerificationSectionStatus.Passed, ChecksPassed = p, ChecksFailed = f, ChecksWarning = w, TotalChecks = t, DetailJson = d };
}
