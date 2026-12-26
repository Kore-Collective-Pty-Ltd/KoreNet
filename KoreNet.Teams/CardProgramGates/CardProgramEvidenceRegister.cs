using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Text.RegularExpressions;
using Fabric.Data.Data;
using Fabric.Data.Entities.Teams;
using Microsoft.EntityFrameworkCore;

namespace KoreNet.Teams.CardProgramGates;

/// <summary>Command to record one requirement's evidence in the register.</summary>
public sealed class RecordEvidenceCommand
{
    public string RequirementCode { get; set; } = string.Empty;

    /// <summary>PASSED or FAILED.</summary>
    public string Outcome { get; set; } = string.Empty;

    public string EvidenceReference { get; set; } = string.Empty;
    public string EvidenceSha256 { get; set; } = string.Empty;
    public string? Detail { get; set; }
    public DateTime? VerifiedAtUtc { get; set; }
}

/// <summary>A current register entry.</summary>
public sealed record EvidenceRegisterEntry(
    Guid Id,
    string ProgramId,
    string GateKind,
    string RequirementCode,
    string Outcome,
    string EvidenceReference,
    string EvidenceSha256,
    string? Detail,
    string RecordedBy,
    DateTime RecordedAtUtc,
    DateTime? VerifiedAtUtc,
    Guid CorrelationId);

/// <summary>
/// Evidence register (spec §18 EVIDENCE_UPLOADED → VALIDATE_EVIDENCE → UPDATE_REGISTER).
/// Entries are validated, append-only and audited. Recording evidence never
/// grants approval — it only feeds readiness evaluation.
/// </summary>
public interface ICardProgramEvidenceRegister
{
    Task<EvidenceRegisterEntry> RecordEvidenceAsync(CardProgramGateKind kind, string programId,
        RecordEvidenceCommand command, string recordedBy, Guid correlationId, CancellationToken cancellationToken = default);

    Task<EvidenceRegisterEntry> RecordBinConfigurationAsync(string programId, BinProductionConfiguration configuration,
        string evidenceReference, string recordedBy, Guid correlationId, CancellationToken cancellationToken = default);

    Task<EvidenceRegisterEntry> RecordActivationManifestAsync(string programId, CardActivationBatchManifest manifest,
        string evidenceReference, string recordedBy, Guid correlationId, CancellationToken cancellationToken = default);

    Task<IReadOnlyList<EvidenceRegisterEntry>> ListCurrentAsync(string programId, CancellationToken cancellationToken = default);
}

public static class EvidenceRegisterCodes
{
    public const string Passed = "PASSED";
    public const string Failed = "FAILED";
    public const string BinConfiguration = "BIN_CONFIGURATION";
    public const string ActivationManifest = "ACTIVATION_MANIFEST";
}

