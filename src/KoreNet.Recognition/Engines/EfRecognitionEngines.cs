using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using Fabric.Data.Data;
using Fabric.Data.Entities;
using KoreNet.Recognition.Models;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;

namespace KoreNet.Recognition.Engines;

/// <summary>
/// Shared durable-epoch accessor — the recognition epoch is a singleton row so
/// all pods mint artifacts under the same EpochId/GenesisHash instead of each
/// generating their own on startup.
/// </summary>
internal static class DurableEpochAccessor
{
    private const string EpochKey = "current";

    public static async Task<EpochIdentifier> GetOrCreateAsync(
        FabricDbContext db, CancellationToken ct)
    {
        var row = await db.RecognitionEpochs
            .FirstOrDefaultAsync(e => e.EpochKey == EpochKey, ct);

        if (row == null)
        {
            var fresh = EpochIdentifier.Generate();
            row = new RecognitionEpochEntity
            {
                EpochKey = EpochKey,
                EpochId = fresh.EpochId,
                GenesisHash = fresh.GenesisHash,
                EpochTimestampUtc = fresh.EpochTimestamp,
                EpochSequence = fresh.EpochSequence,
                EpochState = fresh.EpochState
            };
            db.RecognitionEpochs.Add(row);
            await db.SaveChangesAsync(ct);
        }

        return new EpochIdentifier
        {
            EpochId = row.EpochId,
            GenesisHash = row.GenesisHash,
            EpochTimestamp = row.EpochTimestampUtc,
            EpochSequence = row.EpochSequence,
            EpochState = row.EpochState
        };
    }
}

/// <summary>
/// EF-backed ILedgerMappingEngine — mappings persist in FabricDbContext keyed
/// by VaultId (the in-memory engine's dictionary key), under a durable shared
/// epoch. Validation and GL-code derivation are a faithful port.
/// </summary>
public class EfLedgerMappingEngine : ILedgerMappingEngine
{
    private readonly FabricDbContext _db;
    private readonly ILogger<EfLedgerMappingEngine> _logger;
    private EpochIdentifier? _epoch;

    private static readonly Dictionary<string, string> GlCodePrefixes = new()
    {
        ["CUSTODY"] = "1100",
        ["SETTLEMENT"] = "1200",
        ["NOSTRO"] = "1300",
        ["VOSTRO"] = "2100",
        ["SUSPENSE"] = "2200",
        ["TREASURY"] = "1400",
        ["ESCROW"] = "1500",
        ["OPERATIONAL"] = "1600",
        ["DEFAULT"] = "1000"
    };

    private static readonly Dictionary<string, string> CurrencySuffixes = new()
    {
        ["USD"] = "01",
        ["EUR"] = "02",
        ["GBP"] = "03",
        ["ZAR"] = "04",
        ["AED"] = "05",
        ["CHF"] = "06",
        ["JPY"] = "07",
        ["CNY"] = "08",
        ["AUD"] = "09",
        ["CAD"] = "10",
        ["DEFAULT"] = "99"
    };

    public EfLedgerMappingEngine(FabricDbContext db, ILogger<EfLedgerMappingEngine> logger)
    {
        _db = db;
        _logger = logger;
        _logger.LogInformation("EfLedgerMappingEngine initialized - durable ledger mappings");
    }

    public EpochIdentifier GetCurrentEpoch()
    {
        return _epoch ?? EpochIdentifier.Generate();
    }

    private async Task<EpochIdentifier> EnsureEpochAsync(CancellationToken ct)
    {
        return _epoch ??= await DurableEpochAccessor.GetOrCreateAsync(_db, ct);
    }

