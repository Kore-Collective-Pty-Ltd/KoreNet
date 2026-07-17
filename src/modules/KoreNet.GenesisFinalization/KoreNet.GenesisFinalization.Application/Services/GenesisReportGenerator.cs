using System.Text.Json;
using KoreNet.GenesisFinalization.Core.Entities;
using KoreNet.GenesisFinalization.Core.Enums;
using KoreNet.GenesisFinalization.Core.Interfaces;
using Microsoft.Extensions.Logging;

namespace KoreNet.GenesisFinalization.Application.Services;

/// <summary>
/// Generates the final Genesis report (Section 18).
/// </summary>
public sealed class GenesisReportGenerator : IGenesisReportGenerator
{
    private readonly IInstitutionRepository _institutionRepo;
    private readonly ISignatoryRepository _signatoryRepo;
    private readonly IAccountRepository _accountRepo;
    private readonly ITreasuryProfileRepository _treasuryRepo;
    private readonly IVaultRepository _vaultRepo;
    private readonly ICorridorRepository _corridorRepo;
    private readonly IToggleRepository _toggleRepo;
    private readonly ILedgerMergeJobRepository _mergeJobRepo;
    private readonly ILedgerSyncEventRepository _syncRepo;
    private readonly IGenesisReportRepository _reportRepo;
    private readonly ILogger<GenesisReportGenerator> _logger;

    public GenesisReportGenerator(
        IInstitutionRepository institutionRepo,
        ISignatoryRepository signatoryRepo,
        IAccountRepository accountRepo,
        ITreasuryProfileRepository treasuryRepo,
        IVaultRepository vaultRepo,
        ICorridorRepository corridorRepo,
        IToggleRepository toggleRepo,
        ILedgerMergeJobRepository mergeJobRepo,
        ILedgerSyncEventRepository syncRepo,
        IGenesisReportRepository reportRepo,
        ILogger<GenesisReportGenerator> logger)
    {
        _institutionRepo = institutionRepo;
        _signatoryRepo = signatoryRepo;
        _accountRepo = accountRepo;
        _treasuryRepo = treasuryRepo;
        _vaultRepo = vaultRepo;
        _corridorRepo = corridorRepo;
        _toggleRepo = toggleRepo;
        _mergeJobRepo = mergeJobRepo;
        _syncRepo = syncRepo;
        _reportRepo = reportRepo;
        _logger = logger;
    }

    public async Task GenerateAllReportsAsync(Guid tenantId, Guid runId, CancellationToken ct = default)
    {
        _logger.LogInformation("Generating final Genesis reports for run {RunId}", runId);

        var institution = await _institutionRepo.GetByNameAsync("STANLIB", ct);
        if (institution is null)
        {
            _logger.LogWarning("STANLIB institution not found, generating partial report");
        }

        var institutionId = institution?.Id ?? Guid.Empty;
        var signatory = institutionId != Guid.Empty
            ? await _signatoryRepo.GetByInstitutionIdAsync(institutionId, ct)
            : null;
        var accounts = institutionId != Guid.Empty
            ? await _accountRepo.GetByInstitutionIdAsync(institutionId, ct)
            : new List<AccountRecord>();
        var treasuryProfiles = institutionId != Guid.Empty
            ? await _treasuryRepo.GetByInstitutionIdAsync(institutionId, ct)
            : new List<TreasuryProfile>();
        var vaults = institutionId != Guid.Empty
            ? await _vaultRepo.GetByInstitutionIdAsync(institutionId, ct)
            : new List<VaultRecord>();
        var corridors = institutionId != Guid.Empty
            ? await _corridorRepo.GetByInstitutionIdAsync(institutionId, ct)
            : new List<CorridorRecord>();
        var toggles = institutionId != Guid.Empty
            ? await _toggleRepo.GetByInstitutionIdAsync(institutionId, ct)
            : new List<ToggleRecord>();
        var mergeJobs = await _mergeJobRepo.GetByRunIdAsync(runId, ct);
        var syncEvents = await _syncRepo.GetByRunIdAsync(runId, ct);

        // Determine readiness state
        var allMerged = mergeJobs.Count > 0 && mergeJobs.All(j => j.Status == LedgerMergeStatus.Completed);
        var allSynced = syncEvents.Count > 0 && syncEvents.All(s => s.Status == LedgerSyncStatus.Completed);
        var hasInstitution = institution is not null;
        var hasSignatory = signatory is not null;

        var readinessState = (hasInstitution && hasSignatory && allMerged && allSynced)
            ? FinalReadinessState.FullyReady
            : (hasInstitution && hasSignatory)
                ? FinalReadinessState.ReadyWithExceptions
                : FinalReadinessState.NotReady;

        var contentJson = JsonSerializer.Serialize(new
        {
            institution = institution is null ? null : new
            {
                id = institution.Id,
                name = institution.InstitutionName,
                country = institution.Country,
                type = institution.Type.ToString()
            },
            signatory = signatory is null ? null : new
            {
                id = signatory.Id,
                name = signatory.FullName,
                role = signatory.Role,
                isSoleSignatory = signatory.IsSoleSignatory,
                isActive = signatory.IsActive
            },
            accounts = new
            {
                total = accounts.Count,
                items = accounts.Select(a => new
                {
                    id = a.Id,
                    accountClass = a.AccountClass.ToString(),
                    currency = a.Currency.ToString(),
                    label = a.AccountLabel
                }).ToArray()
            },
            vaults = new
            {
                total = vaults.Count,
                items = vaults.Select(v => new
                {
                    id = v.Id,
                    type = v.VaultType.ToString(),
                    name = v.VaultName,
                    isActive = v.IsActive
                }).ToArray()
            },
            treasury = new
            {
                total = treasuryProfiles.Count,
                root = treasuryProfiles.FirstOrDefault(t => t.IsRoot)?.Id,
                desks = treasuryProfiles.Where(t => !t.IsRoot).Select(t => new
                {
                    id = t.Id,
                    desk = t.Desk?.ToString(),
                    name = t.TreasuryName
                }).ToArray()
            },
            corridors = new
            {
                total = corridors.Count,
                items = corridors.Select(c => new
                {
                    id = c.Id,
                    correspondent = c.Correspondent.ToString(),
                    name = c.CorridorName,
                    isActive = c.IsActive
                }).ToArray()
            },
            toggles = new
            {
                total = toggles.Count,
                items = toggles.Select(t => new
                {
                    id = t.Id,
                    name = t.ToggleName,
                    type = t.ToggleType.ToString(),
                    isEnabled = t.IsEnabled
                }).ToArray()
            },
            ledgerMerge = new
            {
                totalJobs = mergeJobs.Count,
                allMerged,
                jobs = mergeJobs.Select(j => new
                {
                    id = j.Id,
                    ledgerType = j.LedgerType.ToString(),
                    status = j.Status.ToString()
                }).ToArray()
            },
            ledgerSync = new
            {
                totalEvents = syncEvents.Count,
                allSynced,
                events = syncEvents.Select(s => new
                {
                    id = s.Id,
                    ledgerType = s.LedgerType.ToString(),
                    status = s.Status.ToString()
                }).ToArray()
            }
        });

        var report = GenesisReport.Create(
            tenantId,
            runId,
            "GenesisFinalizationReport",
            "KORENET_GENESIS_GLOBAL_FINALIZATION — Full Report",
            readinessState,
            contentJson);

        await _reportRepo.AddAsync(report, ct);
        await _reportRepo.SaveChangesAsync(ct);

        _logger.LogInformation("Final Genesis report generated: {Id}, ReadinessState={State}", report.Id, readinessState);
    }
}