public sealed partial class CardProgramEvidenceRegister(FabricDbContext database, ICardProgramGateStore store)
    : ICardProgramEvidenceRegister
{
    internal static readonly JsonSerializerOptions DocumentJson = new() { WriteIndented = false };

    public async Task<EvidenceRegisterEntry> RecordEvidenceAsync(CardProgramGateKind kind, string programId,
        RecordEvidenceCommand command, string recordedBy, Guid correlationId, CancellationToken cancellationToken = default)
    {
        ArgumentNullException.ThrowIfNull(command);
        programId = NormalizeProgramId(programId);
        var catalogue = kind == CardProgramGateKind.BinGoLive
            ? GateRequirementCodes.BinEvidence : GateRequirementCodes.CardEvidence;
        var code = command.RequirementCode?.Trim() ?? string.Empty;
        if (!catalogue.Any(r => r.Code == code))
            throw new ArgumentException(
                $"requirementCode must be one of: {string.Join(", ", catalogue.Select(r => r.Code))}");
        var outcome = (command.Outcome ?? string.Empty).Trim().ToUpperInvariant();
        if (outcome is not (EvidenceRegisterCodes.Passed or EvidenceRegisterCodes.Failed))
            throw new ArgumentException("outcome must be PASSED or FAILED");
        var reference = ValidateReference(command.EvidenceReference);
        var sha = (command.EvidenceSha256 ?? string.Empty).Trim().ToLowerInvariant();
        if (!Sha256Pattern().IsMatch(sha))
            throw new ArgumentException("evidenceSha256 must be a 64-character hex SHA-256 digest");
        var detail = command.Detail?.Trim();
        if (detail is { Length: > 1024 })
            throw new ArgumentException("detail must be at most 1024 characters");

        return await AppendAsync(kind, programId, code, outcome, reference, sha, detail, null,
            command.VerifiedAtUtc, recordedBy, correlationId, cancellationToken);
    }

    public async Task<EvidenceRegisterEntry> RecordBinConfigurationAsync(string programId,
        BinProductionConfiguration configuration, string evidenceReference, string recordedBy, Guid correlationId,
        CancellationToken cancellationToken = default)
    {
        ArgumentNullException.ThrowIfNull(configuration);
        programId = NormalizeProgramId(programId);
        if (!string.Equals(configuration.ProgramId?.Trim(), programId, StringComparison.Ordinal))
            throw new ArgumentException("configuration.programId must match the program");
        if (configuration.Settings.Any(s => CardProgramApprovalGateService.LooksLikePan(s.Value)))
            throw new ArgumentException("configuration settings must not contain PAN-like values");
        var json = JsonSerializer.Serialize(configuration, DocumentJson);
        return await AppendAsync(CardProgramGateKind.BinGoLive, programId, EvidenceRegisterCodes.BinConfiguration,
            EvidenceRegisterCodes.Passed, ValidateReference(evidenceReference), Sha256Hex(json),
            $"BIN configuration version {configuration.ConfigurationVersion}", json, DateTime.UtcNow,
            recordedBy, correlationId, cancellationToken);
    }

    public async Task<EvidenceRegisterEntry> RecordActivationManifestAsync(string programId,
        CardActivationBatchManifest manifest, string evidenceReference, string recordedBy, Guid correlationId,
        CancellationToken cancellationToken = default)
    {
        ArgumentNullException.ThrowIfNull(manifest);
        programId = NormalizeProgramId(programId);
        if (!string.Equals(manifest.ProgramId?.Trim(), programId, StringComparison.Ordinal))
            throw new ArgumentException("manifest.programId must match the program");
        if (manifest.Cards.Any(c => CardProgramApprovalGateService.LooksLikePan(c.CardReference)
                || CardProgramApprovalGateService.LooksLikePan(c.CardholderReference)))
            throw new ArgumentException("manifest must carry tokenised card references only — PAN-like value rejected");
        var json = JsonSerializer.Serialize(manifest, DocumentJson);
        return await AppendAsync(CardProgramGateKind.CardActivation, programId, EvidenceRegisterCodes.ActivationManifest,
            EvidenceRegisterCodes.Passed, ValidateReference(evidenceReference), Sha256Hex(json),
            $"Activation batch {manifest.BatchId} ({manifest.Cards.Count} cards)", json, DateTime.UtcNow,
            recordedBy, correlationId, cancellationToken);
    }

    public async Task<IReadOnlyList<EvidenceRegisterEntry>> ListCurrentAsync(string programId,
        CancellationToken cancellationToken = default)
    {
        programId = NormalizeProgramId(programId);
        var rows = await database.TeamsCardProgramEvidence.AsNoTracking()
            .Where(e => e.ProgramId == programId && e.SupersededAt == null)
            .OrderBy(e => e.GateKind).ThenBy(e => e.RequirementCode).ThenBy(e => e.RecordedAt)
            .ToListAsync(cancellationToken);
        return rows.Select(ToEntry).ToList();
    }

    private async Task<EvidenceRegisterEntry> AppendAsync(CardProgramGateKind kind, string programId, string code,
        string outcome, string reference, string sha, string? detail, string? documentJson, DateTime? verifiedAt,
        string recordedBy, Guid correlationId, CancellationToken cancellationToken)
    {
        recordedBy = recordedBy?.Trim() ?? string.Empty;
        if (recordedBy.Length is 0 or > 128)
            throw new ArgumentException("recordedBy is required");
        correlationId = correlationId == Guid.Empty ? Guid.NewGuid() : correlationId;
        var now = DateTime.UtcNow;
        var gateKind = kind.ToWire();

        var current = await database.TeamsCardProgramEvidence
            .Where(e => e.ProgramId == programId && e.GateKind == gateKind
                && e.RequirementCode == code && e.SupersededAt == null)
            .ToListAsync(cancellationToken);
        foreach (var previous in current)
            previous.SupersededAt = now;

        var entity = new TeamsCardProgramEvidenceEntity
        {
            Id = Guid.NewGuid(),
            ProgramId = programId,
            GateKind = gateKind,
            RequirementCode = code,
            Outcome = outcome,
            EvidenceReference = reference,
            EvidenceSha256 = sha,
            Detail = detail,
            DocumentJson = documentJson,
            RecordedBy = recordedBy,
            RecordedAt = now,
            VerifiedAt = verifiedAt,
            CorrelationId = correlationId,
        };
        database.TeamsCardProgramEvidence.Add(entity);

        // AuditAsync saves the supersede, the new entry and the audit event in one SaveChanges.
        await store.AuditAsync("CARD_PROGRAM_EVIDENCE_RECORDED", correlationId, success: true, recordedBy,
            new
            {
                programId, gateKind, requirementCode = code, outcome, evidenceReference = reference,
                evidenceSha256 = sha, superseded = current.Count,
            }, null, cancellationToken);
        return ToEntry(entity);
    }

    private static EvidenceRegisterEntry ToEntry(TeamsCardProgramEvidenceEntity e) => new(
        e.Id, e.ProgramId, e.GateKind, e.RequirementCode, e.Outcome, e.EvidenceReference, e.EvidenceSha256,
        e.Detail, e.RecordedBy, e.RecordedAt, e.VerifiedAt, e.CorrelationId);

    private static string ValidateReference(string? reference)
    {
        var value = reference?.Trim() ?? string.Empty;
        if (value.Length is 0 or > 256)
            throw new ArgumentException("evidenceReference is required (max 256 characters)");
        if (CardProgramApprovalGateService.LooksLikePan(value))
            throw new ArgumentException("evidenceReference must not be a PAN-like value");
        return value;
    }

    private static string NormalizeProgramId(string programId)
    {
        var value = programId?.Trim() ?? string.Empty;
        if (value.Length is 0 or > 64 || !SafeIdentifier().IsMatch(value))
            throw new ArgumentException("programId must be 1-64 characters [A-Za-z0-9._-]", nameof(programId));
        return value;
    }

    internal static string Sha256Hex(string value)
        => Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(value))).ToLowerInvariant();

    [GeneratedRegex("^[A-Za-z0-9._-]+$")]
    private static partial Regex SafeIdentifier();

    [GeneratedRegex("^[0-9a-f]{64}$")]
    private static partial Regex Sha256Pattern();
}

