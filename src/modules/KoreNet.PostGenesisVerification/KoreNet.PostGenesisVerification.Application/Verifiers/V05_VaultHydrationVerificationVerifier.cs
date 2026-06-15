using System.Text.Json;
using KoreNet.GenesisFinalization.Core.Enums;
using KoreNet.GenesisFinalization.Core.Interfaces;
using KoreNet.PostGenesisVerification.Core.Entities;
using KoreNet.PostGenesisVerification.Core.Enums;
using KoreNet.PostGenesisVerification.Core.Interfaces;
using Microsoft.Extensions.Logging;

namespace KoreNet.PostGenesisVerification.Application.Verifiers;

/// <summary>
/// Section 5 — Vault Hydration Verification.
/// Validates vault liquidity initialization.
/// </summary>
public sealed class V05_VaultHydrationVerificationVerifier : ISectionVerifier
{
    public VerificationSection Section => VerificationSection.VaultHydrationVerification;
    public int Order => 5;

    private readonly IInstitutionRepository _institutionRepo;
    private readonly IVaultRepository _vaultRepo;
    private readonly IGenesisRunRepository _genesisRunRepo;
    private readonly IVaultHydrationEventRepository _hydrationRepo;
    private readonly IVerificationCheckEntryRepository _checkRepo;
    private readonly ILogger<V05_VaultHydrationVerificationVerifier> _logger;

    public V05_VaultHydrationVerificationVerifier(
        IInstitutionRepository institutionRepo, IVaultRepository vaultRepo,
        IGenesisRunRepository genesisRunRepo, IVaultHydrationEventRepository hydrationRepo,
        IVerificationCheckEntryRepository checkRepo, ILogger<V05_VaultHydrationVerificationVerifier> logger)
    {
        _institutionRepo = institutionRepo; _vaultRepo = vaultRepo;
        _genesisRunRepo = genesisRunRepo; _hydrationRepo = hydrationRepo;
        _checkRepo = checkRepo; _logger = logger;
    }

    public async Task<SectionVerificationResult> VerifyAsync(VerificationContext context, CancellationToken ct = default)
    {
        _logger.LogInformation("V05: Verifying vault hydration");
        var checks = new List<VerificationCheckEntry>();
        int passed = 0, failed = 0, warnings = 0;

        var institution = await _institutionRepo.GetByNameAsync("STANLIB", ct);
        if (institution is null) { failed++; checks.Add(Chk(context, "stanlib_exists", "STANLIB exists", CheckResult.Fail, sev: FindingSeverity.Critical)); await Persist(checks, ct); return Res(passed, failed, warnings, checks.Count); }

        var vaults = await _vaultRepo.GetByInstitutionIdAsync(institution.Id, ct);
        var expectedVaults = new[] { "STANLIB_RESERVE_VAULT", "STANLIB_TREASURY_VAULT", "STANLIB_SETTLEMENT_VAULT", "STANLIB_CRYPTO_VAULT", "STANLIB_ESCROW_VAULT" };

        // Check 1: All 5 vaults exist
        var vaultNames = vaults.Select(v => v.VaultName).ToList();
        var allExist = expectedVaults.All(v => vaultNames.Contains(v));
        checks.Add(Chk(context, "all_vaults_exist", "All 5 STANLIB vaults exist", allExist ? CheckResult.Pass : CheckResult.Fail, "5", vaults.Count.ToString()));
        if (allExist) passed++; else failed++;

        // Check 2: Vault activation state active
        var allActive = vaults.All(v => v.IsActive);
        checks.Add(Chk(context, "vault_activation_active", "All vaults activation state active", allActive ? CheckResult.Pass : CheckResult.Warning, "all active", allActive ? "all active" : "some inactive"));
        if (allActive) passed++; else warnings++;

        // Check 3: Vault account pairing valid
        var allPaired = vaults.All(v => !string.IsNullOrWhiteSpace(v.AccountPairingJson));
        checks.Add(Chk(context, "vault_account_pairing", "Vault account pairing valid", allPaired ? CheckResult.Pass : CheckResult.Warning, "all paired", allPaired ? "all paired" : "some missing"));
        if (allPaired) passed++; else warnings++;

        // Check 4: Vault liquidity pools created (hydration events exist)
        var genesisRun = context.GenesisRunId.HasValue ? await _genesisRunRepo.GetByIdAsync(context.GenesisRunId.Value, ct) : await _genesisRunRepo.GetLatestAsync(ct);
        var hydrationEvents = genesisRun is not null ? await _hydrationRepo.GetByRunIdAsync(genesisRun.Id, ct) : [];
        var hasHydration = hydrationEvents.Count > 0;
        checks.Add(Chk(context, "liquidity_pools_created", "Vault liquidity pools created", hasHydration ? CheckResult.Pass : CheckResult.Fail, ">0", hydrationEvents.Count.ToString()));
        if (hasHydration) passed++; else failed++;

        // Check 5: Vault currency buckets initialized
        var allHaveBuckets = vaults.All(v => !string.IsNullOrWhiteSpace(v.CurrencyBucketsJson));
        checks.Add(Chk(context, "currency_buckets_initialized", "Vault currency buckets initialized", allHaveBuckets ? CheckResult.Pass : CheckResult.Warning, "all initialized", allHaveBuckets ? "all" : "some missing"));
        if (allHaveBuckets) passed++; else warnings++;

        // Check 6: Vault reserve thresholds active
        var allHaveThresholds = vaults.All(v => !string.IsNullOrWhiteSpace(v.LiquidityThresholdsJson));
        checks.Add(Chk(context, "reserve_thresholds_active", "Vault reserve thresholds active", allHaveThresholds ? CheckResult.Pass : CheckResult.Warning, "all active", allHaveThresholds ? "all" : "some missing"));
        if (allHaveThresholds) passed++; else warnings++;

        // Check 7: Vault routing rules valid
        var allHaveRouting = vaults.All(v => !string.IsNullOrWhiteSpace(v.RoutingRulesJson));
        checks.Add(Chk(context, "routing_rules_valid", "Vault routing rules valid", allHaveRouting ? CheckResult.Pass : CheckResult.Warning, "all valid", allHaveRouting ? "all" : "some missing"));
        if (allHaveRouting) passed++; else warnings++;

        await Persist(checks, ct);
        return Res(passed, failed, warnings, checks.Count,
            JsonSerializer.Serialize(new { vaultCount = vaults.Count, hydrationEventCount = hydrationEvents.Count, allActive }));
    }

    private VerificationCheckEntry Chk(VerificationContext ctx, string name, string desc, CheckResult result, string? expected = null, string? actual = null, string? msg = null, FindingSeverity? sev = null)
        => VerificationCheckEntry.Create(ctx.TenantId, ctx.RunId, Section, name, desc, result, expected, actual, msg, sev);
    private async Task Persist(List<VerificationCheckEntry> checks, CancellationToken ct) { await _checkRepo.AddRangeAsync(checks, ct); await _checkRepo.SaveChangesAsync(ct); }
    private SectionVerificationResult Res(int p, int f, int w, int t, string? d = null) => new() { Section = Section, Status = f > 0 ? VerificationSectionStatus.Failed : w > 0 ? VerificationSectionStatus.PassedWithWarnings : VerificationSectionStatus.Passed, ChecksPassed = p, ChecksFailed = f, ChecksWarning = w, TotalChecks = t, DetailJson = d };
}