    public async Task<LedgerMappingResult> CreateMappingAsync(
        LedgerMappingRequest request, CancellationToken ct = default)
    {
        try
        {
            var epoch = await EnsureEpochAsync(ct);

            _logger.LogInformation(
                "Creating ledger mapping for VaultId: {VaultId}, BankAccountId: {BankAccountId}",
                SanitizeForLog(request.VaultId),
                SanitizeForLog(request.BankAccountId));

            var mappingId = GenerateMappingId(request.VaultId, request.BankAccountId);
            var glCode = string.IsNullOrEmpty(request.GeneralLedgerCode)
                ? GenerateGlCode(request.VaultType, request.Currency, request.BankCode)
                : request.GeneralLedgerCode;

            var entity = new RecognitionLedgerMappingEntity
            {
                MappingId = mappingId,
                EpochId = epoch.EpochId,
                GenesisHash = epoch.GenesisHash,
                VaultId = request.VaultId,
                VaultName = request.VaultName,
                VaultType = request.VaultType,
                BankAccountId = request.BankAccountId,
                BankAccountNumber = request.BankAccountNumber,
                BankAccountName = request.BankAccountName,
                BankCode = request.BankCode,
                BankBic = request.BankBic,
                BankCountry = request.BankCountry,
                GeneralLedgerCode = glCode,
                GeneralLedgerName = GenerateGlName(request.VaultType, request.Currency),
                GeneralLedgerCategory = DetermineGlCategory(request.VaultType),
                Currency = request.Currency,
                MappingStatus = "ACTIVE",
                CreatedAtUtc = DateTime.UtcNow,
                // FAIL-CLOSED: no confirmed external ledger sync has occurred.
                SyncStatus = "PENDING",
                LastSyncAtUtc = null,
                MetadataJson = JsonSerializer.Serialize(request.Metadata ?? new Dictionary<string, string>())
            };

            var model = ToModel(entity);
            var isValid = await ValidateMappingAsync(model, ct);
            if (!isValid)
            {
                return new LedgerMappingResult
                {
                    Success = false,
                    ErrorCode = "VALIDATION_FAILED",
                    ErrorMessage = "Mapping validation failed"
                };
            }

            var existing = await _db.RecognitionLedgerMappings
                .FirstOrDefaultAsync(m => m.VaultId == request.VaultId, ct);

            if (existing == null)
            {
                _db.RecognitionLedgerMappings.Add(entity);
            }
            else
            {
                entity.MappingId = existing.MappingId;
                _db.Entry(existing).CurrentValues.SetValues(entity);
            }

            await _db.SaveChangesAsync(ct);

            _logger.LogInformation(
                "Created ledger mapping {MappingId} with GL code {GlCode}",
                SanitizeForLog(entity.MappingId), glCode);

            return new LedgerMappingResult
            {
                Success = true,
                MappingId = entity.MappingId,
                EpochId = epoch.EpochId,
                GenesisHash = epoch.GenesisHash,
                Mapping = model
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to create ledger mapping for VaultId: {VaultId}");
            throw;
        }
    }

    public async Task<LedgerMappingEntry?> GetMappingAsync(
        string vaultId, CancellationToken ct = default)
    {
        var entity = await _db.RecognitionLedgerMappings.AsNoTracking()
            .FirstOrDefaultAsync(m => m.VaultId == vaultId, ct);
        return entity == null ? null : ToModel(entity);
    }

    public async Task<List<LedgerMappingEntry>> GetMappingsByBankAccountAsync(
        string bankAccountId, CancellationToken ct = default)
    {
        var entities = await _db.RecognitionLedgerMappings.AsNoTracking()
            .Where(m => m.BankAccountId == bankAccountId).ToListAsync(ct);
        return entities.Select(ToModel).ToList();
    }

    public async Task<List<LedgerMappingEntry>> GetMappingsByGlCodeAsync(
        string glCode, CancellationToken ct = default)
    {
        var entities = await _db.RecognitionLedgerMappings.AsNoTracking()
            .Where(m => m.GeneralLedgerCode == glCode).ToListAsync(ct);
        return entities.Select(ToModel).ToList();
    }

    public async Task<LedgerMappingResult> UpdateMappingAsync(
        string mappingId, LedgerMappingUpdateRequest request, CancellationToken ct = default)
    {
        try
        {
            var epoch = await EnsureEpochAsync(ct);

            var entity = await _db.RecognitionLedgerMappings
                .FirstOrDefaultAsync(m => m.MappingId == mappingId, ct);

            if (entity == null)
            {
                return new LedgerMappingResult
                {
                    Success = false,
                    ErrorCode = "NOT_FOUND",
                    ErrorMessage = $"Mapping {mappingId} not found"
                };
            }

            if (!string.IsNullOrEmpty(request.BankAccountNumber))
                entity.BankAccountNumber = request.BankAccountNumber;

            if (!string.IsNullOrEmpty(request.BankAccountName))
                entity.BankAccountName = request.BankAccountName;

            if (!string.IsNullOrEmpty(request.GeneralLedgerCode))
                entity.GeneralLedgerCode = request.GeneralLedgerCode;

            if (!string.IsNullOrEmpty(request.MappingStatus))
                entity.MappingStatus = request.MappingStatus;

            // FAIL-CLOSED: a DB update is not a confirmed external ledger sync.
            entity.SyncStatus = "PENDING";

            if (request.Metadata != null)
            {
                var metadata =
                    JsonSerializer.Deserialize<Dictionary<string, string>>(entity.MetadataJson) ?? new();
                foreach (var kvp in request.Metadata)
                    metadata[kvp.Key] = kvp.Value;
                entity.MetadataJson = JsonSerializer.Serialize(metadata);
            }

            var model = ToModel(entity);
            var isValid = await ValidateMappingAsync(model, ct);
            if (!isValid)
            {
                return new LedgerMappingResult
                {
                    Success = false,
                    ErrorCode = "VALIDATION_FAILED",
                    ErrorMessage = "Updated mapping validation failed"
                };
            }

            await _db.SaveChangesAsync(ct);

            _logger.LogInformation("Updated ledger mapping {MappingId}", SanitizeForLog(mappingId));

            return new LedgerMappingResult
            {
                Success = true,
                MappingId = mappingId,
                EpochId = epoch.EpochId,
                GenesisHash = epoch.GenesisHash,
                Mapping = model
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to update ledger mapping {MappingId}");
            throw;
        }
    }

    public Task<bool> ValidateMappingAsync(
        LedgerMappingEntry mapping, CancellationToken ct = default)
    {
        if (string.IsNullOrEmpty(mapping.VaultId))
        {
            _logger.LogWarning("Mapping validation failed: VaultId is required");
            return Task.FromResult(false);
        }

        if (string.IsNullOrEmpty(mapping.BankAccountId))
        {
            _logger.LogWarning("Mapping validation failed: BankAccountId is required");
            return Task.FromResult(false);
        }

        if (string.IsNullOrEmpty(mapping.GeneralLedgerCode))
        {
            _logger.LogWarning("Mapping validation failed: GeneralLedgerCode is required");
            return Task.FromResult(false);
        }

        if (string.IsNullOrEmpty(mapping.EpochId) || string.IsNullOrEmpty(mapping.GenesisHash))
        {
            _logger.LogWarning("Mapping validation failed: EpochId and GenesisHash are required");
            return Task.FromResult(false);
        }

        return Task.FromResult(true);
    }

    public Task<string> ExportMappingsToCsvAsync(
        List<LedgerMappingEntry> mappings, EpochIdentifier epoch, CancellationToken ct = default)
    {
        var sb = new StringBuilder();

        sb.AppendLine("# Ledger Mapping Export");
        sb.AppendLine($"# EpochId: {epoch.EpochId}");
        sb.AppendLine($"# GenesisHash: {epoch.GenesisHash}");
        sb.AppendLine($"# Generated: {DateTime.UtcNow:O}");
        sb.AppendLine($"# Total Mappings: {mappings.Count}");
        sb.AppendLine();

        sb.AppendLine("MappingId,VaultId,VaultName,VaultType,BankAccountId,BankAccountNumber,BankAccountName,BankCode,BankBic,BankCountry,GeneralLedgerCode,GeneralLedgerName,GeneralLedgerCategory,Currency,MappingStatus,SyncStatus,CreatedAt,LastSyncAt,EpochId,GenesisHash");

        foreach (var mapping in mappings)
        {
            sb.AppendLine(string.Join(",",
                EscapeCsvField(mapping.MappingId),
                EscapeCsvField(mapping.VaultId),
                EscapeCsvField(mapping.VaultName),
                EscapeCsvField(mapping.VaultType),
                EscapeCsvField(mapping.BankAccountId),
                EscapeCsvField(mapping.BankAccountNumber),
                EscapeCsvField(mapping.BankAccountName),
                EscapeCsvField(mapping.BankCode),
                EscapeCsvField(mapping.BankBic),
                EscapeCsvField(mapping.BankCountry),
                EscapeCsvField(mapping.GeneralLedgerCode),
                EscapeCsvField(mapping.GeneralLedgerName),
                EscapeCsvField(mapping.GeneralLedgerCategory),
                EscapeCsvField(mapping.Currency),
                EscapeCsvField(mapping.MappingStatus),
                EscapeCsvField(mapping.SyncStatus),
                mapping.CreatedAt.ToString("O"),
                mapping.LastSyncAt?.ToString("O") ?? "",
                EscapeCsvField(mapping.EpochId),
                EscapeCsvField(mapping.GenesisHash)));
        }

        return Task.FromResult(sb.ToString());
    }

    public string GenerateGlCode(string vaultType, string currency, string bankCode)
    {
        var prefix = GlCodePrefixes.TryGetValue(vaultType.ToUpper(), out var p)
            ? p
            : GlCodePrefixes["DEFAULT"];

        var suffix = CurrencySuffixes.TryGetValue(currency.ToUpper(), out var s)
            ? s
            : CurrencySuffixes["DEFAULT"];

        var bankSuffix = ComputeShortHash(bankCode)[..4];

        return $"{prefix}-{suffix}-{bankSuffix}";
    }

    private static string GenerateMappingId(string vaultId, string bankAccountId)
    {
        var timestamp = DateTime.UtcNow.ToString("yyyyMMddHHmmss");
        var hash = ComputeShortHash($"{vaultId}|{bankAccountId}|{timestamp}");
        return $"LM-{timestamp}-{hash}";
    }

    private static string GenerateGlName(string vaultType, string currency)
    {
        return $"{vaultType} Account - {currency}";
    }

    private static string DetermineGlCategory(string vaultType)
    {
        return vaultType.ToUpper() switch
        {
            "CUSTODY" => "ASSETS",
            "SETTLEMENT" => "ASSETS",
            "NOSTRO" => "ASSETS",
            "VOSTRO" => "LIABILITIES",
            "SUSPENSE" => "LIABILITIES",
            "TREASURY" => "ASSETS",
            "ESCROW" => "ASSETS",
            "OPERATIONAL" => "ASSETS",
            _ => "ASSETS"
        };
    }

    private static LedgerMappingEntry ToModel(RecognitionLedgerMappingEntity e) => new()
    {
        MappingId = e.MappingId,
        EpochId = e.EpochId,
        GenesisHash = e.GenesisHash,
        VaultId = e.VaultId,
        VaultName = e.VaultName,
        VaultType = e.VaultType,
        BankAccountId = e.BankAccountId,
        BankAccountNumber = e.BankAccountNumber,
        BankAccountName = e.BankAccountName,
        BankCode = e.BankCode,
        BankBic = e.BankBic,
        BankCountry = e.BankCountry,
        GeneralLedgerCode = e.GeneralLedgerCode,
        GeneralLedgerName = e.GeneralLedgerName,
        GeneralLedgerCategory = e.GeneralLedgerCategory,
        Currency = e.Currency,
        MappingStatus = e.MappingStatus,
        CreatedAt = e.CreatedAtUtc,
        LastSyncAt = e.LastSyncAtUtc,
        SyncStatus = e.SyncStatus,
        Metadata = JsonSerializer.Deserialize<Dictionary<string, string>>(e.MetadataJson) ?? new()
    };

    private static string ComputeShortHash(string input)
    {
        var hash = SHA256.HashData(Encoding.UTF8.GetBytes(input));
        return Convert.ToHexString(hash)[..12].ToUpper();
    }

    private static string EscapeCsvField(string field)
    {
        if (string.IsNullOrEmpty(field))
            return "";

        if (field.Contains(',') || field.Contains('"') || field.Contains('\n'))
            return $"\"{field.Replace("\"", "\"\"")}\"";

        return field;
    }

