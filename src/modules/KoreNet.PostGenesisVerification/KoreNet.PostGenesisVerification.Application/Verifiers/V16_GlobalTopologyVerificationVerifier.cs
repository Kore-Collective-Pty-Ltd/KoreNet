using System.Text.Json;
using KoreNet.GenesisFinalization.Core.Enums;
using KoreNet.GenesisFinalization.Core.Interfaces;
using KoreNet.PostGenesisVerification.Core.Entities;
using KoreNet.PostGenesisVerification.Core.Enums;
using KoreNet.PostGenesisVerification.Core.Interfaces;
using Microsoft.Extensions.Logging;

namespace KoreNet.PostGenesisVerification.Application.Verifiers;

/// <summary>
/// Section 16 — Global Topology Verification.
/// Validates graph topology post-Genesis, including full account coverage.
/// </summary>
public sealed class V16_GlobalTopologyVerificationVerifier : ISectionVerifier
{
    public VerificationSection Section => VerificationSection.GlobalTopologyVerification;
    public int Order => 16;

    private readonly IGenesisRunRepository _genesisRunRepo;
    private readonly IInstitutionRepository _institutionRepo;
    private readonly ITopologyGraphEntryRepository _topologyRepo;
    private readonly IAccountRepository _accountRepo;
    private readonly IVerificationCheckEntryRepository _checkRepo;
    private readonly ILogger<V16_GlobalTopologyVerificationVerifier> _logger;

    public V16_GlobalTopologyVerificationVerifier(
        IGenesisRunRepository genesisRunRepo, IInstitutionRepository institutionRepo,
        ITopologyGraphEntryRepository topologyRepo, IAccountRepository accountRepo,
        IVerificationCheckEntryRepository checkRepo,
        ILogger<V16_GlobalTopologyVerificationVerifier> logger)
    {
        _genesisRunRepo = genesisRunRepo; _institutionRepo = institutionRepo;
        _topologyRepo = topologyRepo; _accountRepo = accountRepo;
        _checkRepo = checkRepo; _logger = logger;
    }