/// <summary>
/// Evidence provider backed by the evidence register. Only current (non-superseded)
/// entries count. A configuration document whose stored SHA-256 does not match its
/// content, or more than one current document, is treated as absent (BLOCKED).
/// </summary>
public sealed class DbCardProgramEvidenceProvider(FabricDbContext database) : ICardProgramEvidenceProvider
{
    public async Task<BinGoLiveEvidence> GetBinGoLiveEvidenceAsync(string programId, CancellationToken cancellationToken)
    {
        var (requirements, document) = await LoadAsync(programId, CardProgramGateKind.BinGoLive,
            EvidenceRegisterCodes.BinConfiguration, cancellationToken);
        return new BinGoLiveEvidence
        {
            Requirements = requirements,
            Configuration = document is null ? null
                : JsonSerializer.Deserialize<BinProductionConfiguration>(document, CardProgramEvidenceRegister.DocumentJson),
        };
    }

    public async Task<CardActivationEvidence> GetCardActivationEvidenceAsync(string programId, CancellationToken cancellationToken)
    {
        var (requirements, document) = await LoadAsync(programId, CardProgramGateKind.CardActivation,
            EvidenceRegisterCodes.ActivationManifest, cancellationToken);
        return new CardActivationEvidence
        {
            Requirements = requirements,
            Manifest = document is null ? null
                : JsonSerializer.Deserialize<CardActivationBatchManifest>(document, CardProgramEvidenceRegister.DocumentJson),
        };
    }

    private async Task<(List<GateRequirementEvidence> Requirements, string? Document)> LoadAsync(
        string programId, CardProgramGateKind kind, string documentCode, CancellationToken cancellationToken)
    {
        var gateKind = kind.ToWire();
        var rows = await database.TeamsCardProgramEvidence.AsNoTracking()
            .Where(e => e.ProgramId == programId && e.GateKind == gateKind && e.SupersededAt == null)
            .ToListAsync(cancellationToken);

        var requirements = rows.Where(r => r.RequirementCode != documentCode)
            .Select(r => new GateRequirementEvidence(
                r.RequirementCode,
                r.Outcome == EvidenceRegisterCodes.Passed ? RequirementOutcome.Passed : RequirementOutcome.Failed,
                r.EvidenceReference, r.EvidenceSha256, r.Detail, r.VerifiedAt))
            .ToList();

        var documents = rows.Where(r => r.RequirementCode == documentCode).ToList();
        var document = documents.Count == 1
            && documents[0].DocumentJson is { } json
            && string.Equals(CardProgramEvidenceRegister.Sha256Hex(json), documents[0].EvidenceSha256, StringComparison.Ordinal)
            ? json : null;
        return (requirements, document);
    }
}