    private static string SanitizeForLog(string? input)
    {
        if (string.IsNullOrEmpty(input))
            return string.Empty;

        return input.Replace("\r", "").Replace("\n", " ").Replace("\t", " ");
    }
}

/// <summary>
/// EF-backed IOpsPostingInstructionGenerator — instruction generation logic is
/// delegated to the in-memory generator (pure compute), then the artifact is
/// re-stamped with the durable shared epoch and persisted as an evidence row.
/// </summary>
public class EfOpsPostingInstructionGenerator : IOpsPostingInstructionGenerator
{
    private readonly FabricDbContext _db;
    private readonly OpsPostingInstructionGenerator _generator;
    private readonly ILogger<EfOpsPostingInstructionGenerator> _logger;
    private EpochIdentifier? _epoch;

    public EfOpsPostingInstructionGenerator(
        FabricDbContext db,
        ILogger<EfOpsPostingInstructionGenerator> logger,
        ILogger<OpsPostingInstructionGenerator> generatorLogger)
    {
        _db = db;
        _logger = logger;
        _generator = new OpsPostingInstructionGenerator(generatorLogger);
        _logger.LogInformation("EfOpsPostingInstructionGenerator initialized - durable instruction evidence");
    }

    public EpochIdentifier GetCurrentEpoch()
    {
        return _epoch ?? _generator.GetCurrentEpoch();
    }

