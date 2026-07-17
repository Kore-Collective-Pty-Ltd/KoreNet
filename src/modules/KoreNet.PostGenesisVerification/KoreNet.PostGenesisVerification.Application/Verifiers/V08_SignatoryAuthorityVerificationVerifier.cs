using System.Text.Json;
using KoreNet.GenesisFinalization.Core.Enums;
using KoreNet.GenesisFinalization.Core.Interfaces;
using KoreNet.PostGenesisVerification.Core.Entities;
using KoreNet.PostGenesisVerification.Core.Enums;
using KoreNet.PostGenesisVerification.Core.Interfaces;
using Microsoft.Extensions.Logging;

namespace KoreNet.PostGenesisVerification.Application.Verifiers;

/// <summary>
/// Section 8 — Signatory Authority Verification.
/// Verifies Bryan Wayne Maiden signatory.
/// </summary>
public sealed class V08_SignatoryAuthorityVerificationVerifier : ISectionVerifier
{
    public VerificationSection Section => VerificationSection.SignatoryAuthorityVerification;
    public int Order => 8;

    private readonly IInstitutionRepository _institutionRepo;
    private readonly ISignatoryRepository _signatoryRepo;
    private readonly IVerificationCheckEntryRepository _checkRepo;
    private readonly ILogger<V08_SignatoryAuthorityVerificationVerifier> _logger;

    public V08_SignatoryAuthorityVerificationVerifier(
        IInstitutionRepository institutionRepo, ISignatoryRepository signatoryRepo,
        IVerificationCheckEntryRepository checkRepo, ILogger<V08_SignatoryAuthorityVerificationVerifier> logger)
    {
        _institutionRepo = institutionRepo; _signatoryRepo = signatoryRepo;
        _checkRepo = checkRepo; _logger = logger;
    }

    public async Task<SectionVerificationResult> VerifyAsync(VerificationContext context, CancellationToken ct = default)
    {
        _logger.LogInformation("V08: Verifying signatory authority");
        var checks = new List<VerificationCheckEntry>();
        int passed = 0, failed = 0, warnings = 0;

        var institution = await _institutionRepo.GetByNameAsync("STANLIB", ct);
        if (institution is null) { failed++; checks.Add(Chk(context, "stanlib_exists", "STANLIB exists", CheckResult.Fail, sev: FindingSeverity.Critical)); await Persist(checks, ct); return Res(passed, failed, warnings, checks.Count); }

        var signatory = await _signatoryRepo.GetByInstitutionIdAsync(institution.Id, ct);

        // Check 1: Signatory exists
        var exists = signatory is not null;
        checks.Add(Chk(context, "signatory_exists", "Signatory record exists", exists ? CheckResult.Pass : CheckResult.Fail, "exists", exists ? "found" : "not found", exists ? null : "No signatory found", exists ? null : FindingSeverity.Critical));
        if (exists) passed++; else failed++;

        if (signatory is null) { await Persist(checks, ct); return Res(passed, failed, warnings, checks.Count); }

        // Check 2: Correct name
        var correctName = signatory.FullName == "Bryan Wayne Maiden";
        checks.Add(Chk(context, "correct_name", "Signatory name is Bryan Wayne Maiden", correctName ? CheckResult.Pass : CheckResult.Fail, "Bryan Wayne Maiden", signatory.FullName));
        if (correctName) passed++; else failed++;

        // Check 3: Sole signatory flag set
        var isSole = signatory.IsSoleSignatory;
        checks.Add(Chk(context, "sole_signatory_flag", "Sole signatory flag set", isSole ? CheckResult.Pass : CheckResult.Fail, "true", isSole.ToString()));
        if (isSole) passed++; else failed++;

        // Check 4: Authority scopes active (AuthorityScopesJson present)
        var hasScopes = !string.IsNullOrWhiteSpace(signatory.AuthorityScopesJson);
        checks.Add(Chk(context, "authority_scopes_active", "Authority scopes defined", hasScopes ? CheckResult.Pass : CheckResult.Fail, "present", hasScopes ? "present" : "missing"));
        if (hasScopes) passed++; else failed++;

        // Check 5: Treasury authorization valid
        var hasTreasury = hasScopes && signatory.AuthorityScopesJson!.Contains("TreasuryOperations");
        checks.Add(Chk(context, "treasury_auth_valid", "Treasury authorization valid", hasTreasury ? CheckResult.Pass : CheckResult.Fail, "TreasuryOperations", hasTreasury ? "present" : "missing"));
        if (hasTreasury) passed++; else failed++;

        // Check 6: Vault authorization valid
        var hasVault = hasScopes && signatory.AuthorityScopesJson!.Contains("VaultAuthorization");
        checks.Add(Chk(context, "vault_auth_valid", "Vault authorization valid", hasVault ? CheckResult.Pass : CheckResult.Fail, "VaultAuthorization", hasVault ? "present" : "missing"));
        if (hasVault) passed++; else failed++;

        // Check 7: Corridor authorization valid
        var hasCorridor = hasScopes && signatory.AuthorityScopesJson!.Contains("CorridorActivation");
        checks.Add(Chk(context, "corridor_auth_valid", "Corridor authorization valid", hasCorridor ? CheckResult.Pass : CheckResult.Fail, "CorridorActivation", hasCorridor ? "present" : "missing"));
        if (hasCorridor) passed++; else failed++;

        // Check 8: Settlement approval valid
        var hasSettlement = hasScopes && signatory.AuthorityScopesJson!.Contains("SettlementApproval");
        checks.Add(Chk(context, "settlement_auth_valid", "Settlement approval valid", hasSettlement ? CheckResult.Pass : CheckResult.Fail, "SettlementApproval", hasSettlement ? "present" : "missing"));
        if (hasSettlement) passed++; else failed++;

        await Persist(checks, ct);
        return Res(passed, failed, warnings, checks.Count,
            JsonSerializer.Serialize(new { signatoryId = signatory.Id, name = signatory.FullName, isSoleSignatory = signatory.IsSoleSignatory }));
    }

    private VerificationCheckEntry Chk(VerificationContext ctx, string name, string desc, CheckResult result, string? expected = null, string? actual = null, string? msg = null, FindingSeverity? sev = null)
        => VerificationCheckEntry.Create(ctx.TenantId, ctx.RunId, Section, name, desc, result, expected, actual, msg, sev);
    private async Task Persist(List<VerificationCheckEntry> checks, CancellationToken ct) { await _checkRepo.AddRangeAsync(checks, ct); await _checkRepo.SaveChangesAsync(ct); }
    private SectionVerificationResult Res(int p, int f, int w, int t, string? d = null) => new() { Section = Section, Status = f > 0 ? VerificationSectionStatus.Failed : w > 0 ? VerificationSectionStatus.PassedWithWarnings : VerificationSectionStatus.Passed, ChecksPassed = p, ChecksFailed = f, ChecksWarning = w, TotalChecks = t, DetailJson = d };
}