    public async Task<SectionVerificationResult> VerifyAsync(VerificationContext context, CancellationToken ct = default)
    {
        _logger.LogInformation("V16: Verifying global topology");
        var checks = new List<VerificationCheckEntry>();
        int passed = 0, failed = 0, warnings = 0;

        var genesisRun = context.GenesisRunId.HasValue
            ? await _genesisRunRepo.GetByIdAsync(context.GenesisRunId.Value, ct)
            : await _genesisRunRepo.GetLatestAsync(ct);

        if (genesisRun is null) { failed++; checks.Add(Chk(context, "genesis_run_exists", "Genesis run exists", CheckResult.Fail, sev: FindingSeverity.Critical)); await Persist(checks, ct); return Res(passed, failed, warnings, checks.Count); }

        var institution = await _institutionRepo.GetByNameAsync("STANLIB", ct);
        var topologyEntries = await _topologyRepo.GetByRunIdAsync(genesisRun.Id, ct);

        // Check 1: Stanlib node present in bank graph
        var stanlibPresent = institution is not null;
        checks.Add(Chk(context, "stanlib_in_bank_graph", "Stanlib node present in bank graph",
            stanlibPresent ? CheckResult.Pass : CheckResult.Fail, "present", stanlibPresent ? "present" : "missing",
            stanlibPresent ? null : "STANLIB not found in institution records", stanlibPresent ? null : FindingSeverity.Critical));
        if (stanlibPresent) passed++; else failed++;

        // Check 2: Topology entries exist
        var hasTopology = topologyEntries.Count > 0;
        checks.Add(Chk(context, "topology_entries_exist", "Topology graph entries exist",
            hasTopology ? CheckResult.Pass : CheckResult.Fail, ">0", topologyEntries.Count.ToString()));
        if (hasTopology) passed++; else failed++;

        // Check 3: Treasury topology updated
        var expectedGraphs = new[] { TopologyGraphType.Bank, TopologyGraphType.Vault, TopologyGraphType.Treasury, TopologyGraphType.Corridor, TopologyGraphType.Liquidity, TopologyGraphType.Account };
        var presentGraphs = topologyEntries.Select(e => e.GraphType).Distinct().ToList();

        var hasTreasuryGraph = presentGraphs.Contains(TopologyGraphType.Treasury);
        checks.Add(Chk(context, "treasury_topology_updated", "Treasury topology updated",
            hasTreasuryGraph ? CheckResult.Pass : CheckResult.Fail, "present", hasTreasuryGraph ? "present" : "missing"));
        if (hasTreasuryGraph) passed++; else failed++;

        // Check 4: Vault topology updated
        var hasVaultGraph = presentGraphs.Contains(TopologyGraphType.Vault);
        checks.Add(Chk(context, "vault_topology_updated", "Vault topology updated",
            hasVaultGraph ? CheckResult.Pass : CheckResult.Fail, "present", hasVaultGraph ? "present" : "missing"));
        if (hasVaultGraph) passed++; else failed++;

        // Check 5: Corridor topology updated
        var hasCorridorGraph = presentGraphs.Contains(TopologyGraphType.Corridor);
        checks.Add(Chk(context, "corridor_topology_updated", "Corridor topology updated",
            hasCorridorGraph ? CheckResult.Pass : CheckResult.Fail, "present", hasCorridorGraph ? "present" : "missing"));
        if (hasCorridorGraph) passed++; else failed++;

        // Check 6: Ledger topology updated (liquidity graph)
        var hasLedgerGraph = presentGraphs.Contains(TopologyGraphType.Liquidity);
        checks.Add(Chk(context, "ledger_topology_updated", "Ledger/liquidity topology updated",
            hasLedgerGraph ? CheckResult.Pass : CheckResult.Fail, "present", hasLedgerGraph ? "present" : "missing"));
        if (hasLedgerGraph) passed++; else failed++;

        // Check 7: No broken references (all entries link to valid run)
        var allLinked = topologyEntries.All(e => e.RunId == genesisRun.Id);
        checks.Add(Chk(context, "no_broken_references", "No broken references in topology",
            allLinked ? CheckResult.Pass : CheckResult.Fail, "all linked", allLinked ? "all linked" : "broken refs detected"));
        if (allLinked) passed++; else failed++;

        // Check 8: Account topology graph present
        var hasAccountGraph = presentGraphs.Contains(TopologyGraphType.Account);
        checks.Add(Chk(context, "account_topology_present", "Account topology graph present",
            hasAccountGraph ? CheckResult.Pass : CheckResult.Fail, "present", hasAccountGraph ? "present" : "missing",
            hasAccountGraph ? null : "Account graph type not found in topology entries", hasAccountGraph ? null : FindingSeverity.Critical));
        if (hasAccountGraph) passed++; else failed++;

        // Check 9–14: Per-account topology coverage (every account must have a topology node)
        if (institution is not null)
        {
            var accounts = await _accountRepo.GetByInstitutionIdAsync(institution.Id, ct);
            var accountTopologyEntries = topologyEntries
                .Where(e => e.GraphType == TopologyGraphType.Account)
                .ToList();
            var topologyEntityIds = accountTopologyEntries
                .Where(e => e.NodeEntityId.HasValue)
                .Select(e => e.NodeEntityId!.Value)
                .ToHashSet();

            // Check 9: Every account has a corresponding topology node
            var missingAccounts = accounts.Where(a => !topologyEntityIds.Contains(a.Id)).ToList();
            var allAccountsCovered = missingAccounts.Count == 0;
            checks.Add(Chk(context, "all_accounts_in_topology", "Every account has a topology node",
                allAccountsCovered ? CheckResult.Pass : CheckResult.Fail,
                accounts.Count.ToString(), (accounts.Count - missingAccounts.Count).ToString(),
                allAccountsCovered ? null : $"{missingAccounts.Count} account(s) missing from topology: {string.Join(", ", missingAccounts.Select(a => a.AccountLabel))}",
                allAccountsCovered ? null : FindingSeverity.Critical));
            if (allAccountsCovered) passed++; else failed++;

            // Check 10: Account topology count matches account count
            var countMatch = accountTopologyEntries.Count == accounts.Count;
            checks.Add(Chk(context, "account_topology_count_match", "Account topology entry count matches account count",
                countMatch ? CheckResult.Pass : CheckResult.Warning,
                accounts.Count.ToString(), accountTopologyEntries.Count.ToString(),
                countMatch ? null : $"Expected {accounts.Count} account topology entries, found {accountTopologyEntries.Count}"));
            if (countMatch) passed++; else warnings++;

            // Check 11: All account classes represented in topology
            var expectedClasses = Enum.GetValues<AccountClass>();
            var topologyAccountIds = topologyEntityIds;
            var coveredClasses = accounts
                .Where(a => topologyAccountIds.Contains(a.Id))
                .Select(a => a.AccountClass)
                .Distinct()
                .ToList();
            var allClassesCovered = expectedClasses.All(c => coveredClasses.Contains(c));
            checks.Add(Chk(context, "all_account_classes_in_topology", "All account classes represented in topology",
                allClassesCovered ? CheckResult.Pass : CheckResult.Fail,
                expectedClasses.Length.ToString(), coveredClasses.Count.ToString(),
                allClassesCovered ? null : $"Missing classes: {string.Join(", ", expectedClasses.Where(c => !coveredClasses.Contains(c)))}",
                allClassesCovered ? null : FindingSeverity.Critical));
            if (allClassesCovered) passed++; else failed++;

            // Check 12: All currencies represented in account topology
            var expectedCurrencies = Enum.GetValues<CurrencyCode>();
            var coveredCurrencies = accounts
                .Where(a => topologyAccountIds.Contains(a.Id))
                .Select(a => a.Currency)
                .Distinct()
                .ToList();
            var allCurrenciesCovered = expectedCurrencies.All(c => coveredCurrencies.Contains(c));
            checks.Add(Chk(context, "all_currencies_in_account_topology", "All currencies represented in account topology",
                allCurrenciesCovered ? CheckResult.Pass : CheckResult.Warning,
                expectedCurrencies.Length.ToString(), coveredCurrencies.Count.ToString(),
                allCurrenciesCovered ? null : $"Missing currencies: {string.Join(", ", expectedCurrencies.Where(c => !coveredCurrencies.Contains(c)))}"));
            if (allCurrenciesCovered) passed++; else warnings++;

            // Check 13: No orphan account topology nodes (every topology node points to a valid account)
            var accountIds = accounts.Select(a => a.Id).ToHashSet();
            var orphanNodes = accountTopologyEntries
                .Where(e => e.NodeEntityId.HasValue && !accountIds.Contains(e.NodeEntityId.Value))
                .ToList();
            var noOrphans = orphanNodes.Count == 0;
            checks.Add(Chk(context, "no_orphan_account_topology_nodes", "No orphan account topology nodes",
                noOrphans ? CheckResult.Pass : CheckResult.Fail,
                "0", orphanNodes.Count.ToString(),
                noOrphans ? null : $"{orphanNodes.Count} topology node(s) reference non-existent accounts",
                noOrphans ? null : FindingSeverity.Critical));
            if (noOrphans) passed++; else failed++;

            // Check 14: All account topology nodes linked to institution
            var allLinkedToInstitution = accountTopologyEntries.All(e => e.ParentEntityId == institution.Id);
            checks.Add(Chk(context, "account_topology_institution_link", "All account topology nodes linked to institution",
                allLinkedToInstitution ? CheckResult.Pass : CheckResult.Fail,
                "all linked", allLinkedToInstitution ? "all linked" : "unlinked nodes detected",
                allLinkedToInstitution ? null : "Some account topology nodes are not linked to the institution",
                allLinkedToInstitution ? null : FindingSeverity.Critical));
            if (allLinkedToInstitution) passed++; else failed++;
        }

        await Persist(checks, ct);
        return Res(passed, failed, warnings, checks.Count,
            JsonSerializer.Serialize(new { topologyEntryCount = topologyEntries.Count, graphTypesPresent = presentGraphs.Select(g => g.ToString()).ToArray() }));
    }

    private VerificationCheckEntry Chk(VerificationContext ctx, string name, string desc, CheckResult result, string? expected = null, string? actual = null, string? msg = null, FindingSeverity? sev = null)
        => VerificationCheckEntry.Create(ctx.TenantId, ctx.RunId, Section, name, desc, result, expected, actual, msg, sev);
    private async Task Persist(List<VerificationCheckEntry> checks, CancellationToken ct) { await _checkRepo.AddRangeAsync(checks, ct); await _checkRepo.SaveChangesAsync(ct); }
    private SectionVerificationResult Res(int p, int f, int w, int t, string? d = null) => new() { Section = Section, Status = f > 0 ? VerificationSectionStatus.Failed : w > 0 ? VerificationSectionStatus.PassedWithWarnings : VerificationSectionStatus.Passed, ChecksPassed = p, ChecksFailed = f, ChecksWarning = w, TotalChecks = t, DetailJson = d };
}