    private async Task<EpochIdentifier> EnsureEpochAsync(CancellationToken ct)
    {
        return _epoch ??= await DurableEpochAccessor.GetOrCreateAsync(_db, ct);
    }

    public async Task<OpsPostingInstructionResult> GenerateInstructionAsync(
        OpsPostingInstructionRequest request, CancellationToken ct = default)
    {
        var result = await _generator.GenerateInstructionAsync(request, ct);

        if (result.Success && result.Instruction != null)
        {
            var epoch = await EnsureEpochAsync(ct);
            var instruction = result.Instruction;

            // Re-stamp with the durable shared epoch so artifacts from every
            // pod carry the same EpochId/GenesisHash.
            instruction.EpochId = epoch.EpochId;
            instruction.GenesisHash = epoch.GenesisHash;
            instruction.NarrativeLine4 = $"EpochId: {epoch.EpochId}";
            instruction.Metadata["GenesisHash"] = epoch.GenesisHash;

            _db.RecognitionOpsInstructions.Add(ToEntity(instruction));
            await _db.SaveChangesAsync(ct);

            result.EpochId = epoch.EpochId;
            result.GenesisHash = epoch.GenesisHash;
        }

        return result;
    }

    public async Task<List<OpsPostingInstruction>> GenerateBatchInstructionsAsync(
        List<OpsPostingInstructionRequest> requests, CancellationToken ct = default)
    {
        var instructions = new List<OpsPostingInstruction>();

        foreach (var request in requests)
        {
            var result = await GenerateInstructionAsync(request, ct);
            if (result.Success && result.Instruction != null)
                instructions.Add(result.Instruction);
        }

        return instructions;
    }

