using System.Text.Json;
using KoreNet.GenesisFinalization.Core.Entities;
using KoreNet.GenesisFinalization.Core.Enums;
using KoreNet.GenesisFinalization.Core.Interfaces;
using Microsoft.Extensions.Logging;

namespace KoreNet.GenesisFinalization.Application.Executors;

/// <summary>
/// Section 17 — Readiness Validation.
/// Runs final readiness checks: institution, signatory, accounts, treasury, vaults, corridors, toggles, ledger merge/sync.
/// </summary>
public sealed class S17_ReadinessValidationExecutor : ISectionExecutor
{
    public GenesisSection Section => GenesisSection.ReadinessValidation;
    public int Order => 17;

    private readonly IInstitutionRepository _institutionRepo;
    private readonly ISignatoryRepository _signatoryRepo;
    private readonly IAccountRepository _accountRepo;
    private readonly ITreasuryProfileRepository _treasuryRepo;
    private readonly IVaultRepository _vaultRepo;
    private readonly ICorridorRepository _corridorRepo;
    private readonly IToggleRepository _toggleRepo;
    private readonly ILedgerMergeJobRepository _mergeJobRepo;
    private readonly ILedgerSyncEventRepository _syncRepo;
    private readonly IGenesisAuditRepository _auditRepo;
    private readonly ILogger<S17_ReadinessValidationExecutor> _logger;

    public S17_ReadinessValidationExecutor(
        IInstitutionRepository institutionRepo,
        ISignatoryRepository signatoryRepo,
        IAccountRepository accountRepo,
        ITreasuryProfileRepository treasuryRepo,
        IVaultRepository vaultRepo,
        ICorridorRepository corridorRepo,
        IToggleRepository toggleRepo,
        ILedgerMergeJobRepository mergeJobRepo,
        ILedgerSyncEventRepository syncRepo,
        IGenesisAuditRepository auditRepo,
        ILogger<S17_ReadinessValidationExecutor> logger)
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
        _auditRepo = auditRepo;
        _logger = logger;
    }

    public async Task<SectionExecutionResult> ExecuteAsync(GenesisExecutionContext context, CancellationToken ct = default)
    {
        _logger.LogInformation("Section 17: Running readiness validation for STANLIB");

        var checks = new Dictionary<string, bool>();
        var details = new Dictionary<string, object>();

        // Institution registered
        var institution = await _institutionRepo.GetByIdAsync(context.InstitutionId, ct);
        checks["institution_registered"] = institution is not null;

        // Signatory authorized
        var signatory = await _signatoryRepo.GetByIdAsync(context.SignatoryId, ct);
        checks["signatory_authorized"] = signatory is not null && signatory.IsActive;

        // Accounts created
        var accounts = await _accountRepo.GetByInstitutionIdAsync(context.InstitutionId, ct);
        checks["accounts_created"] = accounts.Count > 0;
        details["account_count"] = accounts.Count;

        // Treasury configured
        var treasuryRoot = await _treasuryRepo.GetRootByInstitutionIdAsync(context.InstitutionId, ct);
        checks["treasury_configured"] = treasuryRoot is not null;

        // Vaults active
        var vaults = await _vaultRepo.GetByInstitutionIdAsync(context.InstitutionId, ct);
        checks["vaults_active"] = vaults.Count >= 5;
        details["vault_count"] = vaults.Count;

        // Corridors operational
        var corridors = await _corridorRepo.GetByInstitutionIdAsync(context.InstitutionId, ct);
        checks["corridors_operational"] = corridors.Count >= 6 && corridors.All(c => c.IsActive);
        details["corridor_count"] = corridors.Count;
        details["active_corridors"] = corridors.Count(c => c.IsActive);

        // Toggles correct
        var toggles = await _toggleRepo.GetByInstitutionIdAsync(context.InstitutionId, ct);
        checks["toggles_correct"] = toggles.Count >= 9;
        details["toggle_count"] = toggles.Count;

        // Ledger merge completed
        var mergeJobs = await _mergeJobRepo.GetByRunIdAsync(context.RunId, ct);
        var ledgerTypes = Enum.GetValues<LedgerType>();
        checks["ledger_merge_completed"] = mergeJobs.Count == ledgerTypes.Length
            && ledgerTypes.All(ledgerType => mergeJobs.Count(job => job.LedgerType == ledgerType
                && job.TenantId == context.TenantId && job.RunId == context.RunId
                && job.Status == LedgerMergeStatus.Completed) == 1);
        details["merge_jobs"] = mergeJobs.Count;

        // Ledger sync confirmed
        var syncEvents = await _syncRepo.GetByRunIdAsync(context.RunId, ct);
        checks["ledger_sync_confirmed"] = syncEvents.Count == ledgerTypes.Length
            && ledgerTypes.All(ledgerType => syncEvents.Count(sync => sync.LedgerType == ledgerType
                && sync.TenantId == context.TenantId && sync.RunId == context.RunId
                && sync.Status == LedgerSyncStatus.Completed && sync.CrossNodeParityConfirmed
                && !string.IsNullOrWhiteSpace(sync.ChecksumValue)) == 1);
        details["sync_events"] = syncEvents.Count;

        var allPassed = checks.Values.All(v => v);
        var readinessState = allPassed
            ? FinalReadinessState.FullyReady
            : FinalReadinessState.ReadyWithExceptions;

        await _auditRepo.AddAsync(GenesisAuditEntry.Create(
            context.TenantId, context.RunId, Section,
            "ReadinessValidationCompleted", "GenesisRun", context.RunId,
            $"ReadinessState:{readinessState}", allPassed,
            JsonSerializer.Serialize(new { checks, details, readinessState = readinessState.ToString() }),
            context.CorrelationId), ct);
        await _auditRepo.SaveChangesAsync(ct);

        _logger.LogInformation("Section 17 complete: Readiness={State}, Passed={Count}/{Total}",
            readinessState, checks.Count(c => c.Value), checks.Count);

        return new SectionExecutionResult
        {
            Section = Section,
            Status = SectionStatus.Completed,
            DetailJson = JsonSerializer.Serialize(new
            {
                readinessState = readinessState.ToString(),
                checksTotal = checks.Count,
                checksPassed = checks.Count(c => c.Value),
                checks,
                details
            })
        };
    }
}