    public Task<string> FormatInstructionForDisplayAsync(
        OpsPostingInstruction instruction, CancellationToken ct = default)
    {
        return _generator.FormatInstructionForDisplayAsync(instruction, ct);
    }

    public Task<string> ExportInstructionsToPdfContentAsync(
        List<OpsPostingInstruction> instructions, EpochIdentifier epoch, CancellationToken ct = default)
    {
        return _generator.ExportInstructionsToPdfContentAsync(instructions, epoch, ct);
    }

    public string DetermineOperationType(string sourceType, string targetType, bool isReversal)
    {
        return _generator.DetermineOperationType(sourceType, targetType, isReversal);
    }

    public string DetermineExecutionPath(string bankCode, string operationType, decimal amount)
    {
        return _generator.DetermineExecutionPath(bankCode, operationType, amount);
    }

    public string DetermineExecutionFlag(decimal amount, bool requiresDualControl, string operationType)
    {
        return _generator.DetermineExecutionFlag(amount, requiresDualControl, operationType);
    }

    private static RecognitionOpsInstructionEntity ToEntity(OpsPostingInstruction i) => new()
    {
        InstructionId = i.InstructionId,
        EpochId = i.EpochId,
        GenesisHash = i.GenesisHash,
        OperationType = i.OperationType,
        SourceLedger = i.SourceLedger,
        TargetLedger = i.TargetLedger,
        SourceAccount = i.SourceAccount,
        TargetAccount = i.TargetAccount,
        Amount = i.Amount,
        CurrencyCode = i.CurrencyCode,
        ValueDate = i.ValueDate,
        ExecutionPath = i.ExecutionPath,
        ExecutionFlag = i.ExecutionFlag,
        Priority = i.Priority,
        Status = i.Status,
        ReferenceLine = i.ReferenceLine,
        NarrativeLine1 = i.NarrativeLine1,
        NarrativeLine2 = i.NarrativeLine2,
        NarrativeLine3 = i.NarrativeLine3,
        NarrativeLine4 = i.NarrativeLine4,
        TechnicianNotes = i.TechnicianNotes,
        RequiredApprovalsJson = JsonSerializer.Serialize(i.RequiredApprovals),
        CompletedApprovalsJson = JsonSerializer.Serialize(i.CompletedApprovals),
        CreatedAtUtc = i.CreatedAt,
        ExecutedAtUtc = i.ExecutedAt,
        ExecutedBy = i.ExecutedBy,
        MetadataJson = JsonSerializer.Serialize(i.Metadata)
    };
}

/// <summary>
/// EF-backed IMtEquivalentNarrativeGenerator — narrative generation is
/// delegated to the in-memory generator (pure compute), then the artifact is
/// re-stamped with the durable shared epoch and persisted as an evidence row.
/// </summary>
public class EfMtEquivalentNarrativeGenerator : IMtEquivalentNarrativeGenerator
{
    private readonly FabricDbContext _db;
    private readonly MtEquivalentNarrativeGenerator _generator;
    private readonly ILogger<EfMtEquivalentNarrativeGenerator> _logger;
    private EpochIdentifier? _epoch;

    public EfMtEquivalentNarrativeGenerator(
        FabricDbContext db,
        ILogger<EfMtEquivalentNarrativeGenerator> logger,
        ILogger<MtEquivalentNarrativeGenerator> generatorLogger)
    {
        _db = db;
        _logger = logger;
        _generator = new MtEquivalentNarrativeGenerator(generatorLogger);
        _logger.LogInformation("EfMtEquivalentNarrativeGenerator initialized - durable narrative evidence");
    }

    public EpochIdentifier GetCurrentEpoch()
    {
        return _epoch ?? _generator.GetCurrentEpoch();
    }

    private async Task<EpochIdentifier> EnsureEpochAsync(CancellationToken ct)
    {
        return _epoch ??= await DurableEpochAccessor.GetOrCreateAsync(_db, ct);
    }

    public async Task<MtNarrativeResult> GenerateMt103StyleNarrativeAsync(
        MtNarrativeRequest request, CancellationToken ct = default)
    {
        return await GenerateAndPersistAsync(
            () => _generator.GenerateMt103StyleNarrativeAsync(request, ct), ct);
    }

    public async Task<MtNarrativeResult> GenerateMt910StyleNarrativeAsync(
        MtNarrativeRequest request, CancellationToken ct = default)
    {
        return await GenerateAndPersistAsync(
            () => _generator.GenerateMt910StyleNarrativeAsync(request, ct), ct);
    }

    public async Task<MtNarrativeResult> GenerateMt199StyleNarrativeAsync(
        MtNarrativeRequest request, CancellationToken ct = default)
    {
        return await GenerateAndPersistAsync(
            () => _generator.GenerateMt199StyleNarrativeAsync(request, ct), ct);
    }

    public async Task<MtNarrativeResult> GenerateMt202StyleNarrativeAsync(
        MtNarrativeRequest request, CancellationToken ct = default)
    {
        return await GenerateAndPersistAsync(
            () => _generator.GenerateMt202StyleNarrativeAsync(request, ct), ct);
    }

    public Task<string> FormatNarrativeForDisplayAsync(
        MtEquivalentNarrative narrative, CancellationToken ct = default)
    {
        return _generator.FormatNarrativeForDisplayAsync(narrative, ct);
    }

    public string GetRiskClassification(string beneficiaryCountry)
    {
        return _generator.GetRiskClassification(beneficiaryCountry);
    }

    private async Task<MtNarrativeResult> GenerateAndPersistAsync(
        Func<Task<MtNarrativeResult>> generate, CancellationToken ct)
    {
        var result = await generate();

        if (result.Success && result.Narrative != null)
        {
            var epoch = await EnsureEpochAsync(ct);
            var narrative = result.Narrative;

            narrative.EpochId = epoch.EpochId;
            narrative.GenesisHash = epoch.GenesisHash;
            narrative.Metadata["GenesisHash"] = epoch.GenesisHash;

            _db.RecognitionMtNarratives.Add(ToEntity(narrative));
            await _db.SaveChangesAsync(ct);

            result.EpochId = epoch.EpochId;
            result.GenesisHash = epoch.GenesisHash;
        }

        return result;
    }

    private static RecognitionMtNarrativeEntity ToEntity(MtEquivalentNarrative n) => new()
    {
        NarrativeId = n.NarrativeId,
        EpochId = n.EpochId,
        GenesisHash = n.GenesisHash,
        MessageType = n.MessageType,
        TransactionReference = n.TransactionReference,
        RelatedReference = n.RelatedReference,
        SenderIdentifier = n.SenderIdentifier,
        ReceiverIdentifier = n.ReceiverIdentifier,
        ValueDate = n.ValueDate,
        CurrencyCode = n.CurrencyCode,
        Amount = n.Amount,
        OrderingParty = n.OrderingParty,
        OrderingPartyAccount = n.OrderingPartyAccount,
        BeneficiaryParty = n.BeneficiaryParty,
        BeneficiaryAccount = n.BeneficiaryAccount,
        IntermediaryIdentifier = n.IntermediaryIdentifier,
        AccountWithInstitution = n.AccountWithInstitution,
        NarrativeLinesJson = JsonSerializer.Serialize(n.NarrativeLines),
        ChargeIndicator = n.ChargeIndicator,
        SenderToReceiverInfo = n.SenderToReceiverInfo,
        RegulatoryReporting = n.RegulatoryReporting,
        MessageContent = n.MessageContent,
        GeneratedAtUtc = n.GeneratedAt,
        FieldsJson = JsonSerializer.Serialize(n.Fields),
        MetadataJson = JsonSerializer.Serialize(n.Metadata)
    };
}
